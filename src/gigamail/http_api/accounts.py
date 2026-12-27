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


# Provider IMAP noti: la console manda la chiave, qui si risolvono gli host.
# Outlook/Microsoft 365 via IMAP usa SMTP 587 + STARTTLS (send_message lo
# gestisce: 465 = SSL implicito, altro = STARTTLS).
IMAP_PROVIDERS = {
    "aruba":   {"name": "Aruba", "imap_host": "imaps.aruba.it", "imap_port": 993,
                "smtp_host": "smtps.aruba.it", "smtp_port": 465},
    "gmail":   {"name": "Gmail", "imap_host": "imap.gmail.com", "imap_port": 993,
                "smtp_host": "smtp.gmail.com", "smtp_port": 465},
    "outlook": {"name": "Outlook / Microsoft 365", "imap_host": "outlook.office365.com",
                "imap_port": 993, "smtp_host": "smtp.office365.com", "smtp_port": 587},
    "libero":  {"name": "Libero", "imap_host": "imapmail.libero.it", "imap_port": 993,
                "smtp_host": "smtp.libero.it", "smtp_port": 465},
}


@router.get("/accounts/providers")
def imap_providers():
    out = [{"key": k, **v} for k, v in IMAP_PROVIDERS.items()]
    out.append({"key": "custom", "name": "Altro (manuale)", "imap_host": "",
                "imap_port": 993, "smtp_host": "", "smtp_port": 465})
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
        raise HTTPException(400, "host IMAP e SMTP obbligatori (o scegli un provider)")
    return hosts


def _verify_imap_login(host: str, port: int, email: str, password: str) -> None:
    """Prova il login IMAP prima di salvare: una password sbagliata deve
    fallire qui, nell'onboarding, non alla prima sincronizzazione."""
    from gigamail.core import imap_client
    try:
        conn = imap_client._connect(host, port, email, password)
    except Exception as e:
        msg = str(e) or e.__class__.__name__
        low = msg.lower()
        if "authenticat" in low or "login" in low or "credential" in low or "password" in low:
            raise HTTPException(400, f"login rifiutato da {host}: controlla email e password "
                                     f"(Gmail/Outlook richiedono una password per le app)") from e
        raise HTTPException(400, f"impossibile raggiungere {host}:{port}: {msg}") from e
    try:
        conn.logout()
    except Exception:
        pass


@router.post("/accounts/imap")
def add_imap(req: ImapAccountRequest):
    name = (req.name or "").strip()
    email = (req.email or "").strip()
    if not name or not email or not req.password:
        raise HTTPException(400, "nome, email e password obbligatori")
    hosts = _resolve_imap_hosts(req)
    _verify_imap_login(hosts["imap_host"], hosts["imap_port"], email, req.password)
    acc_id = core_accounts.add_imap_account(name, email, req.password, **hosts)
    # Il primo account diventa attivo: senza, la console resta senza
    # selezione finche' l'utente non ne sceglie uno a mano.
    if len(core_accounts.get_accounts()) == 1:
        core_accounts.set_active_account(acc_id)
    return {"success": True, "account_id": acc_id}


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
        data = core_auth.get_login_url()
        flow = data["flow"]
        flow[_FLOW_ID] = secrets.token_urlsafe(12)
        _login_flow = flow
        _login_done_id = ""      # a new sign-in: the last one's "done" is not its answer
        core_auth.store_login_flow(flow)
        return {"verification_uri": data["verification_uri"], "user_code": data["user_code"],
                "flow_id": flow[_FLOW_ID]}


def _signed_in_username(claims: dict, email_addr: str) -> str:
    """The name msal files this identity under: the sign-in name from the
    id token, which is not always the mailbox address."""
    return claims.get("preferred_username") or email_addr


def _save_signed_in_account(result: dict) -> int:
    """The account that just signed in: a new one, or the one already
    there with that address, which gets the new tokens (signing in again
    must not leave two copies of the same mailbox)."""
    # Token and claims of the account that JUST signed in (multi-account safe).
    claims = result.get("id_token_claims", {}) if isinstance(result, dict) else {}
    import requests as _rq
    me = _rq.get(
        "https://graph.microsoft.com/v1.0/me",
        headers={"Authorization": f"Bearer {result['access_token']}"}, timeout=15,
    ).json()
    email_addr = (me.get("mail") or me.get("userPrincipalName")
                  or claims.get("preferred_username") or "microsoft_user")
    name = me.get("displayName") or claims.get("name") or "Account Microsoft"
    # The copy kept with the account holds this identity only, not the
    # other Microsoft accounts' tokens that share the file.
    with open(core_auth.TOKEN_PATH, "r", encoding="utf-8") as f:
        token_cache = core_auth.only_identity(f.read(), _signed_in_username(claims, email_addr))
    acc_id = core_accounts.find_microsoft_account(email_addr)
    if acc_id is None:
        acc_id = core_accounts.add_microsoft_account(name, email_addr, token_cache)
    else:
        core_accounts.update_microsoft_token(acc_id, token_cache)
    core_accounts.set_active_account(acc_id)
    return acc_id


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
