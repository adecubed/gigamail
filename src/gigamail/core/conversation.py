# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""The mails of a conversation, for the person answering one of them.

The reply window shows the mail being answered. The earlier ones could be
read only where that mail still quoted them, and a correspondent who
trims the quotes, or writes a new mail on the same subject, leaves
nothing to read. Here the conversation is rebuilt from GigaMail's own
archive: every folder at once (the mails received and the answers sent),
the whole history, with no call to the mail server.

A mail belongs to the conversation when it has the same subject, "Re:"
and "Fwd:" aside, and shares a correspondent with the mail being
answered. The subject alone is not enough: "Information request" comes
from many people. Matching is not by Message-ID headers: the archive's
rows do not hold In-Reply-To or References, and opening every stored
mail to read them would make the reply window wait.

The archive is as fresh as its last sync. A mail that arrived a moment
ago may not be in it yet: it is then read from the server for its subject
and correspondents, and the earlier mails are found all the same.

This is for the person: nothing here is handed to the agent.
"""
import logging
from typing import Any, Dict, List, Optional, Set

from . import thread_drift

logger = logging.getLogger("gigamail.conversation")

# How many mails of a conversation are returned, the newest ones.
LIMIT = 30
# How many archived mails with that subject are looked at.
SCAN = 300
# The text of each mail, as much as a person reads in a side pane.
TEXT_MAX = 20000

_DRAFT_FOLDERS = ("draft", "bozz")


def _addresses(value: Any) -> Set[str]:
    """The lower-case addresses of a "a@x, b@y" field or of a provider's
    recipient list."""
    if isinstance(value, (list, tuple)):
        return {a for a in (thread_drift._address(v) for v in value) if "@" in a}
    return {a.strip().lower() for a in str(value or "").split(",") if "@" in a}


def _subject_core(subject: Any) -> str:
    """The subject without its "Re:" / "Fwd:" prefixes, as it is written."""
    return " ".join(thread_drift._PREFIX.sub("", str(subject or "")).split())


def _anchor(account_id, message_id: str, folder: str, mail=None) -> Optional[Dict[str, Any]]:
    """Subject and correspondents of the mail being answered: from the
    archive, or from the server when the archive does not have it yet."""
    from . import archivio
    row = archivio.store().riga(account_id, message_id, folder)
    if row:
        return {"row_id": int(row["id"]), "subject": row.get("subject") or "",
                "people": {str(row.get("from_addr") or "").lower()}
                          | _addresses(row.get("to_addrs")) | _addresses(row.get("cc_addrs"))}
    if str(message_id).startswith(archivio.PREFISSO_ID):
        return None
    if mail is None:
        from . import mail_router as mail
    try:
        m = mail.get_message(account_id=account_id, message_id=message_id, folder=folder) or {}
    except Exception as e:
        logger.info("mail %s not read for its conversation: %s", message_id, e)
        return None
    if not m:
        return None
    return {"row_id": None, "subject": str(m.get("subject") or ""),
            "people": {thread_drift._address(m.get("from") or m.get("sender"))}
                      | _addresses(m.get("toRecipients") or [])
                      | _addresses(m.get("ccRecipients") or [])}


def of(account_id, message_id: str, folder: str = "", mail=None) -> Dict[str, Any]:
    """The other mails of the conversation a mail belongs to, newest first.

    Returns {"messages": [...]}; each has id ("arch-N", it opens like any
    mail), folder, from, from_name, to, subject, date, own (the account
    wrote it) and text. The mail itself is not in the list. Never raises:
    a conversation that cannot be rebuilt is an empty one.
    """
    empty: Dict[str, Any] = {"messages": []}
    if account_id is None or not message_id:
        return empty
    try:
        from . import archivio, mail_router
        anchor = _anchor(account_id, str(message_id), folder, mail)
        if not anchor:
            return empty
        core = _subject_core(anchor["subject"])
        wanted = thread_drift.normalize_subject(anchor["subject"])
        if not core or not wanted:
            return empty        # no subject: nothing safe to match on
        account = (mail or mail_router)._account(account_id) or {}
        own = str(account.get("email") or "").strip().lower()
        people = {p for p in anchor["people"] if p and p != own}

        found: List[Dict[str, Any]] = []
        for row in archivio.store().with_subject(int(account_id), core, top=SCAN):
            if anchor["row_id"] is not None and int(row["id"]) == anchor["row_id"]:
                continue
            if thread_drift.normalize_subject(row.get("subject")) != wanted:
                continue
            if any(mark in str(row.get("folder") or "").lower() for mark in _DRAFT_FOLDERS):
                continue
            sender = str(row.get("from_addr") or "").lower()
            others = ({sender} | _addresses(row.get("to_addrs"))
                      | _addresses(row.get("cc_addrs"))) - {own}
            if people and not (people & others):
                continue
            found.append({
                "id": f"{archivio.PREFISSO_ID}{row['id']}",
                "folder": row.get("folder") or "",
                "from": sender,
                "from_name": row.get("from_name") or "",
                "to": row.get("to_addrs") or "",
                "subject": row.get("subject") or "",
                "date": row.get("date_utc") or "",
                "own": bool(own) and sender == own,
                "text": str(row.get("body_text") or "").strip()[:TEXT_MAX],
            })
            if len(found) >= LIMIT:
                break
        return {"messages": found}
    except Exception as e:
        logger.warning("conversation of %s not rebuilt: %s", message_id, e)
        return empty
