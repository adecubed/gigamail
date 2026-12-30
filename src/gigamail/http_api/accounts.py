"""Account (lista, attivo, IMAP con verifica), identita' e file di conoscenza, login Microsoft."""
import secrets
import threading
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from gigamail.core import (
    account_groups,
    attachment_mask,
    identity_reader,
    signature,
)
from gigamail.core import accounts as core_accounts
from gigamail.core import auth as core_auth

router = APIRouter()


# ── ACCOUNT ──────────────────────────────────────────────────────────

@router.get("/accounts")
def list_accounts():
    out = []
    for a in core_accounts.get_accounts():
        out.append({k: a.get(k) for k in ("id", "name", "email", "type", "active")})
    return out


@router.get("/accounts/active")
def get_active():
    a = core_accounts.get_active_account()
    if not a:
        return {}
    return {k: a.get(k) for k in ("id", "name", "email", "type", "active")}


@router.post("/accounts/active/{account_id}")
def set_active(account_id: int):
    core_accounts.set_active_account(account_id)
    return {"success": True}


@router.delete("/accounts/{account_id}")
def delete_account(account_id: int):
    core_accounts.delete_account(account_id)
    return {"success": True}


# ── ACCOUNT GROUPS (several accounts shown as one in the console) ────

class MergeRequest(BaseModel):
    source_id: int      # the account dragged
    target_id: int      # the account it was dropped on


@router.get("/accounts/groups")
def list_groups():
    return account_groups.get_groups()


@router.post("/accounts/groups/merge")
def merge_accounts(req: MergeRequest):
    try:
        return account_groups.merge(req.source_id, req.target_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.delete("/accounts/groups/{group_id}")
def split_group(group_id: int):
    if not account_groups.split(group_id):
        raise HTTPException(status_code=404, detail="unknown group")
    return {"success": True}


# Known IMAP providers: the console sends the key, the hosts are resolved
# here. 465 is implicit TLS, any other SMTP port is STARTTLS (send_message).
# Every entry was checked by connecting to its servers (no login). "domains"
# lets the console pick the provider from the address the user types;
# "app_password" marks the ones that refuse the account's normal password,
# "tim_only" the ones that answer mail programs only on some networks: those
# servers are the ones of TIM's own guide.
IMAP_PROVIDERS = {
    "aruba":   {"name": "Aruba", "imap_host": "imaps.aruba.it", "imap_port": 993,
                "smtp_host": "smtps.aruba.it", "smtp_port": 465,
                "domains": ["aruba.it"]},
    "gmail":   {"name": "Gmail", "imap_host": "imap.gmail.com", "imap_port": 993,
                "smtp_host": "smtp.gmail.com", "smtp_port": 465,
                "domains": ["gmail.com", "googlemail.com"], "app_password": True},
    "outlook": {"name": "Outlook / Microsoft 365", "imap_host": "outlook.office365.com",
                "imap_port": 993, "smtp_host": "smtp.office365.com", "smtp_port": 587,
                "domains": []},
    "libero":  {"name": "Libero", "imap_host": "imapmail.libero.it", "imap_port": 993,
                "smtp_host": "smtp.libero.it", "smtp_port": 465,
                "domains": ["libero.it", "inwind.it", "iol.it", "blu.it", "giallo.it"]},
    "virgilio": {"name": "Virgilio", "imap_host": "in.virgilio.it", "imap_port": 993,
                 "smtp_host": "out.virgilio.it", "smtp_port": 465,
                 "domains": ["virgilio.it"]},
    "alice":   {"name": "Alice", "imap_host": "in.alice.it", "imap_port": 143,
                "smtp_host": "out.alice.it", "smtp_port": 587,
                "domains": ["alice.it"], "tim_only": True},
    "tim":     {"name": "TIM", "imap_host": "imap.tim.it", "imap_port": 143,
                "smtp_host": "smtp.tim.it", "smtp_port": 587,
                "domains": ["tim.it"], "tim_only": True},
    "tin":     {"name": "Tin.it", "imap_host": "imaps.tin.it", "imap_port": 143,
                "smtp_host": "smtps.tin.it", "smtp_port": 587,
                "domains": ["tin.it"], "tim_only": True},
    "yahoo":   {"name": "Yahoo", "imap_host": "imap.mail.yahoo.com", "imap_port": 993,
                "smtp_host": "smtp.mail.yahoo.com", "smtp_port": 465,
                "domains": ["yahoo.com", "yahoo.it", "ymail.com", "rocketmail.com"],
                "app_password": True},
    "icloud":  {"name": "iCloud", "imap_host": "imap.mail.me.com", "imap_port": 993,
                "smtp_host": "smtp.mail.me.com", "smtp_port": 587,
                "domains": ["icloud.com", "me.com", "mac.com"], "app_password": True},
    "fastweb": {"name": "Fastweb", "imap_host": "imap.fastwebnet.it", "imap_port": 993,
                "smtp_host": "smtp.fastwebnet.it", "smtp_port": 465,
                "domains": ["fastwebnet.it"]},
    "gmx":     {"name": "GMX", "imap_host": "imap.gmx.com", "imap_port": 993,
                "smtp_host": "mail.gmx.com", "smtp_port": 587,
                "domains": ["gmx.com"]},
    "pec_aruba": {"name": "PEC Aruba", "imap_host": "imaps.pec.aruba.it", "imap_port": 993,
                  "smtp_host": "smtps.pec.aruba.it", "smtp_port": 465,
                  "domains": ["pec.it", "arubapec.it"]},
    "aol":     {"name": "AOL", "imap_host": "imap.aol.com", "imap_port": 993,
                "smtp_host": "smtp.aol.com", "smtp_port": 465,
                "domains": ["aol.com", "verizon.net"], "app_password": True},
    "att":     {"name": "AT&T", "imap_host": "imap.mail.att.net", "imap_port": 993,
                "smtp_host": "smtp.mail.att.net", "smtp_port": 465,
                "domains": ["att.net", "sbcglobal.net", "bellsouth.net"], "app_password": True},
    "comcast": {"name": "Comcast / Xfinity", "imap_host": "imap.comcast.net", "imap_port": 993,
                "smtp_host": "smtp.comcast.net", "smtp_port": 587,
                "domains": ["comcast.net"]},
    "fastmail": {"name": "Fastmail", "imap_host": "imap.fastmail.com", "imap_port": 993,
                 "smtp_host": "smtp.fastmail.com", "smtp_port": 465,
                 "domains": ["fastmail.com", "fastmail.fm"], "app_password": True},
    "mailcom": {"name": "mail.com", "imap_host": "imap.mail.com", "imap_port": 993,
                "smtp_host": "smtp.mail.com", "smtp_port": 587,
                "domains": ["mail.com"]},
    "zoho":    {"name": "Zoho Mail", "imap_host": "imap.zoho.com", "imap_port": 993,
                "smtp_host": "smtp.zoho.com", "smtp_port": 465,
                "domains": ["zoho.com", "zohomail.com"]},
    # Hosting mailboxes live on the customer's own domain: no domain to
    # recognise, the user picks them from the list.
    "godaddy": {"name": "GoDaddy", "imap_host": "imap.secureserver.net", "imap_port": 993,
                "smtp_host": "smtpout.secureserver.net", "smtp_port": 465,
                "domains": []},
    "namecheap": {"name": "Namecheap Private Email", "imap_host": "mail.privateemail.com",
                  "imap_port": 993, "smtp_host": "mail.privateemail.com", "smtp_port": 465,
                  "domains": []},
    # Proton has no IMAP of its own: Proton Mail Bridge, running on this
    # computer, offers it on these ports (its defaults) with its own password.
    "proton":  {"name": "Proton Mail (Bridge)", "imap_host": "127.0.0.1", "imap_port": 1143,
                "smtp_host": "127.0.0.1", "smtp_port": 1025,
                "domains": ["proton.me", "protonmail.com", "pm.me"], "bridge": True},
}


def provider_for_email(email: str) -> Optional[str]:
    """The known provider of an address, by its domain; None if unknown."""
    domain = (email or "").rsplit("@", 1)[-1].strip().lower()
    if not domain or "@" not in (email or ""):
        return None
    for key, p in IMAP_PROVIDERS.items():
        if domain in p.get("domains", ()):
            return key
    return None


@router.get("/accounts/providers")
def imap_providers():
    out = [{"key": k, **v} for k, v in IMAP_PROVIDERS.items()]
    out.append({"key": "custom", "name": "Altro (manuale)", "imap_host": "",
                "imap_port": 993, "smtp_host": "", "smtp_port": 465, "domains": []})
    return out


class ImapAccountRequest(BaseModel):
    name: str
    email: str
    password: str
    provider: Optional[str] = None      # chiave di IMAP_PROVIDERS, oppure "custom"
    imap_host: Optional[str] = None
    imap_port: Optional[int] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None


def _say(it: str, en: str) -> str:
    """A message for the person adding the account, in their language."""
    try:
        from gigamail import policy
        return it if policy.user_lang() == "it" else en
    except Exception:
        return en


def _resolve_imap_hosts(req: ImapAccountRequest) -> dict:
    """Host espliciti vincono; altrimenti vengono dal provider. Un provider
    sconosciuto o un 'custom' senza host e' un errore dell'utente (400),
    non un account salvato a meta'."""
    base = dict(IMAP_PROVIDERS.get((req.provider or "").lower(), {}))
    if req.provider and not base and req.provider.lower() != "custom":
        raise HTTPException(400, f"provider sconosciuto: {req.provider}")
    hosts = {
        "imap_host": (req.imap_host or base.get("imap_host") or "").strip(),
        "imap_port": int(req.imap_port or base.get("imap_port") or 993),
        "smtp_host": (req.smtp_host or base.get("smtp_host") or "").strip(),
        "smtp_port": int(req.smtp_port or base.get("smtp_port") or 465),
    }
    if not hosts["imap_host"] or not hosts["smtp_host"]:
        raise HTTPException(400, _say(
            "Scrivi il server IMAP e il server SMTP, oppure scegli un provider dall'elenco.",
            "Type the IMAP server and the SMTP server, or pick a provider from the list."))
    return hosts


# The other usual port of each protocol. A server typed by hand is often
# right with the wrong port (993 with implicit TLS, 143 with STARTTLS; 465
# and 587 for sending): the other one is tried before giving up. Both are
# encrypted before any login, so the password never travels in clear.
_IMAP_PORTS = (993, 143)
_SMTP_PORTS = (465, 587)
SMTP_PROBE_TIMEOUT = 8
# The person is waiting in front of the form, and two ports may be tried:
# shorter than the sync's own wait.
IMAP_CHECK_TIMEOUT = 6


def _ports_to_try(port: int, usual: tuple, fallback: bool) -> list:
    return [port] + ([p for p in usual if p != port] if fallback else [])


def _imap_failure(e: Exception) -> str:
    """auth | certificate | unknown_host | unreachable."""
    from gigamail.core import imap_client
    if isinstance(e, imap_client.CertificatoNonValido):
        return "certificate"
    # _connect wraps the last error as "... (email@host:port): <error>": the
    # address must not be read as the error.
    low = (str(e) or e.__class__.__name__).rsplit("): ", 1)[-1].lower()
    if any(w in low for w in ("authenticat", "login", "credential", "password")):
        return "auth"
    if any(w in low for w in ("getaddrinfo", "name or service not known",
                              "nodename nor servname", "no address associated")):
        return "unknown_host"
    return "unreachable"


def _bridge_error(kind: str) -> HTTPException:
    if kind == "auth":
        return HTTPException(400, _say(
            "Proton Mail Bridge ha rifiutato la password. Serve quella che mostra Bridge "
            "(nella sua finestra, alla voce della casella), non la password del tuo account Proton.",
            "Proton Mail Bridge refused the password. It wants the one Bridge shows (in its "
            "window, under the mailbox), not your Proton account's password."))
    return HTTPException(400, _say(
        "Proton Mail Bridge non risponde su questo computer. Proton si collega solo tramite Bridge: "
        "installalo da proton.me/mail/bridge, aprilo ed entra con il tuo account, poi riprova. "
        "Se in Bridge hai cambiato le porte, scegli «Personalizzato» e scrivile.",
        "Proton Mail Bridge does not answer on this computer. Proton connects only through Bridge: "
        "install it from proton.me/mail/bridge, open it and sign in, then try again. If you "
        "changed the ports in Bridge, pick \"Custom\" and type them."))


def _imap_error(kind: str, host: str, ports: list, app_password: bool,
                e: Exception, bridge: bool = False, tim_only: bool = False) -> HTTPException:
    if bridge and kind in ("auth", "unreachable"):
        return _bridge_error(kind)
    tried = _say(" e ", " and ").join(str(p) for p in ports)
    if kind == "auth":
        msg = _say(
            f"Il server {host} ha risposto ma ha rifiutato email o password. Controlla di averle scritte giuste.",
            f"The server {host} answered but refused the email or the password. Check that both are typed right.")
        if app_password:
            msg += _say(
                " Questo provider non accetta la password normale: creane una «password per le app» "
                "nelle impostazioni di sicurezza del tuo account e usa quella.",
                " This provider does not take the normal password: create an \"app password\" in "
                "your account's security settings and use that one.")
        else:
            msg += _say(
                " Alcuni provider vogliono una «password per le app» al posto di quella normale, "
                "o che l'accesso IMAP sia acceso nelle impostazioni della casella.",
                " Some providers want an \"app password\" instead of the normal one, or IMAP "
                "access switched on in the mailbox settings.")
    elif kind == "unknown_host":
        msg = _say(
            f"Il server «{host}» non esiste. Controlla come è scritto: il nome giusto è nelle "
            "istruzioni del tuo provider, alla voce «server IMAP» o «posta in arrivo».",
            f"The server \"{host}\" does not exist. Check the spelling: the right name is in your "
            "provider's instructions, under \"IMAP server\" or \"incoming mail\".")
    elif kind == "certificate":
        msg = _say(
            f"Il server {host} ha un certificato di sicurezza non valido, quindi la password non è "
            "stata inviata. Controlla il nome del server.",
            f"The server {host} has a security certificate that is not valid, so the password was "
            "not sent. Check the server's name.")
    elif tim_only:
        msg = _say(
            f"Il server {host} (porta {tried}) non risponde. TIM fa entrare i programmi di posta "
            "solo se la casella è associata a una linea TIM attiva o se sei collegato alla rete TIM: "
            "altrimenti resta la webmail. Prova dalla linea o dall'hotspot di un telefono TIM.",
            f"The server {host} (port {tried}) does not answer. TIM lets mail programs in only if "
            "the mailbox belongs to an active TIM line or if you are on TIM's network: otherwise "
            "there is the webmail. Try from a TIM line or the hotspot of a TIM phone.")
    else:
        msg = _say(
            f"Non riesco a collegarmi a {host} (porta {tried}). Controlla il nome del server IMAP "
            "nelle istruzioni del tuo provider. Se è giusto, il provider potrebbe non offrire IMAP "
            "(solo POP3, che GigaMail non usa) o permetterlo solo dalla propria rete.",
            f"Cannot connect to {host} (port {tried}). Check the IMAP server's name in your "
            "provider's instructions. If it is right, the provider may not offer IMAP (only POP3, "
            "which GigaMail does not use) or may allow it only from its own network.")
    return HTTPException(400, msg)


def _verify_imap_login(host: str, port: int, email: str, password: str,
                       fallback: bool = False, app_password: bool = False,
                       bridge: bool = False, tim_only: bool = False) -> int:
    """Log in before saving: a wrong password must fail here, not at the
    first sync. Returns the port that worked: with `fallback`, the other
    usual port is tried when the given one does not answer."""
    from gigamail.core import imap_client
    tried: list = []
    last: Optional[Exception] = None
    for p in _ports_to_try(port, _IMAP_PORTS, fallback):
        try:
            conn = imap_client._connect(host, p, email, password, timeout=IMAP_CHECK_TIMEOUT)
        except Exception as e:
            kind = _imap_failure(e)
            if kind != "unreachable":
                # The server answered, or cannot exist: another port changes nothing.
                raise _imap_error(kind, host, tried + [p], app_password, e, bridge,
                                  tim_only) from e
            tried.append(p)
            last = e
            continue
        try:
            conn.logout()
        except Exception:
            pass
        return p
    raise _imap_error("unreachable", host, tried, app_password, last, bridge, tim_only) from last


def _smtp_answers(host: str, port: int) -> bool:
    """Does the sending server answer, encrypted, on this port? No login."""
    import smtplib

    from gigamail.core import tls
    ctx = tls.client_context()
    try:
        if int(port) == 465:
            server = smtplib.SMTP_SSL(host, port, context=ctx, timeout=SMTP_PROBE_TIMEOUT)
        else:
            server = smtplib.SMTP(host, port, timeout=SMTP_PROBE_TIMEOUT)
            server.starttls(context=ctx)
        try:
            server.quit()
        except Exception:
            pass
        return True
    except Exception:
        return False


def _is_local(host: str) -> bool:
    return (host or "").strip().lower() in ("localhost", "127.0.0.1", "::1")


def _working_smtp_port(host: str, port: int, fallback: bool) -> Optional[int]:
    """The port the sending server answers on, or None if none does."""
    for p in _ports_to_try(port, _SMTP_PORTS, fallback):
        if _smtp_answers(host, p):
            return p
    return None


@router.post("/accounts/imap")
def add_imap(req: ImapAccountRequest):
    name = (req.name or "").strip()
    email = (req.email or "").strip()
    if not name or not email or not req.password:
        raise HTTPException(400, _say("Scrivi nome, email e password.",
                                      "Type the name, the email and the password."))
    hosts = _resolve_imap_hosts(req)
    preset = IMAP_PROVIDERS.get((req.provider or "").lower(), {})
    # Ports are guessed only for a server typed by hand: a preset's are known.
    by_hand = not preset or bool(req.imap_host)
    notes = []
    asked_imap, asked_smtp = hosts["imap_port"], hosts["smtp_port"]
    hosts["imap_port"] = _verify_imap_login(
        hosts["imap_host"], asked_imap, email, req.password,
        fallback=by_hand, app_password=bool(preset.get("app_password")) and not req.imap_host,
        bridge=bool(preset.get("bridge")) and not req.imap_host,
        tim_only=bool(preset.get("tim_only")) and not req.imap_host)
    if hosts["imap_port"] != asked_imap:
        notes.append(_say(
            f"Posta in arrivo: la porta {asked_imap} non rispondeva, uso la {hosts['imap_port']}.",
            f"Incoming mail: port {asked_imap} did not answer, using {hosts['imap_port']}."))
    if not _is_local(hosts["smtp_host"]):
        smtp_port = _working_smtp_port(hosts["smtp_host"], asked_smtp,
                                       fallback=not preset or bool(req.smtp_host))
        if smtp_port is None:
            notes.append(_say(
                f"Non ho potuto verificare il server di invio {hosts['smtp_host']} (porta {asked_smtp}): "
                "la casella è collegata e la posta si legge, ma se l'invio non funziona "
                "controlla server e porta SMTP.",
                f"The sending server {hosts['smtp_host']} (port {asked_smtp}) could not be checked: "
                "the mailbox is connected and mail can be read, but if sending fails check the "
                "SMTP server and port."))
        elif smtp_port != asked_smtp:
            hosts["smtp_port"] = smtp_port
            notes.append(_say(
                f"Posta in uscita: la porta {asked_smtp} non rispondeva, uso la {smtp_port}.",
                f"Outgoing mail: port {asked_smtp} did not answer, using {smtp_port}."))
    acc_id = core_accounts.add_imap_account(name, email, req.password, **hosts)
    # Il primo account diventa attivo: senza, la console resta senza
    # selezione finche' l'utente non ne sceglie uno a mano.
    if len(core_accounts.get_accounts()) == 1:
        core_accounts.set_active_account(acc_id)
    return {"success": True, "account_id": acc_id, "imap_port": hosts["imap_port"],
            "smtp_port": hosts["smtp_port"], "notes": notes}


# ── IDENTITA + FILE DI CONOSCENZA ────────────────────────────────────

@router.get("/accounts/{account_id}/identity")
def get_identity(account_id: int):
    return core_accounts.get_identity(account_id)


class IdentityRequest(BaseModel):
    who_am_i: str = ""
    what_i_do: str = ""
    tone: str = ""
    key_info: str = ""
    file_paths: Optional[List[str]] = None


@router.post("/accounts/{account_id}/identity")
def set_identity(account_id: int, req: IdentityRequest):
    return core_accounts.set_identity(
        account_id, who_am_i=req.who_am_i, what_i_do=req.what_i_do,
        tone=req.tone, key_info=req.key_info, file_paths=req.file_paths or [],
    )


class SignatureRequest(BaseModel):
    signature: str = ""
    # The "Sent via gigamail.ai" line; None leaves it as it is.
    sent_via: Optional[bool] = None
    # The flower next to that line; None leaves it as it is.
    flower: Optional[bool] = None


@router.get("/accounts/{account_id}/signature")
def get_signature(account_id: int):
    return {"signature": signature.get(account_id),
            "sent_via": signature.sent_via_enabled(account_id),
            "flower": signature.flower_enabled(account_id),
            "sent_via_text": signature.sent_via_line()}


@router.post("/accounts/{account_id}/signature")
def set_signature(account_id: int, req: SignatureRequest):
    if not core_accounts.get_account_by_id(account_id):
        raise HTTPException(404, "Account not found")
    try:
        saved = signature.save(account_id, req.signature)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    if req.sent_via is not None:
        signature.set_sent_via(account_id, req.sent_via)
    if req.flower is not None:
        signature.set_flower(account_id, req.flower)
    return {"signature": saved, "sent_via": signature.sent_via_enabled(account_id),
            "flower": signature.flower_enabled(account_id)}


class AttachmentMaskRequest(BaseModel):
    # None leaves the switch, or the field rules, as they are.
    enabled: Optional[bool] = None
    fields: Optional[List[dict]] = None
    types: Optional[List[str]] = None


def _attachment_mask_state(account_id: int) -> dict:
    try:
        fields = attachment_mask.field_rules(account_id)
    except Exception:
        fields = []
    return {"enabled": attachment_mask.enabled(account_id), "fields": fields,
            "types": attachment_mask.types(account_id),
            "all_types": list(attachment_mask.TYPES)}


@router.get("/accounts/{account_id}/attachment-mask")
def get_attachment_mask(account_id: int):
    return _attachment_mask_state(account_id)


@router.post("/accounts/{account_id}/attachment-mask")
def set_attachment_mask(account_id: int, req: AttachmentMaskRequest):
    if not core_accounts.get_account_by_id(account_id):
        raise HTTPException(404, "Account not found")
    try:
        if req.fields is not None:
            # Checked before anything is stored: a refused request changes nothing.
            attachment_mask._clean_rules(req.fields)
        if req.types is not None:
            attachment_mask.save_types(account_id, req.types)
        if req.fields is not None:
            attachment_mask.save_field_rules(account_id, req.fields)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    if req.enabled is not None:
        attachment_mask.set_enabled(account_id, req.enabled)
    return _attachment_mask_state(account_id)


@router.get("/accounts/{account_id}/identity/files")
def identity_files(account_id: int):
    ident = core_accounts.get_identity(account_id)
    return identity_reader.list_all_files(ident.get("file_paths") or [])


# ── AUTH MICROSOFT (device flow: la console e' l'umano) ─────────────

# The device-code sign-in in progress. Kept in memory and on disk: between
# "start" and "I entered the code" the backend can be restarted (the
# console replaces it each time it opens), and the code the user is
# looking at must still be good.
#
# One lock for starting, completing and forgetting a sign-in: a new code
# asked for while another is being checked waits for that check, and is
# not wiped by its end. Each flow has an id the console sends back, so
# "done" is only ever said about the sign-in the console is asking about.
_login_flow: dict = {}
_login_lock = threading.Lock()
_FLOW_ID = "gm_flow_id"
# The id of the last sign-in completed, for a second click that arrives
# after the first one has already finished the job.
_login_done_id: str = ""


def _forget_login_flow() -> None:
    global _login_flow
    _login_flow = {}
    core_auth.clear_login_flow()


@router.get("/auth/status")
def auth_status():
    return {"logged_in": core_auth.is_logged_in()}


@router.get("/auth/login")
def auth_login():
    global _login_flow, _login_done_id
    with _login_lock:
        try:
            data = core_auth.get_login_url()
        except core_auth.LoginUnavailable as e:
            # No code from Microsoft: the sign-in in progress, if any, is
            # left as it is, and the console is told why.
            raise HTTPException(status_code=502, detail=str(e)) from e
        flow = data["flow"]
        flow[_FLOW_ID] = secrets.token_urlsafe(12)
        _login_flow = flow
        _login_done_id = ""      # a new sign-in: the last one's "done" is not its answer
        core_auth.store_login_flow(flow)
        return {"verification_uri": data["verification_uri"], "user_code": data["user_code"],
                "flow_id": flow[_FLOW_ID]}


def _save_signed_in_account(result: dict) -> int:
    """Save the account that just signed in (see core_accounts.save_microsoft_sign_in)."""
    name, email_addr, username, token_cache = core_auth.signed_in_account(result)
    return core_accounts.save_microsoft_sign_in(name, email_addr, token_cache, username)


@router.post("/auth/complete")
def auth_complete(flow_id: Optional[str] = None):
    """Finish the sign-in the user has entered the code for.

    Always answers {"success": bool}; when false, "reason" says what the
    console should do: "pending" (the code is not in yet: the same code is
    still good, ask again), "expired" or "no_flow" (start again with a new
    code), "failed" (Microsoft refused it: start again).

    flow_id is the one /auth/login gave with the code. A console that
    sends it is answered about that sign-in only; an older one, which
    sends none, about the sign-in in progress.
    """
    global _login_flow, _login_done_id
    with _login_lock:   # two clicks do not redeem the same code twice
        flow = _login_flow or core_auth.load_login_flow()
        current_id = (flow or {}).get(_FLOW_ID, "")
        if flow_id and flow_id != current_id:
            # Not the sign-in in progress: either the one just completed
            # (a second click), or one that is gone.
            if flow_id == _login_done_id:
                return {"success": True}
            return {"success": False, "reason": "no_flow"}
        if not flow:
            return {"success": False, "reason": "no_flow"}
        result, status = core_auth.complete_login_status(flow)
        if status == core_auth.LOGIN_PENDING:
            # Keep what the check changed in it: when it was last asked,
            # and a longer interval if Microsoft said to slow down.
            _login_flow = flow
            core_auth.store_login_flow(flow)
            return {"success": False, "reason": "pending"}
        _forget_login_flow()
        if status != core_auth.LOGIN_DONE:
            return {"success": False, "reason": status}
        _save_signed_in_account(result)
        _login_done_id = current_id
        return {"success": True}


@router.post("/auth/logout")
def auth_logout():
    core_auth.logout()
    return {"success": True}
