# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""CLI di amministrazione di GigaMail.

Tutte le operazioni che toccano credenziali vivono QUI e mai nei tool MCP:
un agente (o una prompt injection dentro una mail) non può aggiungere account,
fare login o leggere segreti.

Comandi:
  gigamail login                    Device flow Microsoft (codice + link)
  gigamail logout
  gigamail accounts list
  gigamail accounts add-imap
  gigamail accounts remove <id>
  gigamail index [account_id]       Indicizza lo storico nell'indice locale
  gigamail purge <account_id>       Cancella i dati locali di un account
"""
import argparse
import getpass
import os
import sys
import time
from pathlib import Path

from gigamail.core import accounts as _core_accounts  # noqa: F401


def cmd_login(_args) -> int:
    from gigamail.core import accounts as core_accounts
    from gigamail.core import auth

    try:
        data = auth.get_login_url()
    except auth.LoginUnavailable as e:
        print(f"Login non disponibile: {e}")
        return 1
    print(f"\nApri: {data['verification_uri']}")
    print(f"Codice: {data['user_code']}")
    input("\nPremi INVIO dopo aver completato il login nel browser... ")
    result = auth.complete_login(data["flow"])
    if not result:
        print("Login non riuscito.")
        return 1
    # The same path as the console: signing in again renews the account
    # that is already there instead of adding a second copy of it.
    name, email_addr, username, token_cache = auth.signed_in_account(result)
    known = core_accounts.find_microsoft_account(email_addr, username)
    acc_id = core_accounts.save_microsoft_sign_in(name, email_addr, token_cache, username)
    done = "aggiornato" if known is not None else "aggiunto"
    print(f"Account Microsoft {done}: {email_addr} (id={acc_id})")
    return 0


def cmd_logout(_args) -> int:
    from gigamail.core import auth
    auth.logout()
    print("Logout eseguito.")
    return 0


def cmd_accounts_list(_args) -> int:
    from gigamail.core import accounts as core_accounts
    rows = core_accounts.get_accounts()
    if not rows:
        print("Nessun account configurato. Usa 'login' o 'accounts add-imap'.")
        return 0
    for a in rows:
        active = "*" if a.get("active") else " "
        print(f"{active} [{a['id']}] {a.get('email')} ({a.get('type', 'microsoft')})")
    return 0


def cmd_accounts_add_imap(_args) -> int:
    from gigamail.core import accounts as core_accounts
    print("Configurazione account IMAP/SMTP")
    name = input("Nome visualizzato: ").strip()
    email_addr = input("Email: ").strip()
    password = getpass.getpass("Password (o password per le app): ")
    imap_host = input("Host IMAP (es. imaps.aruba.it): ").strip()
    imap_port = int(input("Porta IMAP [993]: ").strip() or "993")
    smtp_host = input("Host SMTP (es. smtps.aruba.it): ").strip()
    smtp_port = int(input("Porta SMTP [465]: ").strip() or "465")
    acc_id = core_accounts.add_imap_account(
        name, email_addr, password,
        imap_host=imap_host, imap_port=imap_port,
        smtp_host=smtp_host, smtp_port=smtp_port,
    )
    print(f"Account IMAP aggiunto: {email_addr} (id={acc_id})")
    return 0


def cmd_accounts_tls(args) -> int:
    """Il certificato TLS del server IMAP/SMTP si verifica sempre. Un
    server con certificato self-signed si accetta solo per l'account che
    lo dichiara, e solo dopo la verifica dell'utente fisico: abbassare la
    guardia sul canale che porta la password non lo decide un agente."""
    from gigamail import consent
    from gigamail.core import accounts as core_accounts
    acc = core_accounts.get_account_by_id(args.account_id)
    if not acc or acc.get("type") != "imap":
        print(f"Account {args.account_id}: non e' un account IMAP (vedi 'accounts list').")
        return 1
    if args.insecure:
        try:
            ok = consent.require_human(
                f"GigaMail: accettare certificati non verificati per {acc.get('email')}")
        except consent.ConsentUnavailable as e:
            print(f"Impossibile da CLI: {e}")
            return 2
        if not ok:
            print("Verifica non superata o annullata: nulla e' cambiato.")
            return 1
    core_accounts.set_insecure_tls(args.account_id, bool(args.insecure))
    print(f"{acc.get('email')}: certificato TLS "
          + ("NON verificato (self-signed accettato)." if args.insecure
             else "verificato."))
    return 0


def cmd_accounts_remove(args) -> int:
    from gigamail.core import accounts as core_accounts
    a = core_accounts.get_account_by_id(args.account_id)
    if not a:
        print(f"Account {args.account_id} inesistente.")
        return 1
    confirm = input(f"Rimuovere {a.get('email')}? [y/N] ").strip().lower()
    if confirm != "y":
        print("Annullato.")
        return 0
    core_accounts.delete_account(args.account_id)
    print("Account rimosso. (Dati locali: usa 'purge' per cancellarli)")
    return 0


def _resolve_account_id(account_id):
    from gigamail.core import accounts as core_accounts
    if account_id:
        return account_id
    active = core_accounts.get_active_account()
    return active["id"] if active else None


def cmd_identity_show(args) -> int:
    from gigamail.core import accounts as core_accounts
    aid = _resolve_account_id(args.account_id)
    if not aid:
        print("Nessun account. Usa 'login' o 'accounts add-imap'.")
        return 1
    ident = core_accounts.get_identity(aid)
    print(f"Identita account {aid}:")
    for k in ("who_am_i", "what_i_do", "tone", "key_info"):
        print(f"  {k}: {ident.get(k) or '(vuoto)'}")
    paths = ident.get("file_paths") or []
    print(f"  file di conoscenza ({len(paths)}):")
    for p in paths:
        print(f"    - {p}")
    return 0


def cmd_identity_set(args) -> int:
    from gigamail.core import accounts as core_accounts
    aid = _resolve_account_id(args.account_id)
    if not aid:
        print("Nessun account.")
        return 1
    ident = core_accounts.get_identity(aid)
    print("Invio vuoto = mantieni il valore attuale.\n")
    fields = {}
    for key, label in (
        ("who_am_i", "Chi sono (es. 'Paolo, titolare di ...')"),
        ("what_i_do", "Cosa faccio (attivita, servizi)"),
        ("tone", "Tono delle risposte (es. formale, diretto)"),
        ("key_info", "Info chiave (orari, condizioni, note ricorrenti)"),
    ):
        current = ident.get(key) or ""
        val = input(f"{label}\n  [{current[:60]}]: ").strip()
        fields[key] = val or current
    core_accounts.set_identity(aid, file_paths=ident.get("file_paths") or [], **fields)
    print("Identita salvata.")
    return 0


def cmd_identity_signature(args) -> int:
    from gigamail import policy
    from gigamail.core import signature
    it = policy.user_lang() == "it"
    aid = _resolve_account_id(args.account_id)
    if not aid:
        print("Nessun account." if it else "No account.")
        return 1
    changing = args.clear or args.text is not None
    if changing:
        # A shell argument cannot hold a new line: "\n" written as two
        # characters stands for one.
        text = "" if args.clear else args.text.replace("\\n", "\n")
        try:
            signature.save(aid, text)
        except ValueError as e:
            print(e)
            return 1
    value = signature.get(aid)
    if not value:
        print(f"Account {aid}: nessuna firma." if it
              else f"Account {aid}: no signature.")
        return 0
    if changing:
        print(f"Firma dell'account {aid} salvata:" if it
              else f"Signature of account {aid} saved:")
    else:
        print(f"Firma dell'account {aid}:" if it
              else f"Signature of account {aid}:")
    print(value)
    return 0


def cmd_identity_add_file(args) -> int:
    import os

    from gigamail.core import accounts as core_accounts
    aid = _resolve_account_id(args.account_id)
    if not aid:
        print("Nessun account.")
        return 1
    path = os.path.abspath(args.path)
    if not os.path.exists(path):
        print(f"Percorso inesistente: {path}")
        return 1
    ident = core_accounts.get_identity(aid)
    paths = ident.get("file_paths") or []
    if path in paths:
        print("Gia registrato.")
        return 0
    paths.append(path)
    core_accounts.set_identity(
        aid, who_am_i=ident.get("who_am_i") or "",
        what_i_do=ident.get("what_i_do") or "", tone=ident.get("tone") or "",
        key_info=ident.get("key_info") or "", file_paths=paths,
    )
    kind = "cartella" if os.path.isdir(path) else "file"
    print(f"Registrato ({kind}): {path}")
    print("L'agente ora puo leggerlo con list_knowledge_files / read_knowledge_file.")
    return 0


def cmd_identity_remove_file(args) -> int:
    import os

    from gigamail.core import accounts as core_accounts
    aid = _resolve_account_id(args.account_id)
    if not aid:
        print("Nessun account.")
        return 1
    ident = core_accounts.get_identity(aid)
    paths = ident.get("file_paths") or []
    target = os.path.abspath(args.path)
    remaining = [p for p in paths if p != target and p != args.path]
    if len(remaining) == len(paths):
        print("Percorso non trovato tra quelli registrati (usa 'identity show').")
        return 1
    core_accounts.set_identity(
        aid, who_am_i=ident.get("who_am_i") or "",
        what_i_do=ident.get("what_i_do") or "", tone=ident.get("tone") or "",
        key_info=ident.get("key_info") or "", file_paths=remaining,
    )
    print("Rimosso.")
    return 0


def _cli_who() -> str:
    import getpass
    try:
        return f"cli:{getpass.getuser()}"
    except Exception:
        return "cli"


def _attendi_invio() -> None:
    """Tiene aperta la finestra aperta da una toast finche' l'utente non
    ha letto. Se lo standard input non c'e' (finestra senza console,
    esecuzione da script) non si muore con un traceback: l'ultima cosa
    che l'utente vedrebbe sarebbe un errore che non lo riguarda."""
    try:
        input("Premi INVIO per chiudere... ")
    except (EOFError, KeyboardInterrupt):
        pass


def _spiega_richiesta_assente(rid: str) -> None:
    """Una notifica premuta dopo che la sua richiesta e' sparita.

    Capita di continuo: la toast resta nel centro notifiche piu' a
    lungo della richiesta che annuncia, e chi la preme si vede
    rispondere \"inesistente\" — che sembra un guasto del programma
    invece di 'questa e' vecchia, non devi fare niente'. Dire quante
    richieste ci sono davvero in attesa chiude la domanda sul
    nascere."""
    from gigamail import policy
    print(f"Richiesta '{rid}' non trovata: questa notifica e' vecchia.")
    try:
        pendenti = policy.store().list_pending()
    except Exception:
        return
    if not pendenti:
        print("Non c'e' nessuna richiesta in attesa: non devi fare nulla.")
        return
    print(f"In attesa adesso: {len(pendenti)}.")
    for r in pendenti:
        print(f"  {r['request_id']}  [{r['tool']}]  "
              f"{r['preview'].get('to') or ''}")

def _fmt_preview(preview: dict, limit: int = 300) -> str:
    """`limit=0`: nessun troncamento — per chi legge per decidere."""
    righe = []
    for k, v in (preview or {}).items():
        v = str(v)
        if limit and len(v) > limit:
            v = v[:limit] + "…"
        righe.append(f"    {k}: {v}")
    return "\n".join(righe) or "    (nessuna anteprima)"


def cmd_approvals_list(_args) -> int:
    from gigamail import policy
    pending = policy.store().list_pending()
    if not pending:
        print("Nessuna richiesta in attesa.")
        return 0
    print(f"{len(pending)} richiesta/e in attesa di approvazione:\n")
    for r in pending:
        import time as _t
        eta = int(r["expires_at"] - _t.time())
        print(f"  {r['request_id']}  [{r['tool']}]  scade tra {eta // 60}m{eta % 60:02d}s")
        print(_fmt_preview(r["preview"]))
        print()
    print("Approva con:  gigamail approvals approve <request_id>")
    print("Rifiuta con:  gigamail approvals reject <request_id>")
    return 0


def _print_thread_drift(rec) -> None:
    """Mails that arrived in the thread after a reply that waited was
    drafted, printed above the OS prompt: at the terminal the person reads
    them right here, so the approval is not held back (core/thread_drift).
    A reply approved soon after its draft is not looked at."""
    from gigamail import policy
    from gigamail.core import thread_drift
    try:
        if not thread_drift.worth_checking(rec):
            return
        drift = thread_drift.check(rec)
    except Exception:   # never stop an approval over a lookup
        return
    if drift.get("new") or drift.get("own"):
        _console_utf8()
        _print_safe(thread_drift.text(drift, policy.user_lang() == "it") + "\n")


def cmd_approvals_approve(args) -> int:
    """Approva una richiesta. L'approvazione richiede una verifica
    dell'utente fisico (Windows Hello / Touch ID): un processo — incluso
    l'agente, se ha una shell — puo' lanciare questo comando ma non puo'
    superare il prompt. Niente `--yes`: era la scorciatoia che un agente
    avrebbe usato. Se la macchina non ha un backend di consenso, il
    comando rifiuta e indica la console."""
    from gigamail import consent, policy
    rec = policy.store().get(args.request_id)
    if not rec:
        _spiega_richiesta_assente(args.request_id)
        return 1
    if rec["tool"] in policy.PC_ONLY_TOOLS:
        # A rule, identity or file search request: the user decides having read ALL of it, so the
        # title and the whole text, uncut. It carries │ → ⚠ •, which a
        # cp1252 console cannot print: a replaced character, never a crash
        # before the prompt.
        _console_utf8()
        preview = rec.get("preview") or {}
        _print_safe(f"Tool: {rec['tool']}\n{preview.get('subject') or ''}\n\n"
                    f"{preview.get('body') or ''}\n")
        if rec["tool"] == "web_search":
            # the search runs at the approval and the command waits for it
            _print_safe(("Dopo la verifica la ricerca parte e può richiedere fino a due "
                         "minuti: attendi.\n") if policy.user_lang() == "it" else
                        "After the check the search starts and can take up to two "
                        "minutes: wait for it.\n")
    else:
        print(f"Tool: {rec['tool']}\nAnteprima:\n{_fmt_preview(rec['preview'])}\n")
        _print_thread_drift(rec)
    reason = f"GigaMail: approvare {rec['tool']} ({args.request_id})?"
    try:
        ok = consent.require_human(reason)
    except consent.ConsentUnavailable as e:
        print(f"Impossibile approvare da CLI: {e}")
        return 2
    if not ok:
        motivo = consent.last_reason()
        print("Verifica non superata"
              + (f": {motivo}." if motivo else " o annullata.")
              + " La richiesta resta in attesa e non e' partito nulla.")
        return 1
    if not policy.store().approve(args.request_id, by=_cli_who(), verified=True):
        print("Non approvabile: gia' decisa o scaduta.")
        return 1
    from gigamail import completion
    esito = completion.complete(args.request_id)
    if esito.get("status") != policy.EXECUTED:
        print(f"Approvata ma non eseguita: {esito.get('error') or esito.get('status')}")
        return 1
    ok = esito.get("outcome") in ("ok", "dryrun")
    print("Approvata ed eseguita." if ok
          else f"Approvata, ma l'esecuzione e' fallita ({esito.get('error') or esito.get('outcome')}).")
    if ok and completion.partly_sent(esito):
        print(completion.partly_sent(esito))
    return 0 if ok else 1


def cmd_approvals_check(args) -> int:
    """Which human check this machine can make, and a real prompt to
    prove it. For the PC where the Hello window never appears: the
    outcome names the cause (package missing, Hello not set up, policy,
    prompt cancelled) instead of a generic refusal."""
    from gigamail import consent
    stato = consent.check()
    print(f"Python: {stato['python']}")
    if stato["backend"]:
        print(f"Backend di conferma: {stato['backend']}")
    else:
        print("Backend di conferma: NESSUNO")
        if stato["reason"]:
            print(f"Motivo: {stato['reason']}")
        return 2
    if getattr(args, "no_prompt", False):
        return 0
    print("Apro una verifica di prova: rispondi al prompt del sistema...")
    try:
        ok = consent.require_human("GigaMail: prova di verifica (approvals check)")
    except consent.ConsentUnavailable as e:
        print(f"Impossibile aprire il prompt: {e}")
        return 2
    if ok:
        print("Verifica superata: il prompt funziona da questo processo.")
        return 0
    motivo = consent.last_reason()
    print("Verifica NON superata" + (f": {motivo}" if motivo else "") + ".")
    return 1


def cmd_approvals_revoke(args) -> int:
    """Ritira un'approvazione non ancora eseguita.

    Non chiede Hello di proposito: revocare impedisce un'azione, non
    ne autorizza una. Chiedere una verifica per fermare qualcosa
    significa che, con Hello non disponibile, la mail sbagliata parte
    lo stesso."""
    from gigamail import policy
    rec = policy.store().get(args.request_id)
    if not rec:
        _spiega_richiesta_assente(args.request_id)
        return 1
    if rec["status"] == policy.EXECUTED:
        print("Gia' ESEGUITA: quell'azione e' stata compiuta e non si "
              "annulla da qui.")
        return 1
    if rec["status"] == policy.REJECTED:
        print("Gia' rifiutata: niente da revocare.")
        return 0
    print(f"Tool: {rec['tool']}\nAnteprima:\n{_fmt_preview(rec['preview'])}")
    if policy.store().revoke(args.request_id, by=_cli_who()):
        print(f"Revocata ({args.request_id}). Non e' partita e non "
              "partira'.")
        return 0
    print("Non revocabile: nel frattempo e' stata eseguita.")
    return 1


def cmd_approvals_reject(args) -> int:
    from gigamail import policy
    if policy.store().reject(args.request_id, by=_cli_who()):
        print("Rifiutata.")
        return 0
    print("Non rifiutabile: gia' decisa o scaduta.")
    return 1


def _hello_or_refuse(reason: str):
    """Verifica dell'utente fisico per le operazioni sulle regole. Ritorna
    il timestamp della verifica, o None (e spiega) se negata/impossibile.
    Fail-closed: senza backend di consenso le regole non si creano da CLI."""
    import time as _t

    from gigamail import consent
    try:
        ok = consent.require_human(reason)
    except consent.ConsentUnavailable as e:
        print(f"Impossibile: {e}")
        return None
    if not ok:
        motivo = consent.last_reason()
        print("Verifica non superata"
              + (f": {motivo}." if motivo else " o annullata.")
              + " Nessuna modifica.")
        return None
    return _t.time()


def cmd_rules_add(args) -> int:
    """Crea una regola di risposta (semi-auto o auto). Con i flag
    (--senders/--folder, --style, --doc...) salta le domande; senza, chiede
    interattivamente. In entrambi i casi la conferma finale e' Windows
    Hello / Touch ID: una regola e' una pre-approvazione, e nasce solo
    dalle mani dell'utente fisico."""
    import os as _os

    from gigamail.core import accounts as core_accounts
    from gigamail.core import rules as rules_mod

    aid = _resolve_account_id(getattr(args, "account_id", None))
    if not aid:
        print("Nessun account. Usa 'login' o 'accounts add-imap'.")
        return 1
    acc = core_accounts.get_account_by_id(aid)
    if not acc:
        print(f"Account {aid} inesistente (vedi 'accounts list').")
        return 1
    print(f"Nuova regola di risposta per {acc.get('email')} (account {aid})\n")

    flag_senders = getattr(args, "senders", None)
    flag_folder = getattr(args, "folder", None)
    non_interactive = bool(flag_senders or flag_folder)

    if non_interactive:
        if flag_senders and flag_folder:
            print("--senders e --folder sono alternativi.")
            return 1
        if flag_senders:
            kind = "senders"
            values = [v.strip().lower() for v in flag_senders.split(",") if v.strip()]
        else:
            kind = "folder"
            values = [flag_folder.strip()]
        style = getattr(args, "style", None) or ""
        docs = []
        for p in getattr(args, "doc", None) or []:
            p = _os.path.abspath(p)
            if not _os.path.exists(p):
                print(f"Documento inesistente: {p}")
                return 1
            docs.append(p)
        mode = getattr(args, "mode", None) or "semi"
        if mode not in rules_mod.MODES:
            print(f"Modalita' '{mode}' non valida (semi|auto).")
            return 1
        first_contact = getattr(args, "first_contact", None) or "semi"
        daily_cap = getattr(args, "daily_cap", None) or rules_mod.DEFAULT_DAILY_CAP
        cooldown = getattr(args, "cooldown_hours", None)
        cooldown = rules_mod.DEFAULT_COOLDOWN_HOURS if cooldown is None else cooldown
        expiry = getattr(args, "expiry_days", None) or rules_mod.DEFAULT_EXPIRY_DAYS
    else:
        kind = ""
        while kind not in rules_mod.TRIGGER_KINDS:
            kind = input("Trigger — 'senders' (indirizzi) o 'folder' (cartella): ").strip().lower()
        if kind == "senders":
            raw = input("Indirizzi (separati da virgola): ").strip()
            values = [v.strip().lower() for v in raw.split(",") if v.strip()]
        else:
            values = [input("Nome cartella (es. INBOX.Leads): ").strip()]
            print("NB: trigger a cartella = mittente arbitrario. Le barriere "
                  "anti-spam e first_contact:semi restano davanti.")
        style = input("Stile/istruzioni per la risposta: ").strip()
        docs = []
        print("Documenti da cui la bozza puo' pescare (INVIO per terminare).")
        print("Solo questi: niente knowledge globale, niente ricerca in posta.")
        while True:
            p = input("  percorso documento: ").strip()
            if not p:
                break
            p = _os.path.abspath(p)
            if not _os.path.exists(p):
                print(f"  inesistente: {p}")
                continue
            docs.append(p)
        mode = ""
        while mode not in rules_mod.MODES:
            mode = input("Modalita' — 'semi' (ogni invio approvato con Hello) o "
                         "'auto' (invio senza approvazione, entro i limiti): ").strip().lower()
        first_contact = "semi"
        if mode == "auto":
            fc = input("Primo contatto da mittente nuovo: 'semi' (default, "
                       "consigliato) o 'auto': ").strip().lower()
            first_contact = fc if fc in rules_mod.MODES else "semi"

        def _num(prompt, default, cast=int):
            raw = input(f"{prompt} [{default}]: ").strip()
            try:
                return cast(raw) if raw else default
            except ValueError:
                return default

        daily_cap = _num("Tetto risposte/giorno", rules_mod.DEFAULT_DAILY_CAP)
        cooldown = _num("Cooldown per mittente (ore)", rules_mod.DEFAULT_COOLDOWN_HOURS, float)
        expiry = _num("Scadenza regola (giorni)", rules_mod.DEFAULT_EXPIRY_DAYS, float)

    if not values or not all(values):
        print("Trigger vuoto: annullato.")
        return 1
    if first_contact not in rules_mod.MODES:
        print(f"first_contact '{first_contact}' non valido (semi|auto).")
        return 1

    trig = ", ".join(values)
    print(f"\nRiepilogo: [{mode}] {kind}={trig}; docs={len(docs)}; "
          f"cap={daily_cap}/giorno; cooldown={cooldown}h; scade tra {expiry}g")
    cc_list = [v.strip() for v in (getattr(args, "cc", None) or "").split(",")
               if v.strip()]
    allegati_nomi = list(getattr(args, "attach", None) or [])
    if allegati_nomi:
        # Meglio scoprire adesso che un nome non risolve, non fra un mese
        # quando la regola scatta e salta la mail senza che nessuno guardi.
        from gigamail.core import attachments as _att
        risolti, mancanti = _att.resolve(aid, allegati_nomi)
        if mancanti:
            print("Allegati non risolti: " + ", ".join(mancanti))
            print("Usa i nomi come li mostra 'gigamail identity files'.")
            return 1
        print("Allegati fissi: "
              + ", ".join(f["name"] for f in risolti))
    dal_corpo = bool(getattr(args, "reply_to_body_address", False))
    # Deviare il destinatario e' la cosa piu' delicata che questa
    # regola fa: va detta nel prompt che l'utente sta approvando,
    # non solo nel database.
    hello_ts = _hello_or_refuse(
        f"GigaMail: creare la regola {mode.upper()} per {trig}?"
        + (" Le risposte andranno all'indirizzo scritto nel CORPO del messaggio, non al mittente." if dal_corpo else ""))
    if not hello_ts:
        return 1
    rule_id = rules_mod.store().create(
        account_id=aid, trigger_kind=kind, trigger_values=values,
        reply_style=style, doc_paths=docs, mode=mode,
        first_contact=first_contact, daily_cap=daily_cap,
        cooldown_hours=cooldown, expiry_days=expiry,
        created_by=_cli_who(), hello_verified_at=hello_ts,
        reply_to_body_address=bool(getattr(args, "reply_to_body_address",
                                           False)),
        cc=cc_list, attachments=allegati_nomi)
    from gigamail.policy import audit
    audit("rule", {"rule_id": rule_id, "mode": mode, "trigger": values},
          "rule_created", detail=_cli_who())
    print(f"Regola creata: {rule_id}. Il watcher la usa da subito "
          "(avvialo con: gigamail watch).")
    return 0


def cmd_rules_list(_args) -> int:
    import time as _t

    from gigamail.core import rules as rules_mod
    rows = rules_mod.store().list_all()
    if not rows:
        print("Nessuna regola. Creane una con: gigamail rules add")
        return 0
    for r in rows:
        state = "PAUSA" if r["paused"] else ("SCADUTA" if r["expired"] else "attiva")
        days_left = int((r["expires_at"] - _t.time()) / 86400)
        trig = ", ".join(r["trigger_values"])
        print(f"  {r['rule_id']}  [{r['mode']}] {r['trigger_kind']}={trig}  "
              f"({state}, scade tra {max(days_left, 0)}g, "
              f"cap {r['daily_cap']}/g)")
        if r["paused"] and r["pause_reason"]:
            print(f"    motivo pausa: {r['pause_reason']}")
    return 0


def cmd_rules_pause(args) -> int:
    from gigamail.core import rules as rules_mod
    if rules_mod.store().pause(args.rule_id, "pausa manuale"):
        print("Regola in pausa. Riattiva con: gigamail rules resume "
              f"{args.rule_id} (richiede Hello)")
        return 0
    print("Regola inesistente.")
    return 1


def cmd_rules_resume(args) -> int:
    from gigamail.core import rules as rules_mod
    rule = rules_mod.store().get(args.rule_id)
    if not rule:
        print("Regola inesistente.")
        return 1
    hello_ts = _hello_or_refuse(
        f"GigaMail: riattivare la regola {args.rule_id}?")
    if not hello_ts:
        return 1
    rules_mod.store().resume(args.rule_id, hello_ts)
    from gigamail.policy import audit
    audit("rule", {"rule_id": args.rule_id}, "rule_resumed", detail=_cli_who())
    print("Regola riattivata.")
    return 0


def cmd_rules_renew(args) -> int:
    """Another period of the rule's length from now, behind Hello."""
    import time as _t

    from gigamail.core import rules as rules_mod
    from gigamail.policy import audit, user_lang
    it = user_lang() == "it"
    rule = rules_mod.store().get(args.rule_id)
    if not rule:
        print("Regola inesistente." if it else "No such rule.")
        return 1
    days = int(rule["expiry_days"])
    hello_ts = _hello_or_refuse(
        f"GigaMail: rinnovare la regola {args.rule_id} per {days} giorni?" if it
        else f"GigaMail: renew rule {args.rule_id} for {days} days?")
    if not hello_ts:
        return 1
    expires_at = rules_mod.store().renew(args.rule_id, hello_ts)
    audit("rule", {"rule_id": args.rule_id, "expires_at": expires_at},
          "rule_renewed", detail=_cli_who())
    when = _t.strftime("%d/%m/%Y %H:%M", _t.localtime(expires_at))
    print(f"Regola rinnovata: scade il {when}." if it else f"Rule renewed: it expires on {when}.")
    if rule["paused"]:
        print(f"E' ancora in pausa: gigamail rules resume {args.rule_id}" if it
              else f"It is still paused: gigamail rules resume {args.rule_id}")
    return 0


def cmd_rules_remove(args) -> int:
    from gigamail.core import rules as rules_mod
    if rules_mod.store().delete(args.rule_id):
        from gigamail.policy import audit
        audit("rule", {"rule_id": args.rule_id}, "rule_deleted", detail=_cli_who())
        print("Regola eliminata.")
        return 0
    print("Regola inesistente.")
    return 1


def cmd_identity_history(args) -> int:
    """Le copie salvate dell'identity di un account.

    Vivono in %APPDATA%, mai nel repository: contengono l'indirizzo
    dell'ufficio, i prezzi e il modo di trattare i clienti, e il
    repository e' pubblico."""
    from gigamail.core import identity_backup as ib
    aid = _resolve_account_id(getattr(args, "account_id", None))
    if not aid:
        print("Nessun account.")
        return 1
    copie = ib.storia(aid)
    print(f"Copie in {ib.cartella()}")
    if not copie:
        print("  nessuna copia: ne nascera' una alla prossima modifica.")
        return 0
    for p in copie:
        d = ib.leggi(p)
        ki = (d.get("identity") or {}).get("key_info") or ""
        print(f"  {d.get('salvata_il')}  {len(ki):5d} car  "
              f"{__import__('os').path.basename(p)}")
    return 0


def cmd_identity_restore(args) -> int:
    """Riporta l'identity a una copia precedente.

    La copia attuale viene salvata prima di essere sostituita, quindi
    un ripristino sbagliato si annulla ripristinando l'ultima."""
    import os

    from gigamail.core import accounts as core_accounts
    from gigamail.core import identity_backup as ib
    aid = _resolve_account_id(getattr(args, "account_id", None))
    percorso = args.file
    if not os.path.isabs(percorso):
        percorso = os.path.join(ib.cartella(), percorso)
    if not os.path.exists(percorso):
        print(f"Copia inesistente: {percorso}")
        return 1
    d = ib.leggi(percorso)
    ident = d.get("identity") or {}
    if int(d.get("account_id", -1)) != int(aid):
        print(f"Questa copia e' dell'account {d.get('account_id')}, "
              f"non del {aid}. Nessuna modifica.")
        return 1
    print(f"Ripristino la copia del {d.get('salvata_il')} "
          f"({len(ident.get('key_info') or '')} caratteri di key_info).")
    core_accounts.set_identity(
        aid,
        who_am_i=ident.get("who_am_i") or "",
        what_i_do=ident.get("what_i_do") or "",
        tone=ident.get("tone") or "",
        key_info=ident.get("key_info") or "",
        file_paths=ident.get("file_paths") or [],
    )
    print("Fatto. La versione precedente e' stata salvata come nuova copia.")
    return 0


def cmd_identity_backup(args) -> int:
    """Forza una copia adesso, senza aspettare una modifica."""
    from gigamail.core import accounts as core_accounts
    from gigamail.core import identity_backup as ib
    aid = _resolve_account_id(getattr(args, "account_id", None))
    p = ib.snapshot(aid, core_accounts.get_identity(aid))
    if p:
        print(f"Copia salvata: {p}")
    else:
        print("Nessuna modifica dall'ultima copia: non ne serviva una nuova.")
    return 0

def _audit_local_pin(outcome: str) -> None:
    from gigamail.policy import audit
    audit("approvals", {"by": _cli_who()}, outcome)


def cmd_approvals_pin(args) -> int:
    """PIN locale per approvare dove non ci sono Windows Hello ne' Touch ID
    (Linux). Si digita solo in un terminale interattivo; per cambiarlo o
    toglierlo serve quello attuale. Piu' debole di Hello: vedi SECURITY.md."""
    from gigamail import consent
    from gigamail.core import approval_pin
    if consent._WIN or consent._MAC:
        print("Su questa macchina si approva con Windows Hello / Touch ID: "
              "il PIN locale serve solo dove non ci sono (Linux).")
        return 1
    if not consent._terminale():
        print("Il PIN si imposta da un terminale interattivo, non da uno script.")
        return 2
    if consent.local_pin_set():
        bloccato = consent.local_pin_locked()
        if bloccato:
            print(f"PIN bloccato per altri {bloccato}s dopo troppi errori.")
            return 1
        attuale = getpass.getpass("PIN attuale: ").strip()
        if not consent.verify_local_pin(attuale):
            print("PIN errato: nulla e' cambiato.")
            return 1
    if getattr(args, "remove", False):
        consent.set_local_pin("")
        _audit_local_pin("local_pin_removed")
        print("PIN locale rimosso: da qui non si potra' piu' approvare.")
        return 0
    print("Il PIN locale approva invio e cancellazione dove non c'e' Windows")
    print("Hello. Si digita solo in un terminale: un agente che lancia il")
    print("comando da uno script non ha il prompt. Non e' forte come Hello:")
    print("un programma che gira come te puo' leggere lo store dei dati.")
    pin = getpass.getpass("Nuovo PIN (non viene mostrato): ").strip()
    ok, perche = approval_pin.valid_pin(pin)
    if not ok:
        print(perche)
        return 1
    if getpass.getpass("Ripetilo: ").strip() != pin:
        print("I due PIN non coincidono.")
        return 1
    consent.set_local_pin(approval_pin.hash_pin(pin))
    _audit_local_pin("local_pin_set")
    print("PIN locale impostato. Approva con: gigamail approvals approve <id>")
    return 0


def cmd_telegram_pin(args) -> int:
    """Imposta (o rimuove) il PIN che serve per approvare da Telegram.

    Da qui in poi un tap su Approva non basta: il bot chiede il PIN e
    approva solo se e' giusto. Serve a chiudere il buco che
    l'approvazione da telefono apre — chi ha il telefono sbloccato
    puo' dire di si' — senza rinunciare alla comodita' di decidere
    fuori casa.

    Il PIN si sceglie dietro Hello, come tutto cio' che allarga i
    poteri di un canale, e viene salvato solo come hash scrypt."""
    from gigamail.core import approval_pin
    from gigamail.core import rules as rules_mod
    rs = rules_mod.store()

    if getattr(args, "remove", False):
        hello_ts = _hello_or_refuse(
            "GigaMail: RIMUOVERE il PIN per approvare da Telegram? "
            "Dopo, un tap sul telefono bastera' ad approvare.")
        if not hello_ts:
            return 1
        rs.kv_set("tg_approve_pin", "")
        rs.kv_set("tg_pin_fails", "0")
        rs.kv_set("tg_pin_locked_until", "0")
        audit_pin("pin_removed")
        print("PIN rimosso: su Telegram un tap su Approva ora invia.")
        return 0

    print("Il PIN protegge l'approvazione da Telegram: dopo il tap su")
    print("Approva il bot lo chiede, e senza PIN giusto non invia nulla.")
    print("ATTENZIONE: il PIN viaggia nella chat. GigaMail cancella il")
    print("messaggio subito, ma non e' come Windows Hello: e' una")
    print("barriera contro il telefono lasciato sbloccato, non contro chi")
    print("controlla il tuo account Telegram.")
    pin = getpass.getpass("Nuovo PIN (non viene mostrato): ").strip()
    ok, perche = approval_pin.valid_pin(pin)
    if not ok:
        print(perche)
        return 1
    if getpass.getpass("Ripetilo: ").strip() != pin:
        print("I due PIN non coincidono.")
        return 1
    hello_ts = _hello_or_refuse(
        "GigaMail: impostare il PIN per approvare da Telegram?")
    if not hello_ts:
        return 1
    rs.kv_set("tg_approve_pin", approval_pin.hash_pin(pin))
    rs.kv_set("tg_pin_fails", "0")
    rs.kv_set("tg_pin_locked_until", "0")
    audit_pin("pin_set")
    print("PIN impostato. Da ora il tap su Approva chiede il PIN;")
    print("tre errori bloccano l'approvazione da Telegram per 15 minuti.")
    return 0


def audit_pin(outcome: str) -> None:
    from gigamail.policy import audit
    audit("telegram", {"by": _cli_who()}, outcome)


def cmd_telegram_setup(args) -> int:
    """Configura Telegram come canale di notifica e (opzionale, dietro
    Hello) di approvazione. Il token si digita a video e NON e' un
    argomento: niente cronologia di shell, niente agente che lo vede."""
    import json as _json

    from gigamail.core import telegram_channel
    existing = telegram_channel.load_config() or {}
    # chat_id: dal blocco telegram esistente, o dal vecchio comando curl
    default_chat = existing.get("chat_id")
    if not default_chat:
        try:
            with open(telegram_channel._config_path(), encoding="utf-8-sig") as f:
                cmd = (_json.load(f) or {}).get("command") or []
            for c in cmd:
                if str(c).startswith("chat_id="):
                    default_chat = int(str(c).split("=", 1)[1])
        except Exception:
            pass
    print("Telegram — il tuo chat_id e' il tuo user id (chiedilo a @userinfobot).")
    raw = input(f"chat_id [{default_chat or ''}]: ").strip()
    try:
        chat_id = int(raw) if raw else int(default_chat)
    except (TypeError, ValueError):
        print("chat_id non valido.")
        return 1
    token = getpass.getpass("Token del bot (da @BotFather, non viene mostrato): ").strip()
    if not token and existing.get("token"):
        token = existing["token"]
        print("(token invariato)")
    if not token or ":" not in token:
        print("Token mancante o malformato (atteso numeri:lettere).")
        return 1
    approve = bool(getattr(args, "approve", False))
    if approve:
        print("\nATTENZIONE: con --approve un tap su Telegram INVIA la mail. "
              "Il tuo telefono diventa un dispositivo di approvazione, come "
              "il PIN di Windows Hello. Chi ha il telefono sbloccato puo' dire si'.")
        hello_ts = _hello_or_refuse(
            "GigaMail: abilitare l'APPROVAZIONE delle risposte da Telegram "
            f"(chat {chat_id})?")
        if not hello_ts:
            return 1
    telegram_channel.save_config(token, chat_id, approve)
    # La chat FIDATA per l'approvazione e' quella registrata QUI, dietro
    # Hello: se qualcuno riscrive notify.json con un'altra chat, il watcher
    # disabilita l'approvazione e revoca le pending finche' il setup
    # verificato non viene rifatto (hardening da u/Secondmindsystems).
    from gigamail.core import rules as _rules
    _rules.store().kv_set("tg_trusted_chat", str(chat_id) if approve else "")
    _rules.store().kv_set("tg_mismatch_alerted", "")
    from gigamail.policy import audit
    audit("telegram", {"chat_id": chat_id, "approve": approve},
          "telegram_configured", detail=_cli_who())
    tg = telegram_channel.channel()
    ok = tg.send("GigaMail: canale Telegram configurato"
                 + (" — approvazione ABILITATA." if approve else
                    " — solo notifiche e rifiuto (approva dal PC).")) if tg else False
    print("Configurato." + (" Messaggio di prova inviato." if ok else
                            " ATTENZIONE: il messaggio di prova NON e' partito (token/chat_id?)."))
    return 0 if ok else 1


def cmd_zoom_setup(_args) -> int:
    """Collega Zoom con un'app Server-to-Server OAuth dell'utente. Il
    Client Secret si digita a video e NON e' un argomento: niente
    cronologia di shell, niente agente che lo vede."""
    from gigamail.core import zoom
    print("Zoom: serve un'app Server-to-Server OAuth del tuo account.")
    print("  1. marketplace.zoom.us > Develop > Build App > Server-to-Server OAuth")
    print("  2. Scopes: meeting:write:meeting:admin, meeting:update:meeting:admin,")
    print("     meeting:delete:meeting:admin, user:read:user:admin")
    print("  3. Activate, poi incolla qui Account ID, Client ID e Client Secret.")
    account_id = input("Account ID: ").strip()
    client_id = input("Client ID: ").strip()
    segreto = getpass.getpass("Client Secret (non viene mostrato): ").strip()
    if not (account_id and client_id and segreto):
        print("Dati mancanti: nessuna modifica.")
        return 1
    zoom.salva_config(account_id, client_id, segreto)
    try:
        email = zoom.verifica()
    except Exception as e:
        print(f"Salvato, ma Zoom rifiuta la verifica: {e}")
        print("Controlla gli scopes e che l'app sia attivata, poi: gigamail zoom test")
        return 1
    from gigamail.policy import audit
    audit("zoom", {"zoom_account": account_id}, "zoom_configured",
          detail=_cli_who())
    print(f"Zoom collegato ({email}). Le video call confermate avranno il link.")
    return 0


def cmd_zoom_test(_args) -> int:
    from gigamail.core import zoom
    if not zoom.configurato():
        print("Zoom non collegato: gigamail zoom setup")
        return 1
    try:
        print(f"Zoom funziona: account {zoom.verifica()}.")
        return 0
    except Exception as e:
        print(f"Zoom non risponde come dovrebbe: {e}")
        return 1


def cmd_zoom_remove(_args) -> int:
    from gigamail.core import zoom
    zoom.rimuovi_config()
    from gigamail.policy import audit
    audit("zoom", {}, "zoom_removed", detail=_cli_who())
    print("Credenziali Zoom rimosse: le video call non avranno piu' il link automatico.")
    return 0


def cmd_telegram_test(_args) -> int:
    from gigamail.core import telegram_channel
    tg = telegram_channel.channel()
    if not tg:
        print("Telegram non configurato: gigamail telegram setup")
        return 1
    ok = tg.send("GigaMail: messaggio di prova.")
    print("Inviato." if ok else "Invio fallito (token/chat_id?).")
    return 0 if ok else 1


def cmd_desktop_setup(args) -> int:
    """Una volta per PC: rende cliccabili i bottoni della toast.
    Scrive HKLM\\Software\\Classes\\gigamail (serve admin: prompt UAC) e il
    collegamento Start Menu con l'AppID. Senza, le toast arrivano senza
    bottoni e si approva da CLI/console/Telegram."""
    import sys as _sys

    from gigamail.core import desktop_notify
    if _sys.platform != "win32":
        print("Solo Windows: su macOS/Linux la notifica e' solo informativa.")
        return 0
    desktop_notify._win_register_aumid()
    if getattr(args, "check", False):
        print("Bottoni toast:", "ATTIVI" if desktop_notify.protocol_registered()
              else "non attivi (esegui: gigamail desktop-setup)")
        return 0
    if desktop_notify.protocol_registered():
        print("Gia' configurato: i bottoni della toast sono attivi.")
        return 0
    print("Registro lo schema gigamail:// a livello macchina: conferma il "
          "prompt UAC di Windows...")
    ok = desktop_notify.register_protocol_machine()
    print("Fatto: i bottoni della toast aprono l'approvazione (Hello)." if ok
          else "Non registrato (UAC negato o errore). Le toast restano senza bottoni.")
    return 0 if ok else 1


def cmd_open_url_show(rid: str) -> int:
    """gigamail://show — il bottone "Leggi". Mostra l'anteprima INTERA
    (niente troncamento: il corpo della mail e' esattamente cio' che
    l'umano deve leggere prima di decidere), poi chiede se decidere qui.

    Leggere e decidere sono lo stesso momento: mandare l'umano a ripescare
    la toast dal centro notifiche dopo che ha finito di leggere e' il modo
    piu' sicuro di fargli premere Approva senza rileggere. Il cancello non
    si abbassa: "approva" passa da cmd_approvals_approve, quindi da Windows
    Hello, esattamente come il bottone della toast."""
    from gigamail import policy
    rec = policy.store().get(rid)
    if not rec:
        _spiega_richiesta_assente(rid)
        _attendi_invio()
        return 1
    import time as _t
    eta = int(rec["expires_at"] - _t.time())
    stato = "scaduta" if rec["expired"] else f"scade tra {eta // 60}m{eta % 60:02d}s"
    print(f"Richiesta {rid}  [{rec['tool']}]  {rec['status']}, {stato}")
    print()
    print(_fmt_preview(rec["preview"], limit=0))
    print()
    if rec["status"] != policy.PENDING or rec["expired"]:
        _attendi_invio()
        return 0

    class _A:
        request_id = rid

    scelta = input("[a] approva (Windows Hello)  [r] rifiuta  "
                   "[INVIO] decido dopo: ").strip().lower()
    if scelta.startswith("a"):
        rc = cmd_approvals_approve(_A)
    elif scelta.startswith("r"):
        rc = cmd_approvals_reject(_A)
    else:
        print(f"Nessuna decisione. Approva con:  gigamail approvals approve {rid}")
        rc = 0
    _attendi_invio()
    return rc


def _retry_di_regola(rid: str, nota: str) -> bool:
    """Se la richiesta e' una bozza nata da una regola, la rimette in
    coda con la nota: il watcher la riscrive e la ripropone (lo stesso
    che fa il popup della console: watcher.approvals.requeue_with_note)."""
    try:
        from gigamail.watcher.approvals import requeue_with_note
        return requeue_with_note(rid, nota)
    except Exception:
        return False


def cmd_open_url_edit(rid: str) -> int:
    """gigamail://edit — il bottone "Modifica". Non esiste un modo sicuro
    di riscrivere qui il testo che l'agente ha proposto: la richiesta e'
    congelata a cio' che verrebbe eseguito. Quindi "modifica" = rifiuta
    QUESTA e lascia scritto cosa cambiare, cosi' l'agente ripropone. Il
    rifiuto e' l'unica decisione che un canale non-Hello puo' prendere:
    chiude una porta, non ne apre una."""
    from gigamail import policy
    rec = policy.store().get(rid)
    if not rec:
        _spiega_richiesta_assente(rid)
        return 1
    print(f"Tool: {rec['tool']}")
    print("Anteprima:")
    print(_fmt_preview(rec["preview"], limit=0))
    print()
    nota = input("Cosa vuoi cambiare? (INVIO a vuoto = lascio tutto com'e') ").strip()
    if not nota:
        print("Nessuna modifica: la richiesta resta in attesa.")
        return 0
    if not policy.store().revoke(rid, by=f"{_cli_who()} modifica: {nota[:200]}"):
        print("Non modificabile: gia' eseguita.")
        return 1
    print()
    if _retry_di_regola(rid, nota):
        print("Bozza annullata e rimessa in coda con la tua nota:")
        print(f"  {nota}")
        print("Il watcher la riscrive al prossimo giro e te la ripropone.")
    else:
        print("Richiesta annullata. Riporta questa nota all'agente:")
        print(f"  {nota}")
    return 0


def _console_utf8() -> None:
    """La finestra aperta da una toast eredita la codepage di Windows
    (cp1252): stampare li' il corpo di una mail vera — un'emoji, un
    nome cinese — la farebbe morire di UnicodeEncodeError proprio
    mentre l'umano sta leggendo per decidere. Meglio un carattere
    sostituito che una finestra che sparisce."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _print_safe(text: str) -> None:
    """print, or, on a stream that still cannot encode the text, the same
    text with the characters it cannot show replaced."""
    try:
        print(text)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        print(text.encode(enc, errors="replace").decode(enc, errors="replace"))


def _tr(it: str, en: str) -> str:
    from gigamail import policy
    return it if policy.user_lang() == "it" else en


def _ask_outcome(row: dict, code: str = "") -> None:
    """A "how did the appointment go" question in the terminal: the
    outcome (unless a notification button already gave it) and the
    meeting notes, which go into the contact's notes."""
    from gigamail.watcher import after_appointment as after
    print(after.question(row))
    if row.get("outcome"):
        print(after.outcome_message({"row": row, "already": row["outcome"]}))
    else:
        if not code:
            choice = input(_tr(
                "[s] si e' presentato  [n] non si e' presentato  "
                "[r] rimandato  [INVIO] dopo: ",
                "[s] showed up  [n] didn't show up  [p] postponed  "
                "[ENTER] later: ")).strip().lower()
            # "r" is "rimandato", "p" is "postponed".
            code = {"s": "s", "n": "n", "r": "p", "p": "p"}.get(choice[:1], "")
        if not code:
            print(_tr("Nessuna risposta: te lo richiedo con  gigamail debrief",
                      "No answer: I'll ask again with  gigamail debrief"))
            return
        result = after.record_outcome(row["key"], code)
        print(after.outcome_message(result))
        if result.get("outcome") != "showed_up":
            return
    notes = input(_tr("Due righe su com'e' andata (cosa gli interessa, cosa "
                      "avete visto), INVIO per niente: ",
                      "A couple of lines on how it went (what they're "
                      "interested in, what you looked at), ENTER for none: ")
                  ).strip()
    if notes:
        print(after.notes_message(after.add_notes(row["key"], notes)))


def cmd_debrief(_args) -> int:
    """Past appointments GigaMail doesn't know the outcome of yet."""
    from gigamail.watcher import after_appointment as after
    _console_utf8()
    rows = after.unanswered()
    if not rows:
        print(_tr("Nessun appuntamento in attesa di risposta.",
                  "No appointment awaiting an answer."))
        return 0
    for row in rows:
        print()
        _ask_outcome(row)
    return 0


def cmd_open_url_outcome(key: str, code: str) -> int:
    """gigamail://outcome — the buttons of the "how did the appointment
    go" notification. Approves nothing: it records the user's answer about
    their own appointment, hence no Hello."""
    from gigamail.core import appointments
    row = appointments.store().outcome_by_key(key)
    if not row:
        print(_tr("Questa domanda non si trova piu'.",
                  "This question is no longer known."))
        _attendi_invio()
        return 1
    try:
        _ask_outcome(row, code)
    except (EOFError, KeyboardInterrupt):
        pass
    _attendi_invio()
    return 0


def cmd_open_url_reply(key: str) -> int:
    """gigamail://reply — the Reply button of a client-reply alert on the
    desktop. Asks what to answer and queues it: the watcher, where the
    agent runs, drafts it and sends it for approval. Sends nothing."""
    from gigamail.watcher import tg_risposte
    ctx = tg_risposte.contesto(key)
    if not ctx:
        print(_tr("Questo avviso non si trova piu': non so a quale mail rispondere.",
                  "This alert is no longer known: I don't know which mail to answer."))
        _attendi_invio()
        return 1
    who = ctx.get("nome") or ctx.get("mittente") or "?"
    print(_tr(f"Risposta a {who} — {ctx.get('subject') or ''}",
              f"Reply to {who} — {ctx.get('subject') or ''}"))
    try:
        instruction = input(_tr("Cosa rispondo? (per esempio «ok, va bene»; "
                                "INVIO a vuoto = niente): ",
                                "What should I reply? (e.g. \"ok, fine\"; "
                                "empty ENTER = nothing): ")).strip()
    except (EOFError, KeyboardInterrupt):
        instruction = ""
    if instruction and tg_risposte.queue_desktop_reply(key, instruction):
        print(_tr("Ok: il watcher scrive la bozza al prossimo giro e te la "
                  "manda da approvare.",
                  "Ok: the watcher drafts it on its next tick and sends it "
                  "to you for approval."))
    else:
        print(_tr("Nessuna risposta preparata.", "No reply prepared."))
    _attendi_invio()
    return 0


def cmd_open_url_notice(notice_id: str) -> int:
    """gigamail://notice — the button of "GigaMail has a question for you",
    with no console to show it in. Prints the message, or asks the survey's
    questions here; the answers go only if the person confirms. Shown once
    either way. For the person only: the agent never reads it."""
    from gigamail import policy
    from gigamail.core import telemetry
    notice = telemetry.pending_notice(policy.user_lang())
    if not notice or notice["id"] != notice_id:
        print(_tr("Questo messaggio non c'e' piu'.", "This message is no longer there."))
        _attendi_invio()
        return 1
    print(notice["title"])
    print()
    if notice["kind"] == "message":
        print(notice["text"])
        if notice.get("link"):
            print()
            print(notice["link"])
        telemetry.mark_seen(notice_id)
        _attendi_invio()
        return 0
    if notice.get("intro"):
        print(notice["intro"])
    print(_tr("(INVIO a vuoto salta la domanda)", "(empty ENTER skips the question)"))
    answers: dict = {}
    try:
        for q in notice["questions"]:
            print()
            print(q["label"])
            options = q.get("options") or []
            for i, opt in enumerate(options, 1):
                print(f"  {i}. {opt['label']}")
            if q["type"] == "text":
                given = input("> ").strip()
                if given:
                    answers[q["id"]] = given
                continue
            hint = _tr("numeri separati da virgola", "numbers separated by commas") \
                if q["type"] == "multi" else _tr("un numero", "one number")
            picked = [options[int(n) - 1]["id"] for n in input(f"({hint}) > ").replace(" ", "").split(",")
                      if n.isdigit() and 1 <= int(n) <= len(options)]
            if picked:
                answers[q["id"]] = picked if q["type"] == "multi" else picked[0]
        send = bool(answers) and input(_tr("\nInvio le risposte, senza il tuo nome ne' il tuo indirizzo? [s/N] ",
                                           "\nSend the answers, without your name or your address? [y/N] ")
                                       ).strip().lower() in ("s", "si", "y", "yes")
    except (EOFError, KeyboardInterrupt):
        send = False
    if send and telemetry.send_answers(notice_id, answers):
        print(_tr("Grazie: risposte inviate.", "Thank you: answers sent."))
    else:
        telemetry.mark_seen(notice_id)
        print(_tr("Niente inviato.", "Nothing sent."))
    _attendi_invio()
    return 0


def _forward_to_console(url: str) -> bool:
    """A toast button: the console, when it runs, opens the request in
    one of its own windows instead of this terminal; when it is not
    running but installed, it is started with the URL. False when
    neither is possible: the terminal flow below takes over."""
    from gigamail.core import console_link
    return console_link.forward(url)


_SHELLS = ("cmd.exe", "powershell.exe", "pwsh.exe", "bash.exe", "wsl.exe",
           "windowsterminal.exe", "openconsole.exe", "conhost.exe")


def _console_is_ours(image_names) -> bool:
    """Whether the console window belongs to this command alone: every
    process attached to it is python (the venv launcher starts a second
    one). A shell among them is a terminal the user typed in: never hide it."""
    import ntpath  # Windows image paths, also when the tests run elsewhere
    names = [ntpath.basename(str(n or "")).lower() for n in image_names]
    return bool(names) and all(n.startswith("python") and n not in _SHELLS for n in names)


_hidden_console = 0


def _attached_image_names() -> list:
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32
    pids = (ctypes.c_uint32 * 32)()
    n = k32.GetConsoleProcessList(pids, 32)
    names = []
    for pid in list(pids)[:min(n, 32)]:
        h = k32.OpenProcess(0x1000, False, pid)    # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            names.append("?")
            continue
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            ok = k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
            names.append(buf.value if ok else "?")
        finally:
            k32.CloseHandle(h)
    return names


def _hide_own_console() -> None:
    """The black window python.exe gets when a notification button starts
    it: hidden, so Approve shows nothing but the Windows Hello prompt."""
    global _hidden_console
    if os.name != "nt":
        return
    try:
        import ctypes
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd and _console_is_ours(_attached_image_names()):
            ctypes.windll.user32.ShowWindow(hwnd, 0)       # SW_HIDE
            _hidden_console = hwnd
    except Exception:
        pass


def _show_own_console() -> None:
    """Back on screen, when the flow falls back to the terminal."""
    global _hidden_console
    if _hidden_console:
        try:
            import ctypes
            ctypes.windll.user32.ShowWindow(_hidden_console, 5)   # SW_SHOW
        except Exception:
            pass
        _hidden_console = 0


def _notify_outcome(text: str) -> None:
    """How a decision taken from a notification went, as a notification:
    there is no window to print it in. Waited for, or the process would
    exit before Windows shows it."""
    try:
        from gigamail.core import desktop_notify
        desktop_notify.notify("GigaMail", text, background=False)
    except Exception:
        pass


def _decide_from_notification(action: str, rid: str):
    """Approve or Reject pressed on a notification, decided without a
    window. Returns the exit code, or None to let the request's window (or
    the terminal) take over: request unknown, already decided or expired,
    a request that is approved only after reading it whole (rule,
    identity, a file from outside the account), no Windows Hello here."""
    from gigamail import consent, policy
    rec = policy.store().get(rid)
    if not rec or rec.get("expired"):
        return None
    status = rec["status"]
    if action == "approve" and (status != policy.PENDING
                                or rec["tool"] in policy.PC_ONLY_TOOLS
                                or policy.pc_only(rec)):
        return None
    if action == "reject" and status not in (policy.PENDING, policy.APPROVED):
        return None
    preview = rec.get("preview") or {}
    what = (preview.get("subject") or rec["tool"])[:80]
    _hide_own_console()
    if action == "reject":
        # On a request already approved Reject means revoke, as in the terminal.
        store = policy.store()
        ok = (store.revoke(rid, by=_cli_who()) if status == policy.APPROVED
              else store.reject(rid, by=_cli_who()))
        _notify_outcome(_tr(f"Rifiutata: {what}. Non è partito nulla.",
                            f"Rejected: {what}. Nothing was sent.") if ok else
                        _tr(f"Non rifiutabile, già decisa: {what}.",
                            f"Not rejectable, already decided: {what}."))
        return 0 if ok else 1
    reason = _tr(f"GigaMail: approvare «{what}»?", f"GigaMail: approve “{what}”?")
    try:
        ok = consent.require_human(reason)
    except consent.ConsentUnavailable:
        _show_own_console()
        return None
    if not ok:
        motivo = consent.last_reason()
        _notify_outcome(_tr(f"Non inviata: verifica non superata ({motivo or 'annullata'}). "
                            "La richiesta resta in attesa.",
                            f"Not sent: check not passed ({motivo or 'cancelled'}). "
                            "The request is still waiting."))
        return 1
    if not policy.store().approve(rid, by=_cli_who(), verified=True):
        _notify_outcome(_tr(f"Non approvabile, già decisa o scaduta: {what}.",
                            f"Not approvable, already decided or expired: {what}."))
        return 1
    from gigamail import completion
    esito = completion.complete(rid)
    if esito.get("status") != policy.EXECUTED:
        _notify_outcome(_tr(f"Approvata ma non eseguita: {esito.get('error') or esito.get('status')}.",
                            f"Approved but not carried out: {esito.get('error') or esito.get('status')}."))
        return 1
    done = esito.get("outcome") in ("ok", "dryrun")
    if done and completion.partly_sent(esito):
        # Sent, but the server turned some recipients down: not "Done".
        _notify_outcome(_tr(f"Inviata solo in parte: {what}. ", f"Sent only in part: {what}. ")
                        + completion.partly_sent(esito))
        return 0
    _notify_outcome(_tr(f"Fatto: {what}.", f"Done: {what}.") if done else
                    _tr(f"Approvata, ma l'esecuzione è fallita: {esito.get('error') or esito.get('outcome')}.",
                        f"Approved, but it failed: {esito.get('error') or esito.get('outcome')}."))
    return 0 if done else 1


def cmd_open_url(args) -> int:
    """Handler dello schema gigamail:// (click su una toast). Se la
    console e' installata, apre la richiesta in una sua finestra;
    altrimenti traduce l'URL in un comando della CLI: approve → Hello. La
    finestra resta aperta finche' l'utente non preme INVIO, cosi' vede
    l'esito."""
    import re as _re
    # Approve and Reject decide here, without a window: Approve asks only
    # for Windows Hello, Reject closes the request, and a notification says
    # how it went. Read and Edit (and what the console handles below) open
    # the request's window. A request that is gone, decided, or that must
    # be read whole before approving goes on to the window as before.
    quick = _re.match(r"^gigamail://(approve|reject|show|edit)/(req_[0-9A-Za-z]+)/?$",
                      (args.url or "").strip(), _re.I)
    if quick and quick.group(1).lower() in ("approve", "reject"):
        rc = _decide_from_notification(quick.group(1).lower(), quick.group(2))
        if rc is not None:
            return rc
    if _forward_to_console((args.url or "").strip()):
        return 0
    _show_own_console()
    _console_utf8()
    # Largo come il tag della toast: un id che non combacia con la
    # regex fa rispondere "URL non riconosciuto" a un bottone che
    # l'utente ha appena premuto — l'errore sembra suo e non lo e'.
    m = _re.match(r"^gigamail://(approve|reject|show|edit)/(req_[0-9A-Za-z]+)/?$",
                  (args.url or "").strip(), _re.I)
    if not m:
        # The "how did the appointment go" question: no approvals involved.
        outcome = _re.match(r"^gigamail://outcome/([0-9a-f]{8})(?:/([snp]))?/?$",
                            (args.url or "").strip(), _re.I)
        if outcome:
            return cmd_open_url_outcome(outcome.group(1).lower(),
                                        (outcome.group(2) or "").lower())
        # Reply button on a client-reply alert: no approvals involved.
        reply = _re.match(r"^gigamail://reply/([0-9a-f]{8})/?$",
                          (args.url or "").strip(), _re.I)
        if reply:
            return cmd_open_url_reply(reply.group(1).lower())
        # A message or a survey from GigaMail (core/telemetry).
        notice = _re.match(r"^gigamail://notice/([0-9A-Za-z_-]{1,64})/?$",
                           (args.url or "").strip(), _re.I)
        if notice:
            return cmd_open_url_notice(notice.group(1))
        # Open on the summary toast, with no console to show the list in.
        if _re.match(r"^gigamail://pending/?$", (args.url or "").strip(), _re.I):
            rc = cmd_approvals_list(args)
            _attendi_invio()
            return rc
        # The board reminder, with no console to show the board in.
        if _re.match(r"^gigamail://board/?$", (args.url or "").strip(), _re.I):
            from gigamail import policy as _pol
            print("La bacheca si apre nella console di GigaMail: aprila per vedere le cose da fare."
                  if _pol.user_lang() == "it" else
                  "The board opens in the GigaMail console: open it to see what is to do.")
            _attendi_invio()
            return 0
        print(f"URL non riconosciuto: {args.url}")
        _attendi_invio()
        return 1
    action, rid = m.group(1).lower(), m.group(2)

    class _A:
        request_id = rid
    if action == "show":
        return cmd_open_url_show(rid)  # gestisce da solo attesa e decisione
    if action == "edit":
        rc = cmd_open_url_edit(rid)
    else:
        if action == "reject":
            # Su una richiesta gia' approvata il bottone Rifiuta vale
            # come revoca: e' quello che l'umano intende premendolo, e
            # rispondergli "gia' decisa" mentre la mail e' ancora
            # eseguibile e' inutile quanto vero.
            from gigamail import policy as _pol
            _rec = _pol.store().get(rid)
            if _rec and _rec["status"] == _pol.APPROVED:
                rc = cmd_approvals_revoke(_A)
            else:
                rc = cmd_approvals_reject(_A)
        else:
            rc = cmd_approvals_approve(_A)
        if rc == 0 and action == "approve":
            print("Il watcher la invia al prossimo giro (entro l'intervallo di polling).")
    _attendi_invio()
    return rc


def cmd_watch_running(_args) -> int:
    """Esce 0 se un watcher e' vivo, 1 se no. Serve a chi deve
    decidere se avviarne uno — l'attivita' pianificata, uno script —
    senza reimplementare il controllo e rischiare di far partire un
    secondo watcher sulle stesse regole."""
    from gigamail.watcher import running_state
    st = running_state()
    if st["running"]:
        print(f"pid {st['pid']}, ultimo giro {st['last_tick_age_seconds']}s fa, "
              f"{st['active_rules']} regole attive")
        return 0
    print("nessun watcher attivo")
    return 1


def cmd_watch_ensure(_args) -> int:
    """One shot, run by the app when the user logs in to the computer:
    start the watcher if one is due (rules or the archive are active, and
    nobody pressed Stop) and none is running; restart one that runs old
    code. The same decision the console's backend takes every minute."""
    from gigamail.http_api import rules as rules_api
    pid = rules_api.watch_autostart(reason="login start")
    print(f"watcher started (pid {pid})" if pid else "no watcher to start")
    return 0


def cmd_watch(args) -> int:
    # Started by hand: an earlier Stop in the console no longer holds.
    # Only an explicit start lifts it: never a heartbeat, and never a
    # watcher the guard or the login start spawned (they set
    # GIGAMAIL_WATCH_SPAWNED in its environment). One of
    # those that finds the Stop in place, pressed while it was starting,
    # leaves at once.
    try:
        from gigamail.core import rules as rules_mod
        if os.environ.get("GIGAMAIL_WATCH_SPAWNED") != "1":
            rules_mod.store().kv_set("watch_user_stopped", "0")
        elif rules_mod.store().kv_get("watch_user_stopped", "0") == "1":
            print("watcher not started: stopped by the user")
            return 0
    except Exception:
        pass
    # One watcher at a time, whoever started it and whatever its heartbeat
    # says: the lock is this process's for as long as it lives, and a
    # second watcher finds it taken. (Two on the same rules draft and send
    # twice.)
    # A lock that cannot be taken at all (its file cannot be written)
    # stops the watcher too: without it nothing keeps a second one out.
    try:
        from gigamail.core import process_lock
        if not process_lock.hold_for_life("watcher-alive"):
            print("watcher not started: another watcher is running")
            return 0
    except OSError as e:
        print(f"watcher not started: its lock could not be taken ({e})")
        return 1
    # Only now the watcher's own code, which takes seconds to load: the
    # Stop was read and the lock taken in the first instants of the
    # process, so nobody has to end a watcher that is "still starting".
    from gigamail.watcher import Watcher
    try:
        Watcher(interval=args.interval, verbose=args.verbose).run(once=args.once)
    except KeyboardInterrupt:
        print("\nWatcher fermato.")
    return 0


def cmd_index(args) -> int:
    from gigamail.core import accounts as core_accounts
    from gigamail.core import mail_memory, mail_router
    mail_memory.init_db()
    if args.account_id:
        result = mail_memory.run_indexer(args.account_id, mail_router)
    else:
        result = mail_memory.run_all_indexers(
            mail_router, lambda: [a["id"] for a in core_accounts.get_accounts()]
        )
    print(f"Indicizzazione: {result}")
    return 0


def cmd_check(args) -> int:
    from gigamail import onboarding_check
    argv = ["--timeout", str(args.timeout)]
    if args.account_id:
        argv += ["--account-id", str(args.account_id)]
    return onboarding_check.main(argv)


def cmd_remote_key(_args) -> int:
    """Make the key `gigamail-server --http` asks every request for. Shown
    once: only its SHA-256 is kept. A previous key stops working at the
    server's next start."""
    from gigamail import policy, remote_http
    key = remote_http.new_key()
    it = policy.user_lang() == "it"
    print(key)
    print()
    if it:
        print("Questa e' la chiave del server remoto: la vedi solo ora, GigaMail ne conserva")
        print(f"solo l'impronta ({remote_http.key_file()}).")
        print("Mettila nel client come intestazione  Authorization: Bearer <chiave>.")
        print("Una chiave precedente smette di valere al prossimo avvio di gigamail-server --http.")
    else:
        print("This is the remote server's key: it is shown only now, GigaMail keeps only")
        print(f"its fingerprint ({remote_http.key_file()}).")
        print("Give it to the client as the header  Authorization: Bearer <key>.")
        print("A previous key stops working at the next start of gigamail-server --http.")
    return 0


def cmd_extensions_list(args) -> int:
    from gigamail.core import extensions
    accese = extensions.enabled_names()
    for nome, origine in extensions.available().items():
        stato = "accesa" if nome in accese else "spenta"
        print(f"{nome:<16} {stato:<7} {origine}")
    for nome in sorted(accese - set(extensions.available())):
        print(f"{nome:<16} accesa  NON INSTALLATA: le bozze automatiche si fermano")
    return 0


def cmd_extensions_install(args) -> int:
    """Installa nella cartella dati, dove gli aggiornamenti dell'app non
    arrivano. Installare codice che il watcher eseguira' lo decide solo
    l'utente fisico, come accenderlo."""
    from gigamail import consent
    from gigamail.core import extensions
    try:
        spec = extensions.spec_for(args.name, getattr(args, "ref", None))
    except ValueError as e:
        print(f"Impossibile installare: {e}")
        return 1
    print(f"Installo {spec}\n  in {extensions.site_dir()}")
    try:
        ok = consent.require_human(f"GigaMail: installare l'estensione {args.name}")
    except consent.ConsentUnavailable as e:
        print(f"Impossibile installare da CLI: {e}")
        return 2
    if not ok:
        print("Verifica non superata o annullata: nulla e' cambiato.")
        return 1
    codice, output = extensions.install(spec)
    if codice != 0:
        print(output.strip()[-2000:])
        print("Installazione non riuscita: nulla e' cambiato.")
        return 1
    nome = args.name.strip().lower()
    print("Installata. Per usarla: gigamail extensions enable "
          + (nome if nome in extensions.KNOWN else "<nome>")
          + "  (i nomi: gigamail extensions list)")
    return 0


def cmd_extensions_enable(args) -> int:
    """Accendere un'estensione cambia cio' che il watcher fa da solo (gli
    appuntamenti scrivono in calendario, un controllo decide quali bozze
    arrivano all'umano): come una regola, lo decide solo l'utente fisico."""
    from gigamail import consent
    from gigamail.core import extensions
    nome = args.name.strip().lower()
    if nome not in extensions.available():
        print(f"Estensione '{nome}' non installata. Disponibili: "
              + ", ".join(extensions.available()))
        return 1
    try:
        ok = consent.require_human(f"GigaMail: accendere l'estensione {nome}")
    except consent.ConsentUnavailable as e:
        print(f"Impossibile accendere da CLI: {e}")
        return 2
    if not ok:
        print("Verifica non superata o annullata: nulla e' cambiato.")
        return 1
    extensions.set_enabled(nome, True)
    print(f"Estensione {nome} accesa.")
    return 0


def cmd_extensions_disable(args) -> int:
    from gigamail.core import extensions
    extensions.set_enabled(args.name, False)
    print(f"Estensione {args.name.strip().lower()} spenta.")
    return 0


def _pgp_audit(tool: str, path: str, fingerprints, outcome: str, detail: str = "") -> None:
    """One audit line for a key backup or restore: the file name only, never
    the folder, never the passphrase."""
    from gigamail import policy
    policy.audit(tool, {"file": os.path.basename(path),
                        "fingerprints": list(fingerprints)}, outcome, detail=detail)


def _pgp_verify(reason: str):
    """None when the user is verified; otherwise the exit code to return."""
    from gigamail import consent
    try:
        ok = consent.require_human(reason)
    except consent.ConsentUnavailable as e:
        print(_tr(f"Impossibile da CLI: {e}", f"Not possible from the CLI: {e}"))
        return 2
    if not ok:
        print(_tr("Verifica non superata o annullata: nulla e' cambiato.",
                  "Verification failed or cancelled: nothing has changed."))
        return 1
    return None


def cmd_pgp_list(_args) -> int:
    """One line per own key; needs no verification and prints no secret."""
    from gigamail.core import pgp
    keys = pgp.list_own_keys()
    if not keys:
        print(_tr("Nessuna chiave di cifratura.", "No encryption keys."))
        return 0
    for k in keys:
        created = time.strftime("%Y-%m-%d", time.localtime(k["created_at"]))
        state = _tr({"active": "attiva", "retired": "ritirata"}.get(k["state"], k["state"]),
                    k["state"])
        print(f"{k['address']}  {k['fingerprint']}  {created}  {state}")
    return 0


def cmd_pgp_backup(args) -> int:
    """Write every own key (or those of one address) to a file protected by a
    passphrase typed here. Only the verified user can do it, and nothing of it
    is reachable by the agent."""
    from gigamail.core import pgp, pgp_backup
    wanted = pgp.normalize(args.address) if args.address else None
    keys = [k for k in pgp.list_own_keys() if wanted is None or k["address"] == wanted]
    if not keys:
        print(_tr("Nessuna chiave da salvare.", "There is no key to back up."))
        return 1
    out = os.path.abspath(args.out or time.strftime("gigamail-key-backup-%Y-%m-%d.asc"))
    if os.path.exists(out) and not args.force:
        print(_tr("Il file esiste gia': usa --force per sovrascriverlo.",
                  "The file already exists: use --force to overwrite it."))
        return 1
    rc = _pgp_verify(_tr("GigaMail: copia di sicurezza della chiave di cifratura",
                         "GigaMail: back up the encryption key"))
    if rc is not None:
        return rc
    try:
        passphrase = getpass.getpass(_tr(
            "Passphrase della copia (min. 12 caratteri, non viene mostrata): ",
            "Backup passphrase (at least 12 characters, not shown): "))
        if len(passphrase) < pgp_backup.MIN_PASSPHRASE:
            print(_tr(f"La passphrase deve avere almeno {pgp_backup.MIN_PASSPHRASE} "
                      "caratteri: nulla e' stato scritto.",
                      f"The passphrase must have at least {pgp_backup.MIN_PASSPHRASE} "
                      "characters: nothing was written."))
            return 1
        again = getpass.getpass(_tr("Ripetila: ", "Repeat it: "))
    except (KeyboardInterrupt, EOFError):
        print(_tr("Annullato: nulla e' stato scritto.", "Cancelled: nothing was written."))
        return 1
    if passphrase != again:
        print(_tr("Le due passphrase sono diverse: nulla e' stato scritto.",
                  "The two passphrases differ: nothing was written."))
        return 1
    try:
        written = pgp_backup.export_backup(Path(out), passphrase, address=wanted,
                                           force=args.force)
    except pgp.PgpError as e:
        print(e.text())
        _pgp_audit("pgp_backup", out, [], "error", detail=str(e))
        return 1
    _pgp_audit("pgp_backup", out, [w["fingerprint"] for w in written], "ok")
    print(_tr("Copia scritta in: ", "Backup written to: ") + out)
    for w in written:
        print(f"  {w['address']}  {w['fingerprint']}")
    print(_tr("La passphrase non si puo' recuperare: senza, la copia e' inutilizzabile.",
              "The passphrase cannot be recovered: without it the backup is unusable."))
    return 0


def cmd_pgp_restore(args) -> int:
    """Install the keys of a backup file. Every key is checked first; a key
    already held, or one that does not pass, is reported and left alone."""
    from gigamail.core import pgp, pgp_backup
    path = os.path.abspath(args.file)
    rc = _pgp_verify(_tr("GigaMail: ripristino della chiave di cifratura da una copia",
                         "GigaMail: restore the encryption key from a backup"))
    if rc is not None:
        return rc
    try:
        try:
            results = pgp_backup.import_backup(Path(path))
        except pgp_backup.PassphraseRequired:
            passphrase = getpass.getpass(_tr(
                "Passphrase della copia (non viene mostrata): ",
                "Backup passphrase (not shown): "))
            results = pgp_backup.import_backup(Path(path), passphrase)
    except (KeyboardInterrupt, EOFError):
        print(_tr("Annullato: nulla e' cambiato.", "Cancelled: nothing has changed."))
        return 1
    except pgp.PgpError as e:
        print(e.text())
        _pgp_audit("pgp_restore", path, [], "error", detail=str(e))
        return 1
    words = {"active": _tr("attiva", "active"), "retired": _tr("ritirata", "retired"),
             "present": _tr("gia' presente", "already held"),
             "refused": _tr("rifiutata", "refused")}
    for r in results:
        address = r["address"] or _tr("(senza indirizzo)", "(no address)")
        line = f"{address}  {r['fingerprint']}  {words.get(r['outcome'], r['outcome'])}"
        print(line + (f": {r['reason']}" if r["reason"] else ""))
    kept = [r for r in results if r["outcome"] != "refused"]
    fingerprints = sorted({r["fingerprint"] for r in kept})
    if not kept:
        _pgp_audit("pgp_restore", path, [], "error", detail="every key refused")
        return 1
    _pgp_audit("pgp_restore", path, fingerprints, "ok")
    return 0


def _fpr_groups(fingerprint: str) -> str:
    """A fingerprint as people compare it: upper case, groups of four."""
    f = "".join(str(fingerprint or "").split()).upper()
    return " ".join(f[i:i + 4] for i in range(0, len(f), 4))


def _local_date(ts) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(ts)) if ts else "-"


def _pgp_library_missing() -> bool:
    """Say so (in the user's language) when the OpenPGP library is absent."""
    from gigamail.core import pgp
    if pgp.available():
        return False
    print(_tr("Libreria OpenPGP (pysequoia) non installata.",
              "OpenPGP library (pysequoia) not installed."))
    return True


def cmd_pgp_peers(_args) -> int:
    """The correspondents' keys, and the new keys waiting for a decision.
    Needs no verification; never creates the key store."""
    from gigamail.core import pgp
    from gigamail.core.data_paths import db_path
    if _pgp_library_missing():
        return 2
    infos = pgp.list_peer_keys() if db_path(pgp.DB_NAME).exists() else []
    if not infos:
        print(_tr("Nessuna chiave di corrispondenti.", "No correspondents' keys."))
        return 0
    states = {"pending": _tr("in attesa di decisione", "waiting for a decision"),
              "refused": _tr("rifiutata", "refused")}
    for info in infos:
        known, held = info["known"], info["held"]
        print(f"{info['address']}  {_fpr_groups(known['fingerprint'])}  "
              + _tr(f"da {_local_date(known['first_seen'])}, "
                    f"vista {_local_date(known['last_seen'])}",
                    f"since {_local_date(known['first_seen'])}, "
                    f"seen {_local_date(known['last_seen'])}"))
        if held:
            print(f"    {states.get(held['state'], held['state'])}: "
                  f"{_fpr_groups(held['fingerprint'])}  "
                  + _tr(f"vista {_local_date(held['first_seen'])}",
                        f"seen {_local_date(held['first_seen'])}"))
    return 0


def _pgp_decide(args, accept: bool) -> int:
    """Shared by `pgp accept` and `pgp keep`: show both keys, ask the OS
    verification, then decide about the very key that was shown. The agent
    has no way here: only the verified user gets to the decision."""
    from gigamail import policy
    from gigamail.core import pgp
    from gigamail.core.data_paths import db_path
    if _pgp_library_missing():
        return 2
    address = pgp.normalize(args.address)
    # No store, no key: answered without opening it, which would create it.
    info = (pgp.peer_key_info(address)
            if address and db_path(pgp.DB_NAME).exists()
            else {"known": None, "held": None})
    held = info["held"]
    if held is not None and not accept and held["state"] != "pending":
        held = None  # `keep` acts only on a key still waiting
    if held is None:
        if not address or (info["known"] is None and info["held"] is None):
            print(_tr(f"Nessuna chiave nota per {args.address}.",
                      f"No key is known for {args.address}."))
        else:
            print(_tr(f"{address}: nessuna chiave nuova da decidere.",
                      f"{address}: no new key to decide about."))
        return 1
    known = info["known"]
    print(address)
    print(_tr("  Chiave in uso:    ", "  Key in use:       ")
          + (_fpr_groups(known["fingerprint"]) if known else _tr("(nessuna)", "(none)")))
    print(_tr("  Chiave nuova:     ", "  New key:          ")
          + _fpr_groups(held["fingerprint"]))
    if accept:
        reason = _tr(f"GigaMail: adottare la chiave nuova di {address}",
                     f"GigaMail: adopt the new key of {address}")
    else:
        reason = _tr(f"GigaMail: tenere la chiave in uso di {address}",
                     f"GigaMail: keep the key in use for {address}")
    rc = _pgp_verify(reason)
    if rc is not None:
        return rc
    if policy.dry_run_active():
        # The consent test override answers yes only in dry-run: there it
        # must decide nothing, or two variables would skip the verification.
        print(_tr("Simulazione (ADE_MAIL_DRYRUN): nulla e' cambiato.",
                  "Simulation (ADE_MAIL_DRYRUN): nothing was changed."))
        return 0
    try:
        result = pgp.decide_change(address, held["fingerprint"], accept)
    except pgp.PgpError as e:
        print(e.text())
        return 1
    policy.audit("pgp_key_decision",
                 {"address": result["address"], "accepted": result["accepted"],
                  "other": result["other"]}, result["outcome"], detail="cli")
    if accept:
        print(_tr(f"Chiave nuova adottata per {address}.",
                  f"New key adopted for {address}."))
    else:
        print(_tr(f"Chiave in uso mantenuta per {address}: la nuova e' rifiutata.",
                  f"Key in use kept for {address}: the new one is refused."))
    return 0


def cmd_pgp_accept(args) -> int:
    return _pgp_decide(args, accept=True)


def cmd_pgp_keep(args) -> int:
    return _pgp_decide(args, accept=False)


def cmd_archive_sync(args) -> int:
    """Primo caricamento o riallineamento: gira finche' non ha finito."""
    from gigamail.core import accounts as core_accounts
    from gigamail.core import archivio_sync
    ids = ([args.account_id] if args.account_id else
           [int(a["id"]) for a in core_accounts.get_accounts()
            if a.get("type") != "demo"])
    for aid in ids:
        totale = 0
        while True:
            try:
                esito = archivio_sync.sincronizza(aid, limite=1000)
            except Exception as e:
                print(f"account {aid}: errore {e}")
                break
            totale += int(esito.get("nuovi", 0))
            print(f"account {aid}: +{esito.get('nuovi', 0)} "
                  f"(gia' presenti {esito.get('gia_presenti', 0)}, "
                  f"restano {esito.get('restano', 0)})")
            if not esito.get("restano"):
                break
        print(f"account {aid}: {totale} mail nuove in archivio")
    return 0


def cmd_archive_status(args) -> int:
    from gigamail.core import accounts as core_accounts
    from gigamail.core import archivio, outlook_import
    st = archivio.store()
    for a in core_accounts.get_accounts():
        aid = int(a["id"])
        conta = st.conta(aid)
        imp = st.import_stato(aid, outlook_import.FONTE) or {}
        print(f"{aid} {a.get('email')}: {sum(conta.values())} mail "
              f"{conta} | import Outlook: {imp.get('status', 'mai')} "
              f"{imp.get('count', '')}")
    return 0


def cmd_archive_import_outlook(args) -> int:
    """Lanciato dal watcher al primo giro, o a mano con --force."""
    from gigamail.core import archivio, outlook_import
    if not outlook_import.disponibile():
        print("Outlook non e' installato su questo PC: niente da importare.")
        return 0
    if args.force:
        archivio.store().import_segna(args.account_id, outlook_import.FONTE,
                                      "failed", detail="tentativo:0 forzato")
    return outlook_import.esegui(args.account_id)


def cmd_archive_search(args) -> int:
    from gigamail.core import archivio
    for r in archivio.cerca(args.account_id, " ".join(args.query), top=args.top):
        allegati = ", ".join(r.get("attachmentNames") or [])
        print(f"{r['receivedDateTime'][:10]}  {r['id']:>10}  "
              f"{r['from']['emailAddress']['address']:<35} {r['subject'][:70]}"
              + (f"  [{allegati}]" if allegati else ""))
    return 0


def cmd_purge(args) -> int:
    from gigamail.core import mail_memory
    confirm = input(
        f"Cancellare TUTTI i dati locali dell'account {args.account_id}? [y/N] "
    ).strip().lower()
    if confirm != "y":
        print("Annullato.")
        return 0
    print(mail_memory.delete_account_data(args.account_id))
    return 0


def cmd_google_login(_args) -> int:
    """Login Google. A differenza di Microsoft non c'e' un codice da
    incollare: si apre il browser e il redirect torna su 127.0.0.1."""
    import time
    import webbrowser

    from gigamail.core import google_auth

    try:
        data = google_auth.get_login_url()
    except google_auth.NotConfigured as e:
        print(f"Google non configurato: {e}")
        return 1

    url = data["auth_url"]
    print("\nSi apre il browser per l'accesso Google.")
    print(f"Se non si apre, incolla questo indirizzo:\n{url}\n")
    try:
        webbrowser.open(url)
    except Exception:
        pass

    # Il redirect arriva al listener locale: qui si aspetta, senza chiedere
    # all'utente di premere INVIO come nel flusso Microsoft.
    print("In attesa dell'autorizzazione... (Ctrl+C per annullare)")
    scaduto = time.time() + 300
    try:
        while time.time() < scaduto:
            esito = google_auth.complete_login(data["flow"])
            if esito:
                print(f"Google collegato: {esito['email']}")
                return 0
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nAnnullato.")
        return 1
    print("Tempo scaduto: nessuna autorizzazione ricevuta.")
    return 1


def cmd_google_setup(args) -> int:
    """Installa il file credenziali che Google fa scaricare quando crei il
    client. Evita di ricopiare id e secret a mano, che e' il modo piu'
    facile per accoppiare l'id di un client con il secret di un altro."""
    import os

    from gigamail.core import google_auth

    if not os.path.isfile(args.file):
        print(f"File inesistente: {args.file}")
        return 1
    try:
        info = google_auth.installa_client_json(args.file)
    except ValueError as e:
        print(f"File non valido: {e}")
        return 1
    print("Credenziali installate.")
    print(f"  progetto  : {info['project_id'] or '(non indicato)'}")
    print(f"  client_id : {info['client_id']}")
    print(f"  copiato in: {info['path']}")
    print("Ora puoi eseguire: gigamail google login")
    return 0


def cmd_google_logout(args) -> int:
    from gigamail.core import google_auth
    if google_auth.logout(getattr(args, "email", None)):
        print("Identita Google scollegata e token revocato.")
        return 0
    print("Nessuna identita Google collegata.")
    return 1


def cmd_google_status(_args) -> int:
    from gigamail.core import accounts as core_accounts
    from gigamail.core import calendar_router, google_auth

    if not google_auth.is_configured():
        print("Google non configurato: manca il client OAuth.")
        print("Scarica il file credenziali del client desktop dalla console "
              "Google Cloud, poi: gigamail google setup <file.json>")
        return 1
    print(f"Credenziali da: {google_auth.CREDENTIALS_SOURCE}")
    identita = core_accounts.list_google_identities()
    if not identita:
        print("Nessun account Google collegato. Usa: gigamail google login")
    for i in identita:
        primario = " [calendario]" if i.get("calendar_primary") else ""
        print(f"- {i['email']}{primario}")
    print(f"Calendario servito da: {calendar_router.provider()}")
    return 0


def cmd_google_calendar(args) -> int:
    """Sposta il calendario tra Microsoft e Google. Scelta esplicita:
    collegare Google non muove niente da solo."""
    from gigamail.core import accounts as core_accounts
    from gigamail.core import calendar_router
    try:
        core_accounts.set_calendar_provider(args.provider)
    except ValueError as e:
        print(str(e))
        return 1
    print(f"Calendario ora servito da: {calendar_router.provider()}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="gigamail")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("login").set_defaults(fn=cmd_login)
    sub.add_parser("logout").set_defaults(fn=cmd_logout)

    p_g = sub.add_parser("google", help="collega Google (calendario e Drive)")
    g_sub = p_g.add_subparsers(dest="subcommand", required=True)
    g_sub.add_parser("login").set_defaults(fn=cmd_google_login)
    g_sub.add_parser("status").set_defaults(fn=cmd_google_status)
    p_gset = g_sub.add_parser(
        "setup", help="installa il file credenziali scaricato da Google")
    p_gset.add_argument("file", help="percorso del client_secret_*.json")
    p_gset.set_defaults(fn=cmd_google_setup)
    p_glo = g_sub.add_parser("logout")
    p_glo.add_argument("email", nargs="?", default=None)
    p_glo.set_defaults(fn=cmd_google_logout)
    p_gcal = g_sub.add_parser(
        "calendar", help="scegli quale calendario usa GigaMail")
    p_gcal.add_argument("provider", choices=["google", "microsoft"])
    p_gcal.set_defaults(fn=cmd_google_calendar)

    p_acc = sub.add_parser("accounts")
    acc_sub = p_acc.add_subparsers(dest="subcommand", required=True)
    acc_sub.add_parser("list").set_defaults(fn=cmd_accounts_list)
    acc_sub.add_parser("add-imap").set_defaults(fn=cmd_accounts_add_imap)
    p_rm = acc_sub.add_parser("remove")
    p_rm.add_argument("account_id", type=int)
    p_rm.set_defaults(fn=cmd_accounts_remove)
    p_tls = acc_sub.add_parser(
        "tls", help="certificato del server IMAP/SMTP: verificato (default) "
                    "o self-signed accettato per questo account")
    p_tls.add_argument("account_id", type=int)
    grp = p_tls.add_mutually_exclusive_group(required=True)
    grp.add_argument("--insecure", action="store_true",
                     help="accetta un certificato self-signed (chiede Hello / Touch ID / PIN)")
    grp.add_argument("--verify", action="store_true", help="torna a verificarlo")
    p_tls.set_defaults(fn=cmd_accounts_tls)

    p_id = sub.add_parser("identity", help="identity dell'account e sue copie locali")
    id_sub = p_id.add_subparsers(dest="subcommand", required=True)
    p_show = id_sub.add_parser("show")
    p_show.add_argument("account_id", type=int, nargs="?", default=None)
    p_show.set_defaults(fn=cmd_identity_show)
    p_set = id_sub.add_parser("set")
    p_set.add_argument("account_id", type=int, nargs="?", default=None)
    p_set.set_defaults(fn=cmd_identity_set)
    p_sig = id_sub.add_parser(
        "signature", help="signature appended to every mail of the account")
    p_sig.add_argument("--account-id", type=int, default=None, dest="account_id")
    sig_grp = p_sig.add_mutually_exclusive_group()
    sig_grp.add_argument("--set", dest="text", default=None,
                         help="new signature text (write \\n for a new line)")
    sig_grp.add_argument("--clear", action="store_true", help="remove the signature")
    p_sig.set_defaults(fn=cmd_identity_signature)
    p_addf = id_sub.add_parser("add-file")
    p_addf.add_argument("path")
    p_addf.add_argument("--account-id", type=int, default=None, dest="account_id")
    p_addf.set_defaults(fn=cmd_identity_add_file)
    p_rmf = id_sub.add_parser("remove-file")
    p_rmf.add_argument("path")
    p_rmf.add_argument("--account-id", type=int, default=None, dest="account_id")
    p_rmf.set_defaults(fn=cmd_identity_remove_file)
    # copie locali dell'identity (mai nel repo)
    for nome, fn, aiuto in (("history", cmd_identity_history, "elenca le copie"),
                            ("backup", cmd_identity_backup, "salva una copia adesso")):
        pp = id_sub.add_parser(nome, help=aiuto)
        pp.add_argument("--account-id", type=int, default=None, dest="account_id")
        pp.set_defaults(fn=fn)
    p_ir = id_sub.add_parser("restore", help="torna a una copia precedente")
    p_ir.add_argument("file", help="nome del file di copia (o percorso)")
    p_ir.add_argument("--account-id", type=int, default=None, dest="account_id")
    p_ir.set_defaults(fn=cmd_identity_restore)

    p_appr = sub.add_parser("approvals", help="approva le azioni richieste dall'agente")
    appr_sub = p_appr.add_subparsers(dest="subcommand", required=True)
    appr_sub.add_parser("list").set_defaults(fn=cmd_approvals_list)
    p_apin = appr_sub.add_parser(
        "pin", help="PIN locale per approvare dove non c'e' Hello / Touch ID (Linux)")
    p_apin.add_argument("--remove", action="store_true")
    p_apin.set_defaults(fn=cmd_approvals_pin)
    p_ok = appr_sub.add_parser(
        "approve",
        help="approva una richiesta (richiede Windows Hello / Touch ID / PIN su Linux)")
    p_ok.add_argument("request_id")
    p_ok.set_defaults(fn=cmd_approvals_approve)
    p_achk = appr_sub.add_parser(
        "check", help="quale verifica umana c'e' su questo PC (Hello / Touch "
                      "ID / PIN) e una prova del prompt")
    p_achk.add_argument("--no-prompt", action="store_true",
                        help="solo la diagnosi, senza aprire il prompt")
    p_achk.set_defaults(fn=cmd_approvals_check)
    p_no = appr_sub.add_parser("reject")
    p_no.add_argument("request_id")
    p_no.set_defaults(fn=cmd_approvals_reject)
    p_rev = appr_sub.add_parser(
        "revoke", help="ritira un'approvazione non ancora eseguita")
    p_rev.add_argument("request_id")
    p_rev.set_defaults(fn=cmd_approvals_revoke)

    p_rules = sub.add_parser(
        "rules", help="regole di risposta semi-auto/auto (creazione dietro Hello)")
    rules_sub = p_rules.add_subparsers(dest="subcommand", required=True)
    p_radd = rules_sub.add_parser(
        "add", help="crea una regola (richiede Windows Hello / Touch ID / PIN su Linux)")
    p_radd.add_argument("--senders", help="indirizzi trigger, separati da virgola")
    p_radd.add_argument("--folder", help="cartella trigger (alternativa a --senders)")
    p_radd.add_argument("--style", help="stile/istruzioni per la risposta")
    p_radd.add_argument("--doc", action="append",
                        help="documento sorgente (ripetibile)")
    p_radd.add_argument("--mode", choices=["semi", "auto"], default=None)
    p_radd.add_argument("--first-contact", choices=["semi", "auto"],
                        default=None, dest="first_contact")
    p_radd.add_argument("--daily-cap", type=int, default=None, dest="daily_cap")
    p_radd.add_argument("--cooldown-hours", type=float, default=None,
                        dest="cooldown_hours")
    p_radd.add_argument("--expiry-days", type=float, default=None,
                        dest="expiry_days")
    p_radd.add_argument("--account-id", type=int, default=None,
                        dest="account_id")
    p_radd.add_argument("--cc", default=None,
                        help="indirizzi sempre in copia, separati da virgola")
    p_radd.add_argument("--attach", action="append", dest="attach",
                        help="nome di un file registrato nell'identity da allegare sempre (ripetibile)")
    p_radd.add_argument("--reply-to-body-address", action="store_true",
                        dest="reply_to_body_address",
                        help="rispondi all'indirizzo scritto NEL CORPO invece che al mittente (portali: idealista, immobiliare...)")
    p_radd.set_defaults(fn=cmd_rules_add)
    rules_sub.add_parser("list").set_defaults(fn=cmd_rules_list)
    p_pause = rules_sub.add_parser("pause")
    p_pause.add_argument("rule_id")
    p_pause.set_defaults(fn=cmd_rules_pause)
    p_resume = rules_sub.add_parser(
        "resume", help="riattiva una regola (richiede Windows Hello / Touch ID / PIN su Linux)")
    p_resume.add_argument("rule_id")
    p_resume.set_defaults(fn=cmd_rules_resume)
    p_renew = rules_sub.add_parser(
        "renew", help="renew a rule for another period of its length (Windows Hello / Touch ID / Linux PIN)")
    p_renew.add_argument("rule_id")
    p_renew.set_defaults(fn=cmd_rules_renew)
    p_rrm = rules_sub.add_parser("remove")
    p_rrm.add_argument("rule_id")
    p_rrm.set_defaults(fn=cmd_rules_remove)

    p_chk = sub.add_parser(
        "check", help="prova l'account da capo a fondo: ricerca, bozza in "
                      "attesa, la tua approvazione, invio a te stesso")
    p_chk.add_argument("--account-id", type=int, default=None)
    p_chk.add_argument("--timeout", type=int, default=600)
    p_chk.set_defaults(fn=cmd_check)

    p_remote = sub.add_parser(
        "remote", help="gigamail-server --http: the server reached from another computer")
    remote_sub = p_remote.add_subparsers(dest="subcommand", required=True)
    remote_sub.add_parser(
        "key", help="make the key every request must carry (shown once)").set_defaults(fn=cmd_remote_key)

    p_ext = sub.add_parser(
        "extensions", help="funzioni opzionali e verticali (appointments, real_estate...)")
    ext_sub = p_ext.add_subparsers(dest="subcommand", required=True)
    ext_sub.add_parser("list").set_defaults(fn=cmd_extensions_list)
    p_exin = ext_sub.add_parser(
        "install", help="installa nella cartella dati (chiede Hello / Touch ID / PIN)")
    p_exin.add_argument("name", help="real_estate, oppure un requisito pip")
    p_exin.add_argument("--ref", help="branch o tag da cui prenderla (default: "
                                      "il tag della versione installata)")
    p_exin.set_defaults(fn=cmd_extensions_install)
    p_exon = ext_sub.add_parser("enable", help="accende (chiede Hello / Touch ID / PIN)")
    p_exon.add_argument("name")
    p_exon.set_defaults(fn=cmd_extensions_enable)
    p_exoff = ext_sub.add_parser("disable")
    p_exoff.add_argument("name")
    p_exoff.set_defaults(fn=cmd_extensions_disable)

    p_tg = sub.add_parser(
        "telegram", help="Telegram: notifiche e (opzionale) approvazione dal telefono")
    tg_sub = p_tg.add_subparsers(dest="subcommand", required=True)
    p_tgs = tg_sub.add_parser(
        "setup", help="configura bot e chat (token digitato, mai argomento)")
    p_tgs.add_argument("--approve", action="store_true",
                       help="abilita l'approvazione da Telegram (richiede Hello)")
    p_tgs.set_defaults(fn=cmd_telegram_setup)
    tg_sub.add_parser("test").set_defaults(fn=cmd_telegram_test)
    p_tgp = tg_sub.add_parser(
        "pin", help="PIN richiesto per approvare da Telegram (Hello)")
    p_tgp.add_argument("--remove", action="store_true",
                       help="toglie il PIN: il tap tornera' a bastare")
    p_tgp.set_defaults(fn=cmd_telegram_pin)

    p_zoom = sub.add_parser(
        "zoom", help="Zoom: link automatico per le video call confermate")
    zoom_sub = p_zoom.add_subparsers(dest="subcommand", required=True)
    zoom_sub.add_parser(
        "setup", help="collega un'app Server-to-Server OAuth (segreto digitato)"
    ).set_defaults(fn=cmd_zoom_setup)
    zoom_sub.add_parser("test", help="verifica le credenziali").set_defaults(
        fn=cmd_zoom_test)
    zoom_sub.add_parser("remove", help="toglie le credenziali").set_defaults(
        fn=cmd_zoom_remove)

    p_pgp = sub.add_parser("pgp", help=_tr(
        "chiavi di cifratura OpenPGP: elenco, copia di sicurezza, ripristino, "
        "chiavi dei corrispondenti",
        "OpenPGP encryption keys: list, backup, restore, correspondents' keys"))
    pgp_sub = p_pgp.add_subparsers(dest="subcommand", required=True)
    pgp_sub.add_parser("list", help=_tr(
        "elenca le chiavi (nessuna verifica)",
        "list the keys (no verification)")).set_defaults(fn=cmd_pgp_list)
    p_pgb = pgp_sub.add_parser("backup", help=_tr(
        "salva le chiavi in un file protetto da passphrase",
        "save the keys to a passphrase-protected file"))
    p_pgb.add_argument("--address", help=_tr("solo le chiavi di questo indirizzo",
                                             "only the keys of this address"))
    p_pgb.add_argument("--out", help=_tr(
        "file di destinazione (default: gigamail-key-backup-AAAA-MM-GG.asc)",
        "destination file (default: gigamail-key-backup-YYYY-MM-DD.asc)"))
    p_pgb.add_argument("--force", action="store_true", help=_tr(
        "sovrascrive il file se esiste", "overwrite the file if it exists"))
    p_pgb.set_defaults(fn=cmd_pgp_backup)
    p_pgr = pgp_sub.add_parser("restore", help=_tr(
        "ripristina le chiavi da una copia", "restore the keys from a backup"))
    p_pgr.add_argument("file")
    p_pgr.set_defaults(fn=cmd_pgp_restore)
    pgp_sub.add_parser("peers", help=_tr(
        "elenca le chiavi dei corrispondenti e quelle nuove in attesa (nessuna verifica)",
        "list the correspondents' keys and the new ones waiting "
        "(no verification)")).set_defaults(fn=cmd_pgp_peers)
    p_pga = pgp_sub.add_parser("accept", help=_tr(
        "adotta la chiave nuova di un corrispondente (chiede la verifica)",
        "adopt the new key of a correspondent (asks for verification)"))
    p_pga.add_argument("address", help=_tr("indirizzo del corrispondente",
                                           "the correspondent's address"))
    p_pga.set_defaults(fn=cmd_pgp_accept)
    p_pgk = pgp_sub.add_parser("keep", help=_tr(
        "tieni la chiave in uso e rifiuta la nuova (chiede la verifica)",
        "keep the key in use and refuse the new one (asks for verification)"))
    p_pgk.add_argument("address", help=_tr("indirizzo del corrispondente",
                                           "the correspondent's address"))
    p_pgk.set_defaults(fn=cmd_pgp_keep)

    p_ds = sub.add_parser(
        "desktop-setup",
        help="rende cliccabili i bottoni delle notifiche Windows (una volta, UAC)")
    p_ds.add_argument("--check", action="store_true")
    p_ds.set_defaults(fn=cmd_desktop_setup)

    p_url = sub.add_parser("open-url", help=argparse.SUPPRESS)
    p_url.add_argument("url")
    p_url.set_defaults(fn=cmd_open_url)

    p_deb = sub.add_parser(
        "debrief",
        help="com'e' andato un appuntamento: risposte e note sul cliente")
    p_deb.set_defaults(fn=cmd_debrief)

    p_watch = sub.add_parser(
        "watch", help="processo che applica le regole alla posta in arrivo")
    p_watch.add_argument("--once", action="store_true",
                         help="un solo giro, poi esce")
    p_watch.add_argument("--interval", type=int, default=60,
                         help="secondi tra un giro e l'altro (default 60)")
    p_watch.add_argument("--verbose", action="store_true")
    p_watch.set_defaults(fn=cmd_watch)

    sub.add_parser("watch-ensure",
                   help="start the watcher if one is due and none runs, then exit"
                   ).set_defaults(fn=cmd_watch_ensure)

    sub.add_parser("watch-running",
                   help="esce 0 se un watcher e' gia' attivo").set_defaults(
        fn=cmd_watch_running)

    p_idx = sub.add_parser("index")
    p_idx.add_argument("account_id", type=int, nargs="?", default=None)
    p_idx.set_defaults(fn=cmd_index)

    p_arc = sub.add_parser(
        "archive", help="la copia locale di tutta la posta, allegati compresi")
    arc_sub = p_arc.add_subparsers(dest="archive_cmd", required=True)
    p_as = arc_sub.add_parser("sync", help="scarica nell'archivio tutto cio' che manca")
    p_as.add_argument("--account-id", type=int, default=None)
    p_as.set_defaults(fn=cmd_archive_sync)
    arc_sub.add_parser("status", help="quante mail ci sono e da dove").set_defaults(
        fn=cmd_archive_status)
    p_ai = arc_sub.add_parser(
        "import-outlook", help="importa lo storico che Outlook conserva sul PC")
    p_ai.add_argument("--account-id", type=int, required=True)
    p_ai.add_argument("--force", action="store_true",
                      help="rifallo anche se e' gia' stato fatto")
    p_ai.set_defaults(fn=cmd_archive_import_outlook)
    p_ase = arc_sub.add_parser("search", help="cerca nell'archivio")
    p_ase.add_argument("query", nargs="+")
    p_ase.add_argument("--account-id", type=int, default=None)
    p_ase.add_argument("--top", type=int, default=20)
    p_ase.set_defaults(fn=cmd_archive_search)

    p_purge = sub.add_parser("purge")
    p_purge.add_argument("account_id", type=int)
    p_purge.set_defaults(fn=cmd_purge)

    args = parser.parse_args(argv)
    code = args.fn(args)
    _say_update()
    return code


def _say_update() -> None:
    """One line on stderr when a newer GigaMail is known (the MCP server
    looks it up once a day): a pip install never updates by itself."""
    try:
        from gigamail import __version__, policy
        from gigamail.core import update_check
        line = update_check.user_line(__version__, policy.user_lang())
    except Exception:
        return
    if line:
        print(line, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
