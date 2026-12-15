# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""The anonymous daily ping, and the message or survey that may answer it.

Downloads can be counted, use cannot: someone who uses GigaMail only from
Claude or Codex never opens the console, whose update check was the only
sign of life. So once a day, per install, GigaMail sends three things:

    {"id": "<random install id>", "version": "0.6.10", "os": "windows"}

Nothing else: no address, name, count or content. The id is a uuid4 made
on the first run and kept in the data folder; it says nothing about the
person or the PC. Whichever GigaMail process gets there first sends it
(console backend, MCP server, watcher): a file in the data folder and a
lock make it one ping a day.

It is on by default and can be switched off: the switch in the console
(Automations, Privacy) or GIGAMAIL_TELEMETRY=0, which wins. Off means
nothing is sent, not even "off".

The server may answer with a notice: a message, or a short survey. It is
shown to the person once and can be ignored. What the server sends is
plain text with length caps; it cannot run anything, change a setting or
open a link by itself (a link is https only and waits for a click). It
never reaches the agent: nothing here is read by the MCP tools.
"""
import json
import os
import re
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

TELEMETRY_URL = "https://ping.gigamail.ai"
TIMEOUT = 5
RETRY_AFTER = 3600          # a failed ping is not tried again before
CHECK_EVERY = 3600          # a process that stays up looks again
_STATE_NAME = "telemetry.json"
_LOCK_NAME = "telemetry.lock"
_LOCK_STALE = 60            # a lock left by a process that died

MAX_TITLE = 120
MAX_TEXT = 2000
MAX_LABEL = 300
MAX_OPTION = 120
MAX_LINK = 500
MAX_ANSWER = 500
MAX_QUESTIONS = 5
MAX_OPTIONS = 10
MAX_SEEN = 200

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
_OFF = ("0", "false", "no", "off")
_LANGS = ("it", "en")


def _debug(text: str) -> None:
    try:
        import logging
        logging.getLogger("gigamail.telemetry").debug(text)
    except Exception:
        pass


def base_url() -> str:
    return (os.environ.get("GIGAMAIL_TELEMETRY_URL") or TELEMETRY_URL).strip().rstrip("/")


def forced_off() -> bool:
    """GIGAMAIL_TELEMETRY=0: off whatever the switch says."""
    return os.environ.get("GIGAMAIL_TELEMETRY", "").strip().lower() in _OFF


# --- the file in the data folder -------------------------------------------

def _state_path() -> Path:
    from gigamail.core import data_paths
    return data_paths.app_root() / _STATE_NAME


def _read() -> Dict[str, Any]:
    try:
        data = json.loads(_state_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write(state: Dict[str, Any]) -> None:
    path = _state_path()
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


class _Lock:
    """One process at a time on telemetry.json. Taken by creating a file
    that must not exist; a file older than a minute was left by a process
    that died and is taken over."""

    def __init__(self, wait: float = 8.0):   # longer than a ping holds it
        self.wait = wait
        self.path = _state_path().with_name(_LOCK_NAME)
        self.held = False

    def __enter__(self) -> "_Lock":
        deadline = time.monotonic() + self.wait
        while True:
            try:
                fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                self.held = True
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > _LOCK_STALE:
                        self.path.unlink()
                        continue
                except OSError:
                    continue
            except OSError:
                return self
            if time.monotonic() >= deadline:
                return self
            time.sleep(0.05)

    def __exit__(self, *exc) -> None:
        if self.held:
            try:
                self.path.unlink()
            except OSError:
                pass


def _update(change) -> Dict[str, Any]:
    """Read, change and write the state under the lock. Without the lock
    (another process holds it past the wait) nothing is written."""
    with _Lock() as lock:
        state = _read()
        if not lock.held:
            return state
        change(state)
        _write(state)
        return state


# --- on / off, id ------------------------------------------------------------

def enabled() -> bool:
    if forced_off():
        return False
    return _read().get("enabled") is not False


def set_enabled(on: bool) -> bool:
    """The person's switch. The id stays: switching it back on does not
    make this install look like a new one."""
    _update(lambda s: s.__setitem__("enabled", bool(on)))
    return enabled()


def _valid_uuid4(value: Any) -> bool:
    try:
        return uuid.UUID(str(value)).version == 4 and str(uuid.UUID(str(value))) == str(value)
    except Exception:
        return False


def install_id() -> str:
    """The install's random id: made once, then always the same."""
    known = _read().get("id")
    if _valid_uuid4(known):
        return str(known)

    def make(state: Dict[str, Any]) -> None:
        if not _valid_uuid4(state.get("id")):   # another process may have made it
            state["id"] = str(uuid.uuid4())
    return str(_update(make).get("id") or "")


def os_name(platform: Optional[str] = None) -> str:
    platform = sys.platform if platform is None else platform
    if platform == "win32":
        return "windows"
    return "macos" if platform == "darwin" else "linux"


def _version() -> str:
    from gigamail import __version__
    return str(__version__)


def payload() -> Dict[str, str]:
    """Everything a ping carries."""
    return {"id": install_id(), "version": _version(), "os": os_name()}


# --- what the server may send back -----------------------------------------

def _plain(value: Any, limit: int) -> str:
    """Text as text: control characters out, cut to the cap. Tags are not
    stripped: the console shows it with textContent, where they are letters."""
    if not isinstance(value, str):
        return ""
    text = "".join(ch for ch in value if ch in "\n\t" or ord(ch) >= 32)
    return text.strip()[:limit]


def _localized(value: Any, limit: int) -> Dict[str, str]:
    """A text, or {"it": ..., "en": ...}: kept per language."""
    if isinstance(value, dict):
        out = {lang: _plain(value.get(lang), limit) for lang in _LANGS}
        return {lang: text for lang, text in out.items() if text}
    text = _plain(value, limit)
    return {"en": text} if text else {}


def _https(value: Any) -> str:
    link = _plain(value, MAX_LINK + 1)
    if len(link) > MAX_LINK or not re.match(r"^https://[^\s/?#]+\.[^\s/?#]+(?:[/?#]\S*)?$", link):
        return ""
    return link


def _clean_question(raw: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    qid, kind = raw.get("id"), raw.get("type")
    if not isinstance(qid, str) or not _ID_RE.match(qid) or kind not in ("choice", "multi", "text"):
        return None
    label = _localized(raw.get("label"), MAX_LABEL)
    if not label:
        return None
    question: Dict[str, Any] = {"id": qid, "type": kind, "label": label}
    if kind != "text":
        options: List[Dict[str, Any]] = []
        for opt in (raw.get("options") if isinstance(raw.get("options"), list) else [])[:MAX_OPTIONS]:
            # an option is its text (which is then the answer sent back), or
            # {"id", "label"} when the label comes in two languages
            if isinstance(opt, dict):
                oid = opt.get("id")
                text = _localized(opt.get("label"), MAX_OPTION)
                if not isinstance(oid, str) or not _ID_RE.match(oid) or not text:
                    continue
            else:
                text = _localized(opt, MAX_OPTION)
                if not text:
                    continue
                oid = text["en"]
            options.append({"id": oid, "label": text})
        if len(options) < 2 or len({o["id"] for o in options}) != len(options):
            return None
        question["options"] = options
    return question


def clean_notice(raw: Any) -> Optional[Dict[str, Any]]:
    """The notice as GigaMail keeps it, None when it is not one. Only the
    fields known here survive, each cut to its cap."""
    if not isinstance(raw, dict):
        return None
    nid, kind = raw.get("id"), raw.get("kind")
    if not isinstance(nid, str) or not _ID_RE.match(nid) or kind not in ("message", "survey"):
        return None
    title = _localized(raw.get("title"), MAX_TITLE)
    if not title:
        return None
    notice: Dict[str, Any] = {"id": nid, "kind": kind, "title": title}
    if kind == "message":
        text = _localized(raw.get("text"), MAX_TEXT)
        if not text:
            return None
        notice["text"] = text
        link = _https(raw.get("link"))
        if link:
            notice["link"] = link
        return notice
    notice["intro"] = _localized(raw.get("intro"), MAX_TEXT)
    seen_ids: set = set()
    questions = []
    for q in (raw.get("questions") if isinstance(raw.get("questions"), list) else [])[:MAX_QUESTIONS]:
        question = _clean_question(q)
        if question and question["id"] not in seen_ids:
            seen_ids.add(question["id"])
            questions.append(question)
    if not questions:
        return None
    notice["questions"] = questions
    return notice


def _pick(texts: Any, lang: str) -> str:
    texts = texts if isinstance(texts, dict) else {}
    return str(texts.get(lang) or texts.get("en") or next(iter(texts.values()), ""))


def _in_lang(notice: Dict[str, Any], lang: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {"id": notice["id"], "kind": notice["kind"],
                           "title": _pick(notice.get("title"), lang)}
    if notice["kind"] == "message":
        out["text"] = _pick(notice.get("text"), lang)
        if notice.get("link"):
            out["link"] = notice["link"]
        return out
    out["intro"] = _pick(notice.get("intro"), lang)
    out["questions"] = []
    for q in notice.get("questions") or []:
        item = {"id": q["id"], "type": q["type"], "label": _pick(q.get("label"), lang)}
        if q["type"] != "text":
            item["options"] = [{"id": o["id"], "label": _pick(o.get("label"), lang)}
                               for o in q.get("options") or []]
        out["questions"].append(item)
    return out


def _stored_notice(state: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    notice = clean_notice(state.get("notice"))   # the file is not trusted either
    if not notice or notice["id"] in (state.get("seen") or []):
        return None
    return notice


def pending_notice(lang: str = "en") -> Optional[Dict[str, Any]]:
    """The notice waiting to be shown, in the person's language; None when
    there is none, it was shown already, or the ping is off."""
    if not enabled():
        return None
    notice = _stored_notice(_read())
    return _in_lang(notice, lang if lang in _LANGS else "en") if notice else None


def mark_seen(notice_id: str) -> None:
    """Shown once: never again, answered or not."""
    def change(state: Dict[str, Any]) -> None:
        seen = [s for s in (state.get("seen") or []) if isinstance(s, str)]
        if notice_id not in seen:
            seen.append(notice_id)
        state["seen"] = seen[-MAX_SEEN:]
        if isinstance(state.get("notice"), dict) and state["notice"].get("id") == notice_id:
            state.pop("notice", None)
    if isinstance(notice_id, str) and _ID_RE.match(notice_id):
        _update(change)


def clean_answers(notice: Dict[str, Any], answers: Any) -> Dict[str, Any]:
    """Only answers to the survey's own questions, of the right shape."""
    out: Dict[str, Any] = {}
    if not isinstance(answers, dict):
        return out
    for q in notice.get("questions") or []:
        value = answers.get(q["id"])
        if q["type"] == "text":
            text = _plain(value, MAX_ANSWER)
            if text:
                out[q["id"]] = text
            continue
        allowed = [o["id"] for o in q.get("options") or []]
        if q["type"] == "choice":
            if isinstance(value, str) and value in allowed:
                out[q["id"]] = value
        elif isinstance(value, list):
            picked = [o for o in allowed if o in value]
            if picked:
                out[q["id"]] = picked
    return out


# --- the network -----------------------------------------------------------

def _post(path: str, body: Dict[str, Any]) -> tuple:
    """(status, parsed JSON or None). Raises on a network error."""
    import urllib.request
    req = urllib.request.Request(
        base_url() + path, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "GigaMail"},
        method="POST")
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw = r.read(64 * 1024) if r.status == 200 else b""
        try:
            data = json.loads(raw.decode("utf-8")) if raw else None
        except Exception:
            data = None
        return r.status, data


def send_answers(notice_id: str, answers: Any) -> bool:
    """The answers the person chose to send, with the install id. The
    notice is done either way."""
    sent = False
    try:
        notice = _stored_notice(_read())
        if enabled() and notice and notice["id"] == notice_id and notice["kind"] == "survey":
            cleaned = clean_answers(notice, answers)
            if cleaned:
                status, _ = _post("/answers", {"id": install_id(), "notice": notice_id,
                                               "answers": cleaned})
                sent = 200 <= status < 300
    except Exception as e:
        _debug(f"answers not sent: {e}")
    try:
        mark_seen(notice_id)
    except Exception:
        pass
    return sent


def _today(now: Optional[float] = None) -> str:
    return datetime.fromtimestamp(time.time() if now is None else now, timezone.utc).strftime("%Y-%m-%d")


def _console_running() -> bool:
    """The console is open (its bridge is in console.json): it shows the
    notice itself, in a window."""
    try:
        from gigamail.core import data_paths
        info = json.loads((data_paths.app_root() / "console.json").read_text(encoding="utf-8"))
        return bool(isinstance(info, dict) and info.get("port"))
    except Exception:
        return False


def _notify(notice: Dict[str, Any]) -> None:
    """With the console closed, a desktop notification whose button opens
    the notice. One per notice, ever."""
    from gigamail import policy
    from gigamail.core import desktop_notify
    it = policy.user_lang() == "it"
    if notice["kind"] == "survey":
        body = "GigaMail ha una domanda per te" if it else "GigaMail has a question for you"
    else:
        body = "GigaMail ha un messaggio per te" if it else "GigaMail has a message for you"
    desktop_notify.notify("GigaMail", body,
                          actions=[("Apri" if it else "Open", f"gigamail://notice/{notice['id']}")])


def maybe_ping(now: Optional[float] = None) -> bool:
    """Send today's ping if nobody has yet. True when this call sent it.
    Never raises: a ping must not break what called it."""
    try:
        return _maybe_ping(time.time() if now is None else now)
    except Exception as e:
        _debug(f"ping not sent: {e}")
        return False


def _maybe_ping(now: float) -> bool:
    if not enabled() or not base_url().startswith(("https://", "http://127.0.0.1", "http://localhost")):
        return False
    if not _VERSION_RE.match(_version()):
        return False        # a source checkout with no version: not an install
    today = _today(now)
    body = payload()        # makes the id, under its own lock
    # The lock is held while sending: a second process that starts in the
    # same seconds finds it taken and leaves the day to this one.
    with _Lock(wait=0) as lock:
        if not lock.held:
            return False
        state = _read()
        if state.get("last_ping") == today:
            return False
        if now - float(state.get("last_try") or 0) < RETRY_AFTER:
            return False
        state["last_try"] = now
        _write(state)
        status, data = _post("/ping", body)
        if not 200 <= status < 300:
            return False
        state["last_ping"] = today
        notice = clean_notice((data or {}).get("notice")) if isinstance(data, dict) else None
        if notice and notice["id"] not in (state.get("seen") or []):
            state["notice"] = notice
        _write(state)
    return True


def maybe_notify() -> bool:
    """With the console closed, tell the person once that a notice waits.
    Apart from the ping: the console's backend pings while the console is
    still starting, and a notification then would come with the window the
    console opens a moment later. Never raises."""
    try:
        if not enabled() or _console_running():
            return False
        notice = _stored_notice(_read())
        if not notice:
            return False
        claimed = []

        def claim(state: Dict[str, Any]) -> None:
            if state.get("notified") != notice["id"]:   # another process may have
                state["notified"] = notice["id"]
                claimed.append(True)
        _update(claim)
        if not claimed:
            return False
        _notify(notice)
        return True
    except Exception as e:
        _debug(f"notice not notified: {e}")
        return False


_started = False


def start(notify_delay: float = 0) -> None:
    """The ping in a daemon thread: now, then again every hour for a
    process that stays up across midnight. Never holds the caller up.
    notify_delay: how long this process waits before its first desktop
    notification (the console's backend gives the console time to open)."""
    global _started
    if _started or forced_off():
        return
    _started = True

    def loop() -> None:
        wait = notify_delay
        while True:
            maybe_ping()
            time.sleep(wait)
            wait = 0
            maybe_notify()
            time.sleep(CHECK_EVERY)
    threading.Thread(target=loop, name="gigamail-telemetry", daemon=True).start()
