# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""What happened in a thread while a reply waited for approval.

A reply is approved exactly as it was drafted: the arguments are frozen
when the request is made. That is what makes the approval mean something,
and it is also its blind spot. A request saved for later can wait days,
and meanwhile the correspondent may have written again ("found it, no need
to send the file", "the price changed"). The person approving saw the
draft, not the thread.

So before a reply that waited is approved, GigaMail looks at the mailbox
again: mails that arrived after the draft from the same correspondent or
with the same subject are "new in the thread", and the approval window
shows them next to the draft. The draft is never changed: if the new mails
change the answer, the person rejects and asks again.

Only a request that waited is looked at: one saved for later, or drafted
more than STALE_AFTER ago. Most replies are approved minutes after the
draft, when the thread has not moved; looking at the mailbox for them
would only make every approval slower.

Mails the person sent themselves in that thread (from another device, or
from webmail) are shown too, but do not hold the approval back: reading
your own words is not news.

Matching is by correspondent and subject, not by Message-ID headers:
listing a folder returns neither In-Reply-To nor References for IMAP, and
fetching the headers of every recent mail to rebuild the thread would make
each approval slow. A mail from the same correspondent on another subject
counts as new: when someone writes again while you are answering them, it
is worth a look.
"""
import hashlib
import logging
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("gigamail.thread_drift")

TOOLS = ("reply_mail",)
# A reply approved within this many seconds of its draft is not looked at.
STALE_AFTER = 3600
# How many recent mails per folder are looked at. A thread that moved by
# more than this while a draft waited is a thread to re-read anyway.
SCAN = 30
# How many new mails get a preview of their text (each may cost a fetch).
PREVIEWS = 5
PREVIEW_CHARS = 280

_PREFIX = re.compile(r"^\s*((re|r|fw|fwd|i|inoltra|aw|wg|sv|tr)\s*(\[\d+\])?\s*:\s*)+",
                     re.IGNORECASE)


def normalize_subject(subject: Any) -> str:
    """'Re: Fwd: Offer' and 'offer' are the same thread subject."""
    s = _PREFIX.sub("", str(subject or ""))
    return " ".join(s.split()).casefold()


def _address(value: Any) -> str:
    if isinstance(value, dict):
        inner = value.get("emailAddress") if isinstance(value.get("emailAddress"), dict) else value
        return str(inner.get("address") or "").strip().lower()
    text = str(value or "")
    m = re.search(r"<([^>]+)>", text)
    return (m.group(1) if m else text).strip().lower()


def _name(value: Any) -> str:
    if isinstance(value, dict):
        inner = value.get("emailAddress") if isinstance(value.get("emailAddress"), dict) else value
        return str(inner.get("name") or "").strip()
    return ""


def _timestamp(value: Any) -> Optional[float]:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = parsedate_to_datetime(raw)
        except (TypeError, ValueError):
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _one_line(text: Any, limit: int = PREVIEW_CHARS) -> str:
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[:limit - 1].rstrip() + "…"


def _preview_text(message: Dict[str, Any], read: Callable[[str, str], Dict[str, Any]]) -> str:
    """The first lines of a mail, as a person would see them: Graph lists
    a bodyPreview; IMAP lists none, so the mail is read."""
    if message.get("bodyPreview"):
        return _one_line(message["bodyPreview"])
    try:
        full = read(str(message.get("id") or ""), str(message.get("folder") or ""))
    except Exception as e:
        logger.info("new mail %s not read for its preview: %s", message.get("id"), e)
        return ""
    from . import html_text
    return _one_line(html_text.read_mail(full or {}).visible)


def token_of(items: List[Dict[str, Any]]) -> str:
    """Names a set of new mails. Approving after reading them sends this
    back: a mail that arrives between reading and approving changes the
    token, and the approval asks again."""
    ids = sorted(f"{i.get('folder')}:{i.get('id')}" for i in items)
    return hashlib.sha256("\n".join(ids).encode("utf-8")).hexdigest()[:16] if ids else ""


def _entry(message: Dict[str, Any], own: bool) -> Dict[str, Any]:
    return {
        "id": str(message.get("id") or ""),
        "folder": str(message.get("folder") or ""),
        "from": _address(message.get("from")),
        "from_name": _name(message.get("from")),
        "subject": str(message.get("subject") or ""),
        "received": str(message.get("receivedDateTime") or ""),
        "own": own,
    }


def worth_checking(rec: Dict[str, Any], now: Optional[float] = None) -> bool:
    """True for a pending reply that waited: saved for later, or drafted
    more than STALE_AFTER seconds ago. Any other request is approved with
    no lookup at all."""
    if not rec or rec.get("tool") not in TOOLS:
        return False
    from gigamail import policy
    if rec.get("status") != policy.PENDING:
        return False
    if rec.get("saved_at"):
        return True
    created = float(rec.get("created_at") or 0)
    return (time.time() if now is None else now) - created >= STALE_AFTER


def check(rec: Dict[str, Any], mail=None, previews: bool = True) -> Dict[str, Any]:
    """New mails in the thread of a pending reply request.

    Returns {"checked": bool, "new": [...], "own": [...], "token": str}.
    "new" are mails from others (they hold the approval back until read),
    "own" are mails the account itself sent (shown, never holding back).
    checked=False means the mailbox could not be read: the approval is not
    held back by a lookup that failed, and the reason is in "error".
    With previews=False no mail is opened for its first lines: enough to
    know whether anything is new, which is all the approval itself needs.
    """
    empty = {"checked": False, "new": [], "own": [], "token": ""}
    if not rec or rec.get("tool") not in TOOLS:
        return empty
    args = rec.get("args") or {}
    message_id = str(args.get("message_id") or "")
    if not message_id:
        return empty
    if mail is None:
        from . import mail_router as mail
    account_id = args.get("account_id")
    folder = str(args.get("folder") or "inbox")
    since = float(rec.get("created_at") or 0)
    try:
        original = mail.get_message(account_id=account_id, message_id=message_id,
                                    folder=folder) or {}
        account = mail._account(account_id) or {}
        own_address = str(account.get("email") or "").strip().lower()
        incoming = mail.get_messages(account_id=account_id, folder=folder, top=SCAN) or []
        try:
            sent = mail.get_messages(account_id=account_id, folder="sent", top=SCAN) or []
        except Exception as e:      # a mailbox without a Sent folder we can find
            logger.info("sent folder not read for thread check: %s", e)
            sent = []
    except Exception as e:
        logger.info("thread of %s not checked: %s", rec.get("request_id"), e)
        return {**empty, "error": str(e)}

    correspondent = _address(original.get("from") or original.get("sender"))
    subject = normalize_subject(original.get("subject"))

    def in_thread(m: Dict[str, Any], by_sender: bool) -> bool:
        if str(m.get("id") or "") == message_id:
            return False
        ts = _timestamp(m.get("receivedDateTime") or m.get("sentDateTime"))
        if ts is None or ts <= since:
            return False
        same_subject = bool(subject) and normalize_subject(m.get("subject")) == subject
        return same_subject or (by_sender and correspondent
                                and _address(m.get("from")) == correspondent)

    new, own = [], []
    for m in incoming:
        if not in_thread(m, by_sender=True):
            continue
        m.setdefault("folder", folder)
        is_own = bool(own_address) and _address(m.get("from")) == own_address
        (own if is_own else new).append(m)
    for m in sent:
        if in_thread(m, by_sender=False):
            m.setdefault("folder", "sent")
            own.append(m)

    def read(mid: str, fld: str) -> Dict[str, Any]:
        return mail.get_message(account_id=account_id, message_id=mid, folder=fld)

    def entries(items: List[Dict[str, Any]], is_own: bool) -> List[Dict[str, Any]]:
        items = sorted(items, key=lambda m: _timestamp(m.get("receivedDateTime")) or 0)
        out = []
        for i, m in enumerate(items):
            e = _entry(m, is_own)
            e["preview"] = _preview_text(m, read) if previews and i < PREVIEWS else ""
            out.append(e)
        return out

    new_entries = entries(new, False)
    return {"checked": True, "new": new_entries, "own": entries(own, True),
            "token": token_of(new_entries)}


def holds_back(drift: Dict[str, Any], seen_token: str = "") -> bool:
    """True when there are new mails from others the person has not
    confirmed reading (their token differs from what they saw)."""
    return bool(drift.get("new")) and str(seen_token or "") != drift.get("token")


def text(drift: Dict[str, Any], it: bool, limit: int = 1200) -> str:
    """The new mails as plain text, for Telegram and the CLI."""
    lines: List[str] = []
    for e in drift.get("new") or []:
        who = e.get("from_name") or e.get("from") or "?"
        lines.append(f"• {who} — «{e.get('subject') or ''}» ({e.get('received') or ''})")
        if e.get("preview"):
            lines.append(f"  {e['preview']}")
    for e in drift.get("own") or []:
        lines.append(("• Tu" if it else "• You") + f" — «{e.get('subject') or ''}» ({e.get('received') or ''})")
    body = "\n".join(lines)
    if len(body) > limit:
        body = body[:limit - 1] + "…"
    n = len(drift.get("new") or [])
    head = (f"⚠ Nel thread sono arrivate {n} mail dopo questa bozza:" if it
            else f"⚠ {n} new message{'s' if n != 1 else ''} in the thread since this draft:")
    if not n:
        head = ("Nel thread hai scritto tu dopo questa bozza:" if it
                else "You wrote in the thread after this draft:")
    return head + "\n" + body
