"""Una mail matchata da una regola, dall'inizio alla decisione.

Ordine fisso, fail-closed a ogni passo:
  6. raffica            → la regola si pausa da sola
  5. tetto e cooldown   → skip (non per i retry chiesti dall'umano)
  1,2,3,7. barriere     → mail_guard.check su header + messaggio intero
  modalita' effettiva   → auto solo se regola, DMARC, primo contatto e
                          "non ancora letta" lo permettono; altrimenti semi
  bozza                 → agente dell'utente, SOLO corpo, con retry
  indirizzamento        → From fisso; dal corpo solo se la regola lo chiede
  allegati              → risolti contro l'identita', o si salta
  richiesta             → policy (dedup, cap); semi notifica, auto esegue
"""
import re
import time
from typing import Any, Dict, Optional

from gigamail import agent_bridge, policy
from gigamail.core import attachments as attachments_mod
from gigamail.core import (
    extensions,
    injection_guard,
    mail_guard,
    mail_router,
    reply_guard,
    signature,
    spam_filters,
    telegram_channel,
)
from gigamail.core import rules as rules_mod

from . import drafting, ingestion, notify
from .addressing import _reply_subject, body_reply_address
from .approvals import TOOL, _create_request, _execute_reply, _preview_for
from .ingestion import folder_of
from .log import _log, logger
from .telegram import approve_allowed


def process_message(w, rule: Dict[str, Any], message: Dict[str, Any],
                    retry_feedback: Optional[str] = None,
                    previous_body: Optional[str] = None) -> str:
    """Ritorna lo status registrato (per i test e per il log).
    `retry_feedback`: l'umano ha rifiutato una bozza e chiesto una
    modifica — si rifa' la bozza col feedback, si saltano tetto e
    cooldown (l'ha chiesto lui) ma NON le barriere, e l'esito e'
    sempre semi: una bozza corretta a mano la vuole vedere."""
    rs = rules_mod.store()
    rule_id = rule["rule_id"]
    account_id = rule["account_id"]
    message_id = str(message.get("id"))
    sender = mail_guard.sender_address(message)

    def _skip(reason: str) -> str:
        rs.record(rule_id, account_id, message_id, sender, "skipped", reason)
        policy.audit("watch_rule", {"rule_id": rule_id,
                                    "message_id": message_id}, "skipped",
                     detail=reason)
        return "skipped"

    # Quanti tentativi di bozza sono gia' falliti per questa mail.
    # Va letto ADESSO: record() qui sotto fa INSERT OR REPLACE e
    # riscrive reason a NULL, cioe' cancella proprio il campo in cui
    # il conteggio vive. Leggendolo dopo si ripartiva da 1 a ogni
    # giro: la regola riprovava all'infinito senza mai raggiungere la
    # soglia che avvisa l'umano, e un agente rotto restava invisibile.
    _prev = rs.get_handled(rule_id, message_id) or {}
    _m = re.match(r"^draft-attempt:(\d+)$", str(_prev.get("reason") or ""))
    tentativi_falliti = int(_m.group(1)) if _m else 0

    # 6. RAFFICA (fail-closed, prima di tutto): il match si conta
    # comunque, e se il volume in finestra supera la soglia la regola
    # si pausa da sola e riparte solo con Hello.
    # The window is by ARRIVAL: a night's backlog read in one tick after
    # a restart (or a resume) was counted as a burst and paused the rule
    # again at once.
    _dt = mail_router._message_datetime(str(message.get("receivedDateTime") or ""))
    received_ts = _dt.timestamp() if _dt is not None else None
    rs.record(rule_id, account_id, message_id, sender, "matched",
              received_ts=received_ts)
    if received_ts is not None:
        n = rs.matches_received_between(
            rule_id, received_ts - rules_mod.BURST_WINDOW_SECONDS,
            received_ts + rules_mod.BURST_WINDOW_SECONDS)
    else:
        n = rs.matches_since(rule_id, time.time() - rules_mod.BURST_WINDOW_SECONDS)
    if n > rules_mod.BURST_MAX:
        window_min = rules_mod.BURST_WINDOW_SECONDS // 60
        reason = (f"raffica: {n} match in {window_min} minuti"
                  if policy.user_lang() == "it"
                  else f"burst: {n} matches in {window_min} minutes")
        rs.pause(rule_id, reason)
        rs.set_status(rule_id, message_id, "skipped", "burst-pause")
        policy.audit("watch_rule", {"rule_id": rule_id}, "rule_paused",
                     detail=reason)
        if policy.user_lang() == "it":
            pause_msg = (f"Regola {rule_id} IN PAUSA da sola: {reason}. "
                         f"Nessun'altra risposta finche' non la riattivi "
                         f"con Hello: gigamail rules resume {rule_id}")
        else:
            pause_msg = (f"Rule {rule_id} PAUSED itself: {reason}. "
                         f"No more replies until you reactivate it with "
                         f"Hello: gigamail rules resume {rule_id}")
        policy.notify_approval_requested(
            "-", f"rule_paused:{rule_id}",
            {"action": "rule autopaused", "reason": reason},
            message=pause_msg, immediate=True)
        return "paused"

    # One reply per mail: the appointment paths (confirmation drafted at
    # once, video-call link) or a reply asked from Telegram may already
    # have answered this mail. The rule steps aside instead of adding a
    # third text for the human to approve.
    # The mail is named in full: an IMAP number repeats across folders and
    # accounts, and a draft for number 70 of another folder, or of another
    # account, made this rule skip its own mail 70.
    from gigamail.core import accounts as _accounts
    _imap = (_accounts.get_account_by_id(account_id) or {}).get("type") == "imap"
    other = reply_guard.existing_reply(message_id, exclude_rule=rule_id, account_id=account_id,
                                       folder=folder_of(rule) if _imap else "")
    if other:
        return _skip("already-answered:" + (other["rule_id"] or "agent"))

    # tetto giornaliero e cooldown per mittente (5) — non per i retry
    # chiesti dall'umano
    if retry_feedback is None:
        if rs.sent_today(rule_id) >= rule["daily_cap"]:
            return _skip("daily-cap")
        last = rs.last_reply_to(rule_id, sender)
        if last and time.time() - last < rule["cooldown_hours"] * 3600:
            return _skip("cooldown")

    # barriere sul messaggio (1,2,3,7) — fail-closed sugli header
    folder = folder_of(rule)
    headers = mail_router.get_message_headers(
        account_id=account_id, message_id=message_id, folder=folder)
    try:
        full = mail_router.get_message(
            account_id=account_id, message_id=message_id, folder=folder) or message
    except Exception as e:
        # Si prosegue con la versione della lista: le barriere girano
        # comunque sugli header, gia' letti sopra.
        logger.debug("messaggio intero %s non letto, uso la lista: %s", message_id, e)
        full = message
    # A spam filter on the text sees the whole mail only here: the rule
    # moves it where the filter says and writes nothing.
    try:
        hidden = spam_filters.hide_if_filtered(account_id, full)
    except Exception:
        hidden = None
    if hidden:
        return _skip(f"spam-filter:{hidden.get('id')}")
    verdict = mail_guard.check(headers, full,
                               relay=bool(rule.get("reply_to_body_address")))
    if not verdict.reply:
        return _skip("guard:" + ",".join(verdict.reasons))

    # The person this rule would write to may already have a mail, sent or
    # waiting, written after theirs arrived: by hand, or by the agent as a
    # new mail instead of a reply to the notification.
    if retry_feedback is None and received_ts is not None:
        person = sender
        if rule.get("reply_to_body_address") and not ingestion.is_followup(rule, sender):
            person = body_reply_address(full, sender)
        earlier = reply_guard.mail_to_since(person, received_ts) if person else None
        if earlier:
            return _skip("already-answered:" + earlier["request_id"])

    # modalita' effettiva: auto solo se la regola lo chiede, le barriere
    # lo permettono (DMARC pass) e non e' un primo contatto con
    # first_contact=semi
    mode = rule["mode"]
    if retry_feedback is not None:
        mode = "semi"
    elif mode == "auto":
        if not verdict.auto_ok:
            mode = "semi"
        elif rule["first_contact"] == "semi" and not rs.ever_replied_to(sender, account_id):
            mode = "semi"
        elif bool(full.get("isRead", message.get("isRead"))):
            mode = "semi"  # l'umano l'ha gia' vista: propongo, non invio

    # A mail whose HTML could not be checked for hidden text: treated like
    # an agent with a shell in auto (no draft), drafted with a warning in
    # semi, where a person reads it before it leaves.
    unchecked = not drafting.body_checked(full)

    # bozza dall'agente dell'utente, SOLO corpo
    try:
        body = drafting.draft_reply(rule, account_id, full,
                                    feedback=retry_feedback,
                                    previous_body=previous_body,
                                    allow_unchecked=(mode == "semi"))
    except drafting.MailConOrdini as e:
        # La mail impartisce ordini all'assistente. Non si ritenta: non
        # cambierebbe niente al giro dopo, e questa e' la regola che puo'
        # anche spedire da sola. Si ferma qui e la vede l'umano.
        policy.audit("watch_rule", {"rule_id": rule_id,
                                    "message_id": message_id}, "draft_blocked",
                     detail=f"injection_guard: {', '.join(e.reasons)[:160]}")
        rs.set_status(rule_id, message_id, "blocked", f"injection:{e}")
        motivi = ", ".join(injection_guard.descrivi(m, policy.user_lang())
                           for m in e.reasons)
        if e.reasons == ["unchecked_markup"]:
            # An auto rule: nobody would read the draft before it leaves.
            testo = (f"Nessuna bozza per la mail da {sender} ({rule_id}): ha "
                     f"stili che GigaMail non ha potuto controllare (possibile "
                     f"testo nascosto) e la regola risponde da sola. Guardala "
                     f"prima di rispondere."
                     if policy.user_lang() == "it" else
                     f"No draft for the mail from {sender} ({rule_id}): it has "
                     f"styles GigaMail could not check (possible hidden text) "
                     f"and the rule replies on its own. Look at it before "
                     f"replying.")
        elif e.reasons == ["mask_failed"]:
            testo = (f"Nessuna bozza per la mail da {sender} ({rule_id}): "
                     f"questa casella maschera i dati personali per l'agente "
                     f"e la mascheratura non e' riuscita, quindi il testo non "
                     f"gli e' stato dato. Rispondi tu."
                     if policy.user_lang() == "it" else
                     f"No draft for the mail from {sender} ({rule_id}): this "
                     f"account masks personal data for the agent and the "
                     f"masking failed, so the text was not given to it. "
                     f"Reply yourself.")
        else:
            testo = (f"Nessuna bozza per la mail da {sender} ({rule_id}): "
                     f"contiene istruzioni rivolte all'assistente "
                     f"({motivi}). Guardala prima di rispondere."
                     if policy.user_lang() == "it" else
                     f"No draft for the mail from {sender} ({rule_id}): it "
                     f"carries instructions addressed to the assistant "
                     f"({motivi}). Look at it before replying.")
        policy.notify_approval_requested(
            "-", f"draft_blocked:{rule_id}", {"action": "draft blocked"},
            message=testo)
        return "blocked"
    except agent_bridge.AgentUnavailable as e:
        # L'agente non ha risposto (timeout, assente): non e' colpa
        # della mail. Si riprova ai giri successivi, fino a
        # _DRAFT_ATTEMPTS; poi si dichiara il fallimento all'umano
        # (misurato dal vivo 22/08: claude -p oltre i 180 s sotto carico).
        attempt = tentativi_falliti + 1
        policy.audit("watch_rule", {"rule_id": rule_id,
                                    "message_id": message_id}, "draft_failed",
                     detail=f"attempt {attempt}: {drafting.failure_kind(e)}")
        if attempt < drafting._DRAFT_ATTEMPTS:
            rs.request_retry(rule_id, message_id, retry_feedback or "")
            rs.set_status(rule_id, message_id, "retry", f"draft-attempt:{attempt}")
            return "retry"
        rs.set_status(rule_id, message_id, "failed", f"draft:{e}")
        policy.notify_approval_requested(
            "-", f"draft_failed:{rule_id}", {"action": "draft failed"},
            message=(f"Bozza NON prodotta per la mail da {sender} "
                     f"({rule_id}): l'agente non risponde ({e}). "
                     f"Rispondi a mano."
                     if policy.user_lang() == "it" else
                     f"No draft produced for the mail from {sender} "
                     f"({rule_id}): the agent is not responding ({e}). "
                     f"Reply by hand."))
        return "failed"

    # Le estensioni accese verificano la bozza (per l'immobiliare: la
    # tipologia richiesta). In modalita' semi l'umano deve ricevere una
    # bozza GIUSTA da approvare, non un avviso che era sbagliata: se un
    # controllo fallisce, l'agente la riscrive subito con la correzione
    # concreta, e la riscritta ripassa da TUTTI i controlli. Ci si ferma
    # solo se sbaglia anche la seconda volta.
    subject_in = str(full.get("subject") or "")
    body_in = drafting._message_body_text(full)

    def _respinta(testo):
        for ext in extensions.active():
            esito = ext.check_draft(subject_in, body_in, testo)
            if esito is not None and not esito.ok:
                return ext, esito
        return None

    primo = _respinta(body)
    if primo:
        ext, esito = primo
        corretta = ""
        try:
            corretta = drafting.draft_reply(
                rule, account_id, full, feedback=esito.feedback,
                previous_body=body, allow_unchecked=(mode == "semi"))
        except (drafting.MailConOrdini, agent_bridge.AgentUnavailable) as e:
            logger.info("riscrittura per %s non riuscita: %s", ext.name,
                        drafting.failure_kind(e))
        secondo = _respinta(corretta) if corretta else primo
        if not secondo:
            policy.audit("watch_rule", {"rule_id": rule_id,
                                        "message_id": message_id},
                         "draft_redrafted",
                         detail=f"{ext.name}: {esito.detail}"[:160])
            _log(f"bozza corretta al secondo giro ({rule_id}, {ext.name}): "
                 f"{esito.detail}", w.verbose)
            body = corretta
        else:
            ext, esito = secondo
            rs.set_status(rule_id, message_id, "skipped",
                          f"extension-check:{ext.name}")
            policy.audit("watch_rule", {"rule_id": rule_id,
                                        "message_id": message_id},
                         "skipped", detail=f"{ext.name}, anche dopo la "
                                           f"riscrittura: {esito.detail}"[:200])
            _log(f"bozza respinta due volte ({rule_id}, {ext.name}): "
                 f"{esito.detail}", w.verbose)
            avviso = esito.notice or {}
            testo = avviso.get(policy.user_lang()) or avviso.get("en") or (
                f"Nessuna bozza per la mail da {{sender}} ({rule_id}): "
                f"controllo {ext.name} non superato ({esito.detail}). "
                f"Rispondi a mano." if policy.user_lang() == "it" else
                f"No draft for the mail from {{sender}} ({rule_id}): "
                f"{ext.name} check failed ({esito.detail}). Reply by hand.")
            policy.notify_approval_requested(
                "-", f"draft_check:{rule_id}", {"action": "draft check"},
                message=testo.replace("{sender}", sender))
            return "skipped"

    body = signature.apply(account_id, body)
    args = {"message_id": message_id, "body": body, "account_id": account_id,
            "folder": folder}
    to_address = None
    # A follow-up from the person the rule already answered is a normal
    # mail: the reply goes to its From, not to an address found in the
    # quoted text below it.
    followup = ingestion.is_followup(rule, sender)
    if rule.get("reply_to_body_address") and not followup:
        to_address = body_reply_address(full, sender)
        if not to_address:
            # La regola promette di scrivere alla persona e la
            # persona non c'e': fermarsi e' l'unica opzione. Il
            # ripiego sul mittente manderebbe la risposta al relay
            # del portale, cioe' proprio cio' che la regola evita.
            rs.set_status(rule_id, message_id, "skipped",
                          "no-body-address")
            policy.audit("watch_rule", {"rule_id": rule_id,
                                        "message_id": message_id},
                         "skipped", detail="no-body-address")
            _log(f"nessun indirizzo nel corpo ({rule_id}, {sender}): "
                 "salto", w.verbose)
            return "skipped"
        args["to"] = to_address
        args["subject"] = _reply_subject(full)
    if rule.get("cc"):
        args["cc"] = list(rule["cc"])
    allegati = []
    # Gli allegati seguono la BOZZA, non la regola: la lista fissa della
    # regola resta solo come ripiego per le mail che non nominano nessun
    # appartamento. Prima partivano sempre gli stessi tre file, e una
    # risposta sui quadrilocali usciva con le planimetrie dei trilocali.
    nomi = (attachments_mod.codici_citati(body)
            or list(rule.get("attachments") or []))
    if nomi:
        allegati, mancanti = attachments_mod.resolve(account_id, nomi)
        if mancanti:
            # La regola promette allegati che non esistono piu'
            # (file rinominato, identity cambiata): fermarsi e'
            # meglio di una mail che cita planimetrie assenti.
            rs.set_status(rule_id, message_id, "skipped",
                          "attachments-missing")
            policy.audit("watch_rule", {"rule_id": rule_id,
                                        "message_id": message_id},
                         "skipped",
                         detail="allegati non risolti: "
                                + ", ".join(mancanti)[:160])
            _log(f"allegati non risolti ({rule_id}): {mancanti}",
                 w.verbose)
            return "skipped"
        args["attachments"] = allegati
    if not allegati and attachments_mod.promette_allegati(body):
        # La bozza annuncia un allegato e non ne e' uscito nessuno:
        # spedirla vuol dire contraddirsi davanti al cliente. Meglio
        # fermarsi e lasciarla all'umano.
        rs.set_status(rule_id, message_id, "skipped",
                      "attachments-promised-missing")
        policy.audit("watch_rule", {"rule_id": rule_id,
                                    "message_id": message_id},
                     "skipped", detail="bozza con allegati promessi e "
                                       "nessun file risolto")
        _log(f"bozza promette allegati ma non ce ne sono ({rule_id}): "
             "salto", w.verbose)
        return "skipped"
    preview = _preview_for(rule, full, body, mode, to_address,
                           allegati, unchecked=unchecked)
    request_id, created = _create_request(rule, args, preview)
    if not request_id:
        rs.set_status(rule_id, message_id, "skipped", "approval-cap")
        return "skipped"
    # From now on a mail from this person belongs to this rule.
    rs.record_contact(rule_id, account_id, to_address or sender)

    if mode == "semi":
        rs.record(rule_id, account_id, message_id, sender,
                  "awaiting_approval", "", request_id)
        if created:
            buttons = None
            tg = telegram_channel.channel()
            if tg:
                buttons = tg.action_buttons(
                    request_id, policy.user_lang(), approve_allowed(tg))
            # Gli stessi quattro bottoni di ogni altra approvazione. Qui
            # ne comparivano due: su Telegram la bozza da regola aveva
            # Modifica e sulla toast no, cioe' l'azione piu' utile —
            # 'rifalla cosi'' — mancava proprio sul canale da cui si
            # approva col PC davanti.
            actions = policy.toast_actions(request_id)
            policy.notify_approval_requested(
                request_id, TOOL, preview,
                message=notify._semi_notify_text(rule, full, body, request_id,
                                                 unchecked=unchecked),
                buttons=buttons, actions=actions)
        _log(f"semi: {request_id} in attesa ({rule_id}, {sender})", w.verbose)
        return "awaiting_approval"

    # auto: la richiesta nasce approvata dalla regola, poi si esegue
    # subito con lo stesso percorso consume→execute. L'audit porta
    # automode:<rule_id> e la notifica (B5) parte DOPO, con l'esito
    # vero: "inviata" solo se il provider ha detto si'.
    policy.store().approve(request_id, by=f"automode:{rule_id}")
    try:
        result = _execute_reply(request_id, args)
        ok = bool(result.get("success", True)) if isinstance(result, dict) else bool(result)
    except Exception as e:
        rs.record(rule_id, account_id, message_id, sender, "failed",
                  str(e)[:200], request_id)
        policy.notify_approval_requested(
            request_id, TOOL, preview,
            message=notify._auto_notify_text(rule, full, body, ok=False))
        return "failed"
    rs.record(rule_id, account_id, message_id, sender,
              "sent" if ok else "failed", "" if ok else "send-failed",
              request_id)
    policy.notify_approval_requested(
        request_id, TOOL, preview,
        message=notify._auto_notify_text(rule, full, body, ok))
    _log(f"auto: {'inviata' if ok else 'INVIO FALLITO'} ({rule_id} → {sender})",
         w.verbose)
    return "sent" if ok else "failed"
