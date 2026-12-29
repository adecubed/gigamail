"""The attachments of one mail, each told apart from the others, and the
fetch of exactly one of them.

`mail_router.get_attachment` finds an attachment by its name and is
forgiving: two attachments with the same name are one, a name that is not
found can give another attachment, an inline image can answer for a
document, and a mail the server no longer gives is looked up in the
archive, where the same id in another folder is another mail. That suits
reading a text; it does not suit writing to the user's disk a file the user
approved by name and size.

Here an attachment is listed with a reference (`ref`) and fetched by it,
from the same place it was listed, and the fetch fails when what comes
back is not that attachment:

- Microsoft: the reference is Graph's attachment id. Listing reads the
  subject, the sender and the attachment list only: no content is
  downloaded and the mail is not marked as read.
- IMAP and the archive: the reference is the position among the mail's
  attachments, with the SHA-256 of the content. Listing reads the whole
  mail, in memory (GigaMail's IMAP path does not fetch single parts), from
  exactly the named folder, without marking it as read; nothing is kept.
"""
import email
import hashlib
from typing import Any, Dict, List, Tuple

from . import archivio, mail_guard, mail_router
from . import demo_mailbox as demo
from . import imap_client as imap
from . import mail as ms_mail


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _kind(a: Dict[str, Any], message_id: str) -> str:
    if str(message_id).startswith(archivio.PREFISSO_ID):
        return "archive"
    if a.get("type") == "demo":
        return "demo"
    if a.get("type", "microsoft") == "microsoft":
        return "microsoft"
    return "imap"


def _account(account_id: Any) -> Dict[str, Any]:
    a = mail_router._account(account_id)
    if not a:
        raise ValueError("account not found")
    return a


def _raw(a: Dict[str, Any], kind: str, message_id: str, folder: str) -> bytes:
    if kind == "archive":
        row = archivio.store().riga(a.get("id"), message_id)
        if not row:
            raise ValueError(f"message not found in the archive: {message_id}")
        from . import pgp
        raw, _info = pgp.open_raw(archivio.store().raw(row))
        return raw
    host, port, address, password = mail_router._imap_credentials(a)
    return imap.peek_raw(host, port, address, password, message_id,
                         folder=folder or "INBOX")


def _parts(kind: str, raw: bytes) -> Tuple[Any, List[Tuple[Any, str, bytes]]]:
    msg = email.message_from_bytes(raw)
    parts = []
    for part, name, payload in imap.attachment_parts(msg):
        # The note the archive keeps in place of a program is not a file
        # of the mail.
        if kind == "archive" and archivio._is_our_note(part):
            continue
        parts.append((part, name, payload))
    return msg, parts


def _is_program(part: Any, name: str) -> bool:
    """A part is a program when either of its names is: programs differ on
    whether they use Content-Disposition's or Content-Type's."""
    return bool(mail_guard.is_executable_name(name)
                or (part is not None and archivio._executable_name(part)))


def _sender(value: Any) -> str:
    if isinstance(value, dict):
        value = value.get("emailAddress") or value
    if isinstance(value, dict):
        value = value.get("address") or value.get("email") or value.get("name")
    return str(value or "")


def listing(account_id: Any, message_id: str, folder: str = "") -> Dict[str, Any]:
    """{subject, sender, attachments: [{ref, name, size, type, program,
    sha256?}]} for one mail. `program` marks a file that runs something
    when opened. ValueError when the mail is not found."""
    a = _account(account_id)
    kind = _kind(a, message_id)
    if kind == "microsoft":
        if str(message_id).isdigit():
            raise ValueError(f"'{message_id}' is not the id of a mail of this account")
        m = ms_mail.attachment_listing(message_id)
        return {"subject": str(m.get("subject") or ""), "sender": _sender(m.get("from")),
                "attachments": [
                    {"ref": str(x.get("id") or ""), "name": str(x.get("name") or ""),
                     "size": x.get("size"), "type": x.get("type"),
                     "program": _is_program(None, str(x.get("name") or ""))}
                    for x in m.get("attachments") or [] if x.get("id")]}
    if kind == "demo":
        m = demo.get_message(a, message_id)
        if not m:
            raise ValueError(f"message not found: {message_id}")
        seen: Dict[str, int] = {}
        for x in m.get("attachments") or []:
            seen[str(x.get("name") or "")] = seen.get(str(x.get("name") or ""), 0) + 1
        return {"subject": str(m.get("subject") or ""), "sender": _sender(m.get("from")),
                "attachments": [
                    {"ref": str(x.get("name") or ""), "name": str(x.get("name") or ""),
                     "size": x.get("size"), "type": x.get("contentType") or x.get("type"),
                     "program": _is_program(None, str(x.get("name") or ""))}
                    # the sample mailbox fetches by name: one that is there
                    # twice cannot be told apart
                    for x in m.get("attachments") or []
                    if x.get("name") and seen[str(x.get("name"))] == 1]}
    msg, parts = _parts(kind, _raw(a, kind, message_id, folder))
    return {"subject": imap._decode_header(msg.get("Subject", "")),
            "sender": imap._hdr_str(msg.get("From", "")).split("<")[-1].strip("> "),
            "attachments": [
                {"ref": str(i), "name": name, "size": len(payload),
                 "type": part.get_content_type(), "program": _is_program(part, name),
                 "sha256": _sha256(payload)}
                for i, (part, name, payload) in enumerate(parts)]}


def fetch(account_id: Any, message_id: str, folder: str, item: Dict[str, Any]) -> bytes:
    """The content of the attachment `item` (an entry of `listing`), or
    ValueError when the mail no longer holds exactly that attachment.
    Never another attachment, another folder's mail or the archive's copy
    in its place."""
    a = _account(account_id)
    kind = _kind(a, message_id)
    name = str(item.get("name") or "")
    ref = str(item.get("ref") or "")
    changed = ValueError(f"{name}: the mail no longer holds the attachment that was "
                         "approved")
    if kind == "microsoft":
        got = ms_mail.get_attachment_by_id(message_id, ref)
        if got["name"] != name or got["inline"]:
            raise changed
        if _is_program(None, got["name"]):
            raise ValueError(f"{name}: runs a program when opened: never saved")
        return got["data"]
    if kind == "demo":
        data = demo.get_attachment(a, message_id, ref)
        return data[0] if isinstance(data, tuple) else data
    _msg, parts = _parts(kind, _raw(a, kind, message_id, folder))
    try:
        part, found, payload = parts[int(ref)]
    except (ValueError, IndexError):
        raise changed from None
    if found != name or (item.get("sha256") and _sha256(payload) != item["sha256"]):
        raise changed
    if _is_program(part, found):
        raise ValueError(f"{name}: runs a program when opened: never saved")
    return payload
