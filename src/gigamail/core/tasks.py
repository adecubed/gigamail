# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""Today's board: the user's to-dos, with or without a mail behind them.

One store for every way a card is written: the console's quick field, the
morning popup, Telegram, the agent (MCP), the "Add to today" button on a
mail. All of them pass free text to `add_from_text`, which reads the day,
the time and the priority out of it; the user corrects the card after.

Cards come in two kinds:
- "todo": anything the user has to do, mail or not;
- "reply": a mail still waiting for an answer. These are written by
  GigaMail itself (`sync_reply_cards`) from rule drafts that expired
  without a decision or were rejected, and close themselves when a reply
  to that mail goes out (`reply_sent`, hooked in mail_router).

A card GigaMail writes on its own when nobody asked for it (a rejected
draft) is `proposed`: it shows on the board with Keep / Discard and is
left out of the reminders until the user keeps it.

The reminders are computed here (`reminder_tick`) and shown by the
console; Telegram gets the same text when the user turned it on. Nothing
here sends mail or acts for the user: the agent can propose or prepare,
and whatever it prepares goes through the usual approval.

The store is created by the first card, or when the user opens the board
(`touch`); until then every read, the reminders and `reply_sent` answer
without creating it, so a user who never used the board gets no database
and no morning popup.
"""
import re
import sqlite3
import time
from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional

from .data_paths import db_path

STATUSES = ("todo", "doing", "done")
KINDS = ("todo", "reply")
SOURCES = ("user", "agent", "mail", "telegram", "gigamail", "followup")
MAX_TITLE = 200
MAX_NOTES = 2000

# Settings, with their defaults. Times are "HH:MM", local time.
DEFAULT_SETTINGS: Dict[str, Any] = {
    "enabled": True,          # morning popup and reminders
    "morning_time": "09:00",  # the "good morning" popup
    "evening_time": "19:00",  # no periodic reminder after this
    "interval_minutes": 120,  # 0 = no periodic reminder
    "telegram": False,        # the same reminders on Telegram too
    "initiative": "propose",  # "remind": only remind; "propose": also offer the agent's help
    "background": True,       # with the console closed, the watcher sends the reminders
    "followups": True,        # a "follow up in N hours" on a sent mail becomes a card
}
INITIATIVES = ("remind", "propose")
# A card with a time is announced this many minutes before.
DUE_NOTICE_MINUTES = 15
# The console asks for the reminders every minute: silent for longer than
# this, it is closed, and the reminders are the watcher's to send.
CONSOLE_SILENT_SECONDS = 180
# How far back the rule drafts are read to write "reply" cards.
REPLY_LOOKBACK_SECONDS = 3 * 86400

_DB_OVERRIDE: Optional[str] = None  # tests


def db_file() -> str:
    return _DB_OVERRIDE or str(db_path(".tasks.db"))


def exists() -> bool:
    """Whether the board was ever used. Reading never creates it: the
    console asks every minute, and a user who never opened the board gets
    no database and no morning popup."""
    import os
    return os.path.exists(db_file())


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(db_file(), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT NOT NULL,
            notes       TEXT NOT NULL DEFAULT '',
            status      TEXT NOT NULL DEFAULT 'todo',
            kind        TEXT NOT NULL DEFAULT 'todo',
            source      TEXT NOT NULL DEFAULT 'user',
            due_date    TEXT,
            due_time    TEXT,
            priority    INTEGER NOT NULL DEFAULT 0,
            proposed    INTEGER NOT NULL DEFAULT 0,
            dismissed   INTEGER NOT NULL DEFAULT 0,
            account_id  INTEGER,
            message_id  TEXT,
            mail_from   TEXT,
            mail_subject TEXT,
            position    REAL NOT NULL DEFAULT 0,
            notified_at REAL,
            created_at  REAL NOT NULL,
            updated_at  REAL NOT NULL,
            done_at     REAL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS ix_tasks_mail ON tasks (account_id, message_id)")
    conn.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
    return conn


def _row(r: sqlite3.Row) -> Dict[str, Any]:
    d = dict(r)
    d["priority"] = int(d["priority"] or 0)
    d["proposed"] = bool(d["proposed"])
    d.pop("dismissed", None)
    return d


# ---------------------------------------------------------------- free text

_IT_DAYS = ["lunedi", "martedi", "mercoledi", "giovedi", "venerdi", "sabato", "domenica"]
_EN_DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_LEAD = r"(?:\b(?:entro|per|di|il|on|by|this|next|questo|questa|prossimo|prossima)\s+)?"
# "12.50 euro" is a price and "1/2 kg" a quantity: a number followed by a
# currency or a unit is neither a time nor a date, and stays in the title.
_NOT_A_QUANTITY = r"(?!\s*(?:[€$%]|(?:euro|eur|usd|kg|hg|km|cm|mm|ml|gb|mb)\b))"


def _fold(s: str) -> str:
    """Lower case without the accents Italian puts on weekdays."""
    return (s.lower().replace("ì", "i").replace("í", "i").replace("è", "e")
            .replace("é", "e").replace("à", "a").replace("ò", "o").replace("ù", "u"))


def _clean_title(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip(" ,.;:-—")
    # a connector left dangling at the end ("call the plumber by")
    text = re.sub(r"\s+(?:entro|per|alle|ore|il|di|at|by|on)$", "", text, flags=re.I)
    return text.strip(" ,.;:-—")


def parse_text(text: str, today: Optional[date] = None) -> Dict[str, Any]:
    """Read a card out of free text, Italian or English: the day ("oggi",
    "domani", "venerdì", "tomorrow", "friday", "12/3"), the time ("alle
    10", "ore 15:30", "at 3pm", "10:30") and the priority ("urgente",
    "urgent", a leading or trailing "!"). What is read is taken out of
    the title. No date means today: this is the board of the day.

    Deliberately small and predictable: the user sees the result on the
    card and corrects it there, and the agent can pass the fields itself.
    """
    today = today or date.today()
    raw = str(text or "").strip()
    work = raw
    folded = _fold(work)
    due: Optional[date] = None
    due_time: Optional[str] = None
    priority = 0

    def cut(m: re.Match) -> None:
        nonlocal work, folded
        work = work[:m.start()] + " " + work[m.end():]
        folded = folded[:m.start()] + " " + folded[m.end():]

    # priority
    m = re.search(r"(^\s*!+\s*|\s*!+\s*$|\b(?:urgente|urgent)\b)", folded)
    if m:
        priority = 1
        cut(m)

    # relative days (longest first: "dopodomani" contains "domani")
    for words, delta in ((("dopodomani", "day after tomorrow"), 2),
                         (("domani", "tomorrow"), 1),
                         (("oggi", "today", "stasera", "tonight"), 0)):
        m = re.search(_LEAD + r"\b(?:" + "|".join(words) + r")\b", folded)
        if m:
            due = today + timedelta(days=delta)
            cut(m)
            break

    # weekdays: the next one, today included
    if due is None:
        for names in (_IT_DAYS, _EN_DAYS):
            m = re.search(_LEAD + r"\b(" + "|".join(names) + r")\b", folded)
            if m:
                wd = names.index(m.group(1))
                due = today + timedelta(days=(wd - today.weekday()) % 7)
                cut(m)
                break

    # a date: 12/3, 12/03/2027, 12-3
    if due is None:
        m = re.search(_LEAD + r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b" + _NOT_A_QUANTITY, folded)
        if m:
            d, mo = int(m.group(1)), int(m.group(2))
            y = int(m.group(3)) if m.group(3) else today.year
            if y < 100:
                y += 2000
            try:
                due = date(y, mo, d)
                if not m.group(3) and due < today:
                    due = date(y + 1, mo, d)
                cut(m)
            except ValueError:
                due = None

    # time: "alle 10", "ore 15:30", "at 3pm", "10:30", "10.30". The bare
    # form with a dot is also how prices and versions are written, so it
    # is a time only when nothing around it says otherwise.
    m = (re.search(r"\b(?:alle|ore|at)\s+(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?\b", folded)
         or re.search(r"\b(\d{1,2}):(\d{2})\s*(am|pm)?\b", folded)
         or re.search(r"(?<![€$])(?<!versione )(?<!version )\b(\d{1,2})\.(\d{2})\b"
                      + _NOT_A_QUANTITY + r"\s*(am|pm)?\b", folded)
         or re.search(r"\b(\d{1,2})\s*(am|pm)\b()", folded))
    if m:
        groups = m.groups()
        h = int(groups[0])
        mi = int(groups[1]) if len(groups) > 1 and groups[1] and groups[1].isdigit() else 0
        ampm = next((g for g in groups[1:] if g in ("am", "pm")), None)
        if ampm == "pm" and h < 12:
            h += 12
        if ampm == "am" and h == 12:
            h = 0
        if 0 <= h <= 23 and 0 <= mi <= 59:
            due_time = f"{h:02d}:{mi:02d}"
            cut(m)

    title = _clean_title(work) or _clean_title(raw)
    return {"title": title[:MAX_TITLE], "due_date": (due or today).isoformat(),
            "due_time": due_time, "priority": priority}


# ---------------------------------------------------------------- cards

def _valid_date(value: Optional[str]) -> Optional[str]:
    if value in (None, ""):
        return None
    return date.fromisoformat(str(value)).isoformat()


def _valid_time(value: Optional[str]) -> Optional[str]:
    if value in (None, ""):
        return None
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", str(value).strip())
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        raise ValueError(f"time must be HH:MM, not {value!r}")
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def _clean_text(value: Any, limit: int, lines: bool = False) -> str:
    # Plain text: no control characters reach a notification, and a title
    # is one line (notes may keep their line breaks).
    s = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]" if lines else r"[\x00-\x1f\x7f]", " ", str(value or ""))
    if not lines:
        s = re.sub(r"\s+", " ", s)
    return s.strip()[:limit]


def add(title: str, *, notes: str = "", due_date: Optional[str] = None,
        due_time: Optional[str] = None, priority: int = 0, kind: str = "todo",
        source: str = "user", proposed: bool = False,
        account_id: Optional[int] = None, message_id: Optional[str] = None,
        mail_from: Optional[str] = None, mail_subject: Optional[str] = None) -> Dict[str, Any]:
    title = _clean_text(title, MAX_TITLE)
    if not title:
        raise ValueError("a card needs a title")
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    if source not in SOURCES:
        raise ValueError(f"source must be one of {SOURCES}")
    now = time.time()
    with _conn() as conn:
        if kind == "reply" and account_id is not None and message_id:
            # One open card per mail: a second "Add to today" on the same
            # mail gives back the card that is already there.
            open_card = conn.execute(
                "SELECT id FROM tasks WHERE account_id=? AND message_id=? AND kind='reply'"
                " AND status != 'done' AND dismissed=0",
                (int(account_id), str(message_id))).fetchone()
            if open_card:
                return _row(conn.execute("SELECT * FROM tasks WHERE id=?",
                                         (open_card["id"],)).fetchone())
        top = conn.execute("SELECT MIN(position) FROM tasks WHERE status='todo'").fetchone()[0]
        cur = conn.execute(
            "INSERT INTO tasks (title, notes, kind, source, due_date, due_time, priority,"
            " proposed, account_id, message_id, mail_from, mail_subject, position,"
            " created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (title, _clean_text(notes, MAX_NOTES, lines=True), kind, source,
             _valid_date(due_date) or date.today().isoformat(), _valid_time(due_time),
             1 if priority else 0, 1 if proposed else 0,
             int(account_id) if account_id is not None else None,
             str(message_id) if message_id else None,
             _clean_text(mail_from, 320) or None, _clean_text(mail_subject, 300) or None,
             (top if top is not None else 0) - 1, now, now))
        new_id = cur.lastrowid
    return get(new_id)


def add_from_text(text: str, *, source: str = "user", today: Optional[date] = None,
                  **extra: Any) -> Dict[str, Any]:
    """The one entry point for free text, wherever it was typed."""
    parsed = parse_text(text, today)
    return add(parsed["title"], due_date=parsed["due_date"], due_time=parsed["due_time"],
               priority=parsed["priority"], source=source, **extra)


def add_followup(subject: str, to_addr: str, deadline: float) -> Optional[Dict[str, Any]]:
    """A "follow up in N hours" set on a mail being sent, as a card due at
    that time (so it is announced like any card with a time, and can be
    closed). None when follow-ups do not go on the board: the user turned
    that off, or never used the board, and the console keeps them as before.
    Never creates the store."""
    if not exists() or not settings()["followups"]:
        return None
    from gigamail import policy
    subject = _clean_text(subject, 300) or (
        "(senza oggetto)" if policy.user_lang() == "it" else "(no subject)")
    to_addr = _clean_text(to_addr, 320)
    when = datetime.fromtimestamp(float(deadline))
    return add(f"Follow-up: {subject}" + (f" \u2192 {to_addr}" if to_addr else ""),
               due_date=when.date().isoformat(), due_time=when.strftime("%H:%M"),
               source="followup")


def touch() -> None:
    """Create the store: the user opened the board."""
    _conn().close()


def get(task_id: int) -> Optional[Dict[str, Any]]:
    if not exists():
        return None
    with _conn() as conn:
        r = conn.execute("SELECT * FROM tasks WHERE id=? AND dismissed=0",
                         (int(task_id),)).fetchone()
    return _row(r) if r else None


def list_tasks(include_done_since: Optional[float] = None) -> List[Dict[str, Any]]:
    """Every open card (any date: the board puts the later ones apart),
    and the cards closed since `include_done_since` (default: today)."""
    if not exists():
        return []
    if include_done_since is None:
        include_done_since = datetime.combine(date.today(), datetime.min.time()).timestamp()
    with _conn() as conn:
        rows = conn.execute(
            "SELECT * FROM tasks WHERE dismissed=0 AND (status != 'done' OR done_at >= ?)"
            " ORDER BY status, position, id", (include_done_since,)).fetchall()
    return [_row(r) for r in rows]


_EDITABLE = {"title", "notes", "due_date", "due_time", "priority", "status", "position"}


def update(task_id: int, **changes: Any) -> Dict[str, Any]:
    current = get(task_id)
    if not current:
        raise KeyError(f"card {task_id} does not exist")
    sets: Dict[str, Any] = {}
    for key, value in changes.items():
        if key not in _EDITABLE or value is None and key not in ("due_time",):
            continue
        if key == "title":
            value = _clean_text(value, MAX_TITLE)
            if not value:
                raise ValueError("a card needs a title")
        elif key == "notes":
            value = _clean_text(value, MAX_NOTES, lines=True)
        elif key == "due_date":
            value = _valid_date(value) or current["due_date"]
        elif key == "due_time":
            value = _valid_time(value)
        elif key == "priority":
            value = 1 if value else 0
        elif key == "position":
            value = float(value)
        elif key == "status":
            if value not in STATUSES:
                raise ValueError(f"status must be one of {STATUSES}")
        sets[key] = value
    if "status" in sets and sets["status"] != current["status"]:
        sets["done_at"] = time.time() if sets["status"] == "done" else None
    if any(k in sets and sets[k] != current[k] for k in ("due_date", "due_time")):
        sets["notified_at"] = None  # a new time is announced again
    if not sets:
        return current
    sets["updated_at"] = time.time()
    cols = ", ".join(f"{k}=?" for k in sets)
    with _conn() as conn:
        conn.execute(f"UPDATE tasks SET {cols} WHERE id=?", (*sets.values(), int(task_id)))
    return get(task_id)


def confirm(task_id: int) -> Dict[str, Any]:
    """Keep a card GigaMail proposed: from now on it is reminded too."""
    if not get(task_id):
        raise KeyError(f"card {task_id} does not exist")
    with _conn() as conn:
        conn.execute("UPDATE tasks SET proposed=0, updated_at=? WHERE id=?",
                     (time.time(), int(task_id)))
    return get(task_id)


def delete(task_id: int) -> bool:
    """Remove a card. A mail card is only hidden, so that GigaMail does
    not write it again from the same draft."""
    if not exists():
        return False
    with _conn() as conn:
        return conn.execute("UPDATE tasks SET dismissed=1, updated_at=? WHERE id=? AND dismissed=0",
                            (time.time(), int(task_id))).rowcount > 0


# ---------------------------------------------------------------- mail cards

def _has_mail_card(conn: sqlite3.Connection, account_id: int, message_id: str) -> bool:
    return conn.execute("SELECT 1 FROM tasks WHERE account_id=? AND message_id=? AND kind='reply'",
                        (int(account_id), str(message_id))).fetchone() is not None


_NO_SUBJECT = ("(no subject)", "(senza oggetto)")


def _person(value: Any) -> str:
    """One address out of what a preview holds: a string, a provider's
    {"emailAddress": {...}}, or a list of either."""
    if isinstance(value, (list, tuple)):
        value = value[0] if value else ""
    if isinstance(value, dict):
        inner = value.get("emailAddress") if isinstance(value.get("emailAddress"), dict) else value
        value = inner.get("address") or inner.get("email") or inner.get("name") or ""
    return _clean_text(value, 320)


def _mail_named(account_id: int, message_id: str, folder: str,
                preview: Dict[str, Any]) -> tuple:
    """(subject, correspondent) of the mail a draft answered, for its card.

    A draft written by the agent or by a rule says which mail it answers
    (`replying_to`). One written in the console's reply window carries the
    preview of a send instead: its own subject and whom it goes to, which
    name the mail just as well. Before, such a card was "(no subject)" and
    nobody could tell which mail it was about. Last, the archive's copy of
    the mail, with no call to the mail server."""
    to = preview.get("replying_to")
    to = to if isinstance(to, dict) else {}
    subject = _clean_text(to.get("subject"), 300) or _clean_text(preview.get("subject"), 300)
    sender = _person(to.get("from")) or _person(preview.get("to"))
    if not (subject and sender):
        try:
            from . import archivio
            row = archivio.store().riga(int(account_id), str(message_id), folder) or {}
        except Exception:
            row = {}
        subject = subject or _clean_text(row.get("subject"), 300)
        sender = sender or _clean_text(row.get("from_addr"), 320)
    return subject, sender


def _name_card(conn: sqlite3.Connection, account_id: int, message_id: str,
               subject: str, sender: str) -> None:
    """Give a name to a reply card written without one. Only a card still
    as GigaMail wrote it: one the user renamed is theirs. `updated_at` is
    left alone, it says when the user last touched the card."""
    marks = ",".join("?" * len(_NO_SUBJECT))
    conn.execute(
        "UPDATE tasks SET title=?, mail_subject=?, mail_from=? WHERE account_id=?"
        " AND message_id=? AND kind='reply' AND mail_subject IS NULL"
        f" AND mail_from IS NULL AND title IN ({marks})",
        ((subject or sender)[:MAX_TITLE], subject or None, sender or None,
         int(account_id), str(message_id), *_NO_SUBJECT))


def reply_sent(account_id: Any, message_ids: Iterable[Any]) -> int:
    """A reply to these mails went out: their cards are done. Called from
    mail_router for every reply, whoever sent it. Never creates the store."""
    ids = [str(m) for m in message_ids if m]
    if account_id is None or not ids or not exists():
        return 0
    now = time.time()
    marks = ",".join("?" * len(ids))
    with _conn() as conn:
        return conn.execute(
            f"UPDATE tasks SET status='done', done_at=?, updated_at=? WHERE account_id=?"
            f" AND message_id IN ({marks}) AND status != 'done' AND dismissed=0",
            (now, now, int(account_id), *ids)).rowcount


def sync_reply_cards(now: Optional[float] = None) -> int:
    """Write a "reply" card for every mail a rule drafted an answer to that
    never left: the draft expired without a decision (a card to do), or the
    user rejected it (a proposed card: the rejection may mean "no answer at
    all", so the user decides). A mail already answered, or with a card
    already (even a removed one), gets nothing. Returns the cards written."""
    from gigamail import policy
    now = now or time.time()
    if not exists():
        return 0
    try:
        decided = policy.store().list_decided(now - REPLY_LOOKBACK_SECONDS, limit=200)
        pending = policy.store().list_pending()
    except Exception:
        return 0
    answered = set()
    sent: Dict[tuple, float] = {}  # mail -> when its reply was approved
    candidates = []
    for rec in decided + pending:
        if rec.get("tool") != "reply_mail":
            continue
        args = rec.get("args") or {}
        aid, mid = args.get("account_id"), args.get("message_id")
        if aid is None or not mid:
            continue
        key = (int(aid), str(mid))
        status = rec.get("status")
        outcome = rec.get("execution_outcome")
        if status == policy.EXECUTED and outcome in ("failed", "interrupted"):
            # Approved, but the reply did not leave: the mail is still to
            # answer (unless another draft for it went out, see below).
            candidates.append((key, False, rec.get("preview") or {}, str(args.get("folder") or "")))
        elif status == policy.EXECUTED:
            # "executed" means consumed, not delivered: the row gets that
            # status before the provider is called, and the outcome after.
            # With no outcome yet the send is still going: no new card, and
            # no card closed until the provider says it went out.
            answered.add(key)
            if outcome == "ok":
                when = float(rec.get("decided_at") or rec.get("created_at") or 0)
                sent[key] = max(sent.get(key, 0.0), when)
        elif status == policy.APPROVED or (
                status == policy.PENDING and rec.get("expires_at", 0) > now):
            answered.add(key)  # about to be sent, or still waiting for the user
        elif status == policy.REJECTED or status == policy.PENDING:
            candidates.append((key, status == policy.REJECTED, rec.get("preview") or {},
                               str(args.get("folder") or "")))
    written = 0
    due = date.fromtimestamp(now).isoformat()
    with _conn() as conn:
        seen = set()
        for key, rejected, preview, folder in candidates:
            if key in answered or key in seen:
                continue
            subject, sender = _mail_named(key[0], key[1], folder, preview)
            if _has_mail_card(conn, *key):
                if subject or sender:
                    _name_card(conn, key[0], key[1], subject, sender)
                continue
            seen.add(key)
            title = subject or sender or _NO_SUBJECT[0]
            t = time.time()
            conn.execute(
                "INSERT INTO tasks (title, kind, source, due_date, proposed, account_id,"
                " message_id, mail_from, mail_subject, position, created_at, updated_at)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (title[:MAX_TITLE], "reply", "gigamail", due,
                 1 if rejected else 0, key[0], key[1], sender or None, subject or None,
                 0, t, t))
            written += 1
        # A draft sent to an address read from the mail body (a site form) is
        # not a reply in the provider's sense, and mail_router cannot match it:
        # its card closes here, when the approval says it went out. Only a
        # card untouched since that approval: one the user reopened, or added
        # to a mail already answered, is theirs and stays as they left it.
        t = time.time()
        for (aid, mid), when in sent.items():
            conn.execute(
                "UPDATE tasks SET status='done', done_at=?, updated_at=? WHERE account_id=?"
                " AND message_id=? AND status != 'done' AND dismissed=0 AND updated_at <= ?",
                (t, t, aid, mid, when))
    return written


# ---------------------------------------------------------------- settings

def settings() -> Dict[str, Any]:
    out = dict(DEFAULT_SETTINGS)
    if not exists():
        return out
    with _conn() as conn:
        for r in conn.execute("SELECT key, value FROM settings"):
            if r["key"] in out:
                default = DEFAULT_SETTINGS[r["key"]]
                v = r["value"]
                out[r["key"]] = (v == "1" if isinstance(default, bool)
                                 else int(v) if isinstance(default, int) else v)
    return out


def save_settings(**changes: Any) -> Dict[str, Any]:
    clean: Dict[str, str] = {}
    for key, value in changes.items():
        if key not in DEFAULT_SETTINGS or value is None:
            continue
        default = DEFAULT_SETTINGS[key]
        if isinstance(default, bool):
            clean[key] = "1" if value else "0"
        elif isinstance(default, int):
            n = int(value)
            if n < 0 or n > 24 * 60:
                raise ValueError("interval_minutes must be between 0 and 1440")
            clean[key] = str(n)
        elif key in ("morning_time", "evening_time"):
            clean[key] = _valid_time(value) or default
        elif key == "initiative":
            if value not in INITIATIVES:
                raise ValueError(f"initiative must be one of {INITIATIVES}")
            clean[key] = value
    with _conn() as conn:
        for k, v in clean.items():
            conn.execute("INSERT INTO settings (key, value) VALUES (?,?)"
                         " ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, v))
    return settings()


def _state(conn: sqlite3.Connection, key: str) -> str:
    r = conn.execute("SELECT value FROM settings WHERE key=?", ("state_" + key,)).fetchone()
    return r["value"] if r else ""


def _set_state(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute("INSERT INTO settings (key, value) VALUES (?,?)"
                 " ON CONFLICT(key) DO UPDATE SET value=excluded.value", ("state_" + key, value))


# ---------------------------------------------------------------- reminders

def _hm(value: str) -> int:
    h, m = value.split(":")
    return int(h) * 60 + int(m)


def _urgency(task: Dict[str, Any], today: str) -> tuple:
    """Most urgent first: late, then important, then with a time, then oldest."""
    late = (task.get("due_date") or today) < today
    return (not late, not task["priority"], task.get("due_time") or "99:99", task["created_at"])


def today_open(now: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """The open cards of today and the late ones, kept (not proposed),
    most urgent first."""
    now = now or datetime.now()
    today = now.date().isoformat()
    cards = [t for t in list_tasks() if t["status"] != "done" and not t["proposed"]
             and (t.get("due_date") or today) <= today]
    return sorted(cards, key=lambda t: _urgency(t, today))


def console_seen(now: Optional[float] = None) -> None:
    """The console asked for the reminders: while it keeps asking, they are
    its own to show. Never creates the store."""
    if not exists():
        return
    with _conn() as conn:
        _set_state(conn, "console_seen", str(now or time.time()))


def reminder_tick(now: Optional[datetime] = None, background: bool = False) -> Dict[str, Any]:
    """What to show the user now, at most one thing per call (the console
    calls this every minute, and so does the watcher with
    `background=True`; the watcher gets something only while the console
    is closed and the user left "background" on):
    - "morning": once a day after the morning time, the day's cards and
      the mails to answer, with the question "anything to add?";
    - "due": a card whose time comes within DUE_NOTICE_MINUTES;
    - "reminder": every `interval_minutes` between morning and evening,
      the most urgent open cards.
    Returns {"kind": None} when there is nothing to say.

    The morning has two marks. The watcher's good morning is a
    notification, the console's is a window with the field to add more: a
    console opened later the same day still shows its window, with
    `announced` set so that Telegram is not told twice."""
    now = now or datetime.now()
    s = settings()
    nothing: Dict[str, Any] = {"kind": None, "initiative": s["initiative"]}
    if not exists() or not s["enabled"]:
        return nothing
    if background:
        if not s["background"]:
            return nothing
        with _conn() as conn:
            seen = float(_state(conn, "console_seen") or 0)
        if now.timestamp() - seen < CONSOLE_SILENT_SECONDS:
            return nothing
    sync_reply_cards(now.timestamp())
    minutes = now.hour * 60 + now.minute
    morning, evening = _hm(s["morning_time"]), _hm(s["evening_time"])
    today = now.date().isoformat()
    cards = today_open(now)
    todos = [t for t in cards if t["kind"] == "todo"]
    replies = [t for t in cards if t["kind"] == "reply"]
    out: Dict[str, Any] = {"initiative": s["initiative"], "telegram": s["telegram"]}
    with _conn() as conn:
        if morning <= minutes < max(evening, morning + 1) and _state(conn, "morning") != today:
            announced = _state(conn, "morning_bg") == today
            if not background:
                _set_state(conn, "morning", today)
                _set_state(conn, "reminder", str(now.timestamp()))
                return {**out, "kind": "morning", "tasks": todos, "replies": replies,
                        "announced": announced}
            if not announced:
                _set_state(conn, "morning_bg", today)
                _set_state(conn, "reminder", str(now.timestamp()))
                return {**out, "kind": "morning", "tasks": todos, "replies": replies}
        for t in todos:
            if not t.get("due_time") or t.get("notified_at") or t["due_date"] != today:
                continue
            delta = _hm(t["due_time"]) - minutes
            if 0 <= delta <= DUE_NOTICE_MINUTES:
                conn.execute("UPDATE tasks SET notified_at=? WHERE id=?",
                             (now.timestamp(), t["id"]))
                return {**out, "kind": "due", "tasks": [t], "replies": []}
        interval = int(s["interval_minutes"])
        last = float(_state(conn, "reminder") or 0)
        if (interval and morning <= minutes < evening and cards
                and now.timestamp() - last >= interval * 60):
            _set_state(conn, "reminder", str(now.timestamp()))
            return {**out, "kind": "reminder", "tasks": todos[:3], "replies": replies[:3],
                    "open": len(todos), "to_answer": len(replies)}
    return nothing


def reminder_text(tick: Dict[str, Any], lang: str, hint: bool = True) -> str:
    """The reminder as plain text, for Telegram and for the watcher's
    notification (the console draws its own). `hint`: the line on how to
    add a card from Telegram."""
    it = lang == "it"
    kind = tick.get("kind")
    if not kind:
        return ""

    def line(t: Dict[str, Any]) -> str:
        when = f"{t['due_time']} " if t.get("due_time") else ""
        return f"• {when}{t['title']}" + (" ❗" if t.get("priority") else "")

    tasks, replies = tick.get("tasks") or [], tick.get("replies") or []
    parts: List[str] = []
    if kind == "morning":
        parts.append("☀️ Buongiorno! Oggi hai da fare:" if it else "☀️ Good morning! Today you have:")
        parts += [line(t) for t in tasks] or ["—"]
        if replies:
            parts.append(f"✉️ Mail a cui rispondere: {len(replies)}" if it
                         else f"✉️ Mails to answer: {len(replies)}")
        if hint:
            parts.append("Per aggiungere: /todo chiamare Mario domani alle 10" if it
                         else "To add one: /todo call Mario tomorrow at 10")
    elif kind == "due":
        t = tasks[0]
        parts.append(f"⏰ Alle {t['due_time']}: {t['title']}" if it
                     else f"⏰ At {t['due_time']}: {t['title']}")
    else:
        parts.append("📋 Ancora da fare:" if it else "📋 Still to do:")
        parts += [line(t) for t in tasks]
        if replies:
            parts.append(f"✉️ Mail a cui rispondere: {tick.get('to_answer', len(replies))}" if it
                         else f"✉️ Mails to answer: {tick.get('to_answer', len(replies))}")
    return "\n".join(parts)


def send_to_telegram(tick: Dict[str, Any]) -> bool:
    """The same reminder on Telegram, when the user turned it on (and not
    a good morning the watcher already sent there)."""
    if not tick.get("kind") or not tick.get("telegram") or tick.get("announced"):
        return False
    from gigamail import policy
    from gigamail.core import telegram_channel
    tg = telegram_channel.channel()
    if not tg:
        return False
    try:
        return tg.send(reminder_text(tick, policy.user_lang()))
    except Exception:
        return False
