# GigaMail - mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""The watcher tells the user when mail arrives, for the accounts they chose.

Until now only the console said "new mail", and only while it was open. The
watcher is the process that is always there (it starts at login), and it
already brings every new mail into the local archive: this reads what the
archive has just received and notifies it on the desktop.

Per account, one of:
  off      nothing (the default)
  all      every incoming mail
  replied  only mail from people the user has written to before

Never notified, in either mode: mail in the junk, bin, sent, draft and
outbox folders; mail the user sent; mail a spam filter matches; mail a
rule already turned into a request (that one has its own notification);
and mail that was already there when the account was switched on (or that
the archive is still importing from the past).

Up to three mails in one round get a notification each, with two buttons:
Reply opens the small reply window (what to answer, or Draft for a reply
of the agent's own; the watcher drafts it and sends it for approval), and
Open shows the mail in the console. More than three get one summary.
"""
import hashlib
import json
import re
import threading
import time
from typing import Any, Dict, List, Optional
from urllib.parse import quote

MODES = ("off", "all", "replied")
KV_KEY = "new_mail_notice"
# Where the watcher has read up to, one key per account and apart from the
# choice above: the backend writes the choice, the watcher writes these.
# Kept in one value, the watcher saved what it had read at the start of
# its round and brought back a choice the user had changed in the meantime.
CURSOR_PREFIX = "new_mail_cursor_"
_choice_lock = threading.Lock()
# One notification per mail up to this many in a round; a summary beyond.
SINGLE_LIMIT = 3
# How many rows of the archive are looked at per account in one round.
BATCH = 200
# A mail is "from now" when its date is at most this much before the moment
# the account was switched on: the date is written by the sender's clock.
DATE_SLACK_SECONDS = 6 * 3600
# The Reply button carries a key that names the mail (watcher/tg_risposte).
# The keys given out here are listed, with when, and dropped after a week:
# a notification that old is no longer on screen.
REPLY_KEYS = "new_mail_reply_keys"
REPLY_KEY_SECONDS = 7 * 24 * 3600

# Folders whose mail is not "incoming": by the words of their name, in the
# languages mail servers name them in. Whole words, so that a folder of
# the user's own ("Presentazioni", "Robin") is not taken for one of these.
_NOT_INCOMING_WORDS = frozenset((
    "junk", "spam", "indesiderata", "bulk",
    "trash", "deleted", "cestino", "eliminata", "eliminati",
    "sent", "inviata", "inviati", "outbox", "uscita",
    "draft", "drafts", "bozze", "bozza", "templates", "modelli",
))


def _incoming_folder(folder: str) -> bool:
    words = re.findall(r"[^\W\d_]+", (folder or "").lower())
    return not any(word in _NOT_INCOMING_WORDS for word in words)


# ── the choice ───────────────────────────────────────────────────────

def _load(rs) -> Dict[str, Dict[str, Any]]:
    try:
        data = json.loads(rs.kv_get(KV_KEY, "") or "{}")
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def modes(rs=None) -> Dict[int, str]:
    """{account_id: mode} for the accounts that are not off."""
    rs = rs or _rules().store()
    out = {}
    for key, entry in _load(rs).items():
        mode = (entry or {}).get("mode")
        if mode in ("all", "replied") and str(key).isdigit():
            out[int(key)] = mode
    return out


def set_mode(account_id: int, mode: str, rs=None, st=None,
             now: Optional[float] = None) -> str:
    """Choose what the watcher notifies for an account. Switching an
    account on marks this moment: only mail that arrives after it counts,
    never what is already in the mailbox. Changing between "all" and
    "replied" keeps the mark."""
    if mode not in MODES:
        raise ValueError(f"unknown mode: {mode}")
    rs = rs or _rules().store()
    key = str(int(account_id))
    with _choice_lock:
        data = _load(rs)
        if mode == "off":
            if key not in data:
                return mode
            data.pop(key, None)
            rs.kv_set(KV_KEY, json.dumps(data))
            return mode
        entry = data.get(key) if isinstance(data.get(key), dict) else None
        if not entry or entry.get("mode") not in ("all", "replied"):
            st = st or _archive().store()
            entry = {"since": float(now if now is not None else time.time())}
            # Ids only grow: raising the cursor to the newest mail leaves
            # behind everything already in the mailbox.
            rs.kv_raise(CURSOR_PREFIX + key, st.last_id())
        entry.pop("cursor", None)
        entry["mode"] = mode
        data[key] = entry
        rs.kv_set(KV_KEY, json.dumps(data))
    return mode


def _cursor(rs, key: str, entry: Dict[str, Any]) -> int:
    """Where the watcher is for this account. A choice saved before the
    cursor had a key of its own carries it inside."""
    try:
        own = int(rs.kv_get(CURSOR_PREFIX + key, "") or 0)
    except ValueError:
        own = 0
    try:
        carried = int(entry.get("cursor") or 0)
    except (TypeError, ValueError):
        carried = 0
    return max(own, carried)


def _rules():
    from gigamail.core import rules
    return rules


def _archive():
    from gigamail.core import archivio
    return archivio


# ── what arrived ─────────────────────────────────────────────────────

def _own_addresses(account: Optional[Dict[str, Any]]) -> set:
    data = (account or {}).get("data") or {}
    own = {str((account or {}).get("email") or "").strip().lower(),
           str(data.get("username") or "").strip().lower()}
    own.discard("")
    return own


def _spam(account_id: int, row: Dict[str, Any], filters) -> bool:
    if not filters:
        return False
    from gigamail.core import spam_filters
    message = {"id": row.get("provider_id"), "subject": row.get("subject") or "",
               "from": {"emailAddress": {"address": row.get("from_addr") or "",
                                         "name": row.get("from_name") or ""}},
               "bodyPreview": (row.get("body_text") or "")[:2000],
               "body": {"content": row.get("body_text") or ""}}
    try:
        return spam_filters.matching(message, filters) is not None
    except Exception:
        return False


def collect(rs=None, st=None, accounts=None) -> List[Dict[str, Any]]:
    """The mails to notify now, oldest first, and the cursors moved past
    everything looked at: a mail is considered once, whatever the answer.
    The choice is only read here, never written.

    Each item: account_id, account_name, sender, subject, provider_id,
    folder, source."""
    rs = rs or _rules().store()
    st = st or _archive().store()
    if accounts is None:
        from gigamail.core import accounts as core_accounts
        accounts = core_accounts
    data = _load(rs)
    found: List[Dict[str, Any]] = []
    for key, entry in list(data.items()):
        mode = (entry or {}).get("mode")
        if mode not in ("all", "replied") or not str(key).isdigit():
            continue
        account_id = int(key)
        account = accounts.get_account_by_id(account_id)
        if not account:
            continue                 # the account was deleted
        since = float(entry.get("since") or 0)
        rows = st.arrived_after(account_id, _cursor(rs, key, entry), top=BATCH)
        if not rows:
            continue
        rs.kv_raise(CURSOR_PREFIX + key, max(int(r["id"]) for r in rows))
        own = _own_addresses(account)
        try:
            from gigamail.core import spam_filters
            filters = spam_filters.list_all(account_id)
        except Exception:
            filters = []
        for row in rows:
            sender = str(row.get("from_addr") or "").strip().lower()
            if float(row.get("date_ts") or 0) < since - DATE_SLACK_SECONDS:
                continue                    # already there, or imported from the past
            if not _incoming_folder(row.get("folder") or ""):
                continue
            if not sender or sender in own:
                continue
            if _spam(account_id, row, filters):
                continue
            # An IMAP number is the mail's only inside its folder.
            in_folder = (row.get("folder") or "") if row.get("source") == "imap" else ""
            if rs.has_request_for(account_id, str(row.get("provider_id") or ""),
                                  folder=in_folder):
                continue                    # a rule's request says it already
            if mode == "replied" and not (
                    st.wrote_to(account_id, own, sender) or rs.ever_replied_to(sender, account_id)):
                continue
            found.append({
                "account_id": account_id,
                "account_name": account.get("name") or account.get("email") or str(account_id),
                "sender": (row.get("from_name") or "").strip() or sender,
                "sender_addr": sender,
                "sender_name": (row.get("from_name") or "").strip(),
                "subject": (row.get("subject") or "").strip(),
                "provider_id": str(row.get("provider_id") or ""),
                "folder": row.get("folder") or "",
                "source": row.get("source") or "",
            })
    return found


# ── telling the user ─────────────────────────────────────────────────

def mail_url(item: Dict[str, Any]) -> str:
    """The link that opens this mail in the console (console/open_url.js).
    A Microsoft mail is found by its id alone; an IMAP one needs its
    folder too."""
    url = f"gigamail://mail/{int(item['account_id'])}/{quote(item['provider_id'], safe='')}"
    if item.get("source") == "imap" and item.get("folder"):
        url += f"?folder={quote(item['folder'], safe='')}"
    return url


def _line(item: Dict[str, Any]) -> str:
    subject = item["subject"] or ("(senza oggetto)" if _it() else "(no subject)")
    return f"{item['sender']} — {subject}"


def _it() -> bool:
    from gigamail import policy
    return policy.user_lang() == "it"


def reply_key(item: Dict[str, Any], rs=None, register=None,
              now: Optional[float] = None) -> str:
    """The key of the Reply button for this mail, or "" when it cannot be
    made. Old keys given out here are dropped on the way."""
    try:
        rs = rs or _rules().store()
        if register is None:
            from gigamail.watcher import tg_risposte
            register = tg_risposte.register_context
            prefix = tg_risposte._KV_CTX
        else:
            prefix = "tg_ctx_"
        key = register(
            int(item["account_id"]),
            {"id": item["provider_id"], "subject": item.get("subject") or "",
             "from": {"emailAddress": {"address": item.get("sender_addr") or "",
                                       "name": item.get("sender_name") or ""}}},
            folder=(item.get("folder") or "INBOX") if item.get("source") == "imap" else "INBOX",
            # Microsoft: read by its id alone, but the folder it is in
            # decides who goes in copy of the reply.
            where="" if item.get("source") == "imap" else (item.get("folder") or ""))
        now = float(now if now is not None else time.time())
        try:
            listed = json.loads(rs.kv_get(REPLY_KEYS, "") or "[]")
        except ValueError:
            listed = []
        kept = []
        for entry in listed if isinstance(listed, list) else []:
            try:
                old_key, at = str(entry[0]), float(entry[1])
            except (TypeError, ValueError, IndexError):
                continue
            if at < now - REPLY_KEY_SECONDS:
                rs.kv_delete(prefix + old_key)
            else:
                kept.append([old_key, at])
        kept.append([key, now])
        rs.kv_set(REPLY_KEYS, json.dumps(kept))
        return key
    except Exception:
        return ""


def notify(items: List[Dict[str, Any]], notifier=None, rs=None, register=None) -> int:
    """Show the notifications for these mails. Returns how many were shown."""
    if not items:
        return 0
    if notifier is None:
        from gigamail.core import desktop_notify
        notifier = desktop_notify.notify
    it = _it()
    open_label = "Apri" if it else "Open"
    reply_label = "Rispondi" if it else "Reply"
    if len(items) <= SINGLE_LIMIT:
        shown = 0
        for item in items:
            subject = item["subject"] or ("(senza oggetto)" if it else "(no subject)")
            actions = [(open_label, mail_url(item))]
            key = reply_key(item, rs=rs, register=register) if item.get("sender_addr") else ""
            if key:
                actions.insert(0, (reply_label, f"gigamail://reply/{key}"))
            notifier(f"GigaMail — {item['account_name']}", f"{item['sender']}\n{subject}",
                     actions=actions, sticky=False)
            shown += 1
        return shown
    head = (f"{len(items)} nuove mail" if it else f"{len(items)} new mails")
    more = len(items) - SINGLE_LIMIT
    tail = (f"\n… e altre {more}" if it else f"\n… and {more} more")
    body = head + "".join(f"\n{_line(i)}" for i in items[-SINGLE_LIMIT:][::-1]) + tail
    notifier("GigaMail", body,
             actions=[("Apri GigaMail" if it else "Open GigaMail", mail_url(items[-1]))],
             sticky=False)
    return 1


def toast_tag(url: str) -> str:
    """The tag of a mail notification, so that Windows keeps one toast per
    mail instead of stacking them, and a repeated one replaces itself."""
    return "mail_" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]


def run(notifier=None) -> int:
    """One round: what arrived, notified. For the watcher's tick."""
    return notify(collect(), notifier=notifier)
