"""Automazioni (0.2.1): regole di risposta e watcher (processo separato)."""
import os
import threading
import time
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from gigamail import policy
from gigamail.core import process_lock, rule_requests

from .common import _active_id, _who

router = APIRouter()


# ── AUTOMAZIONI (0.2.1): regole, watcher, notifiche ──────────────────
# La console e' la UI umana delle regole di risposta. Stesso vincolo degli
# approvals: creare o riattivare una regola e' una PRE-approvazione, quindi
# passa da consent.require_human (Hello) qui nel backend — il token della
# console sta in un file, il prompt OS no. Pausa/elimina sono liberi.
# Il token Telegram NON passa da qui: solo CLI (`gigamail telegram setup`).

class RuleCreate(BaseModel):
    account_id: Optional[int] = None
    trigger_kind: str            # senders | folder
    trigger_values: List[str]
    reply_style: str = ""
    doc_paths: List[str] = []
    mode: str = "semi"           # semi | auto
    first_contact: str = "semi"
    daily_cap: int = 10
    cooldown_hours: float = 4.0
    expiry_days: float = 30.0
    cc: List[str] = []
    attachments: List[str] = []   # names of files registered in the identity


class RuleUpdate(BaseModel):
    """What Edit on a rule card can change. Every field is optional: only
    the ones sent are changed."""
    trigger_kind: Optional[str] = None
    trigger_values: Optional[List[str]] = None
    reply_style: Optional[str] = None
    doc_paths: Optional[List[str]] = None
    mode: Optional[str] = None
    first_contact: Optional[str] = None
    daily_cap: Optional[int] = None
    cooldown_hours: Optional[float] = None
    cc: Optional[List[str]] = None
    attachments: Optional[List[str]] = None


def _require_human_or_http(reason: str) -> None:
    from gigamail import consent
    try:
        ok = consent.require_human(reason)
    except consent.ConsentUnavailable as e:
        raise HTTPException(503, str(e)) from e
    if not ok:
        raise HTTPException(403, "Verifica utente non superata o annullata")


def _rule_view(r: dict) -> dict:
    from gigamail.core import rules as rules_mod
    rs = rules_mod.store()
    d = dict(r)
    d["sent_today"] = rs.sent_today(r["rule_id"])
    d["state"] = ("paused" if r["paused"] else
                  "expired" if r["expired"] else "active")
    return d


class DocumentsCheck(BaseModel):
    paths: List[str] = []


@router.post("/documents/check")
def check_documents(body: DocumentsCheck):
    """What the agent will not read well in these documents: too long,
    several sheets, no text, unreadable, slow. Numbers only, never the
    content. Asked by the rule form when a document is picked and by the
    rule cards, so a document that gives poor drafts says so at once."""
    from gigamail.core import doc_check
    return doc_check.check_many(body.paths[:50])


@router.get("/rules")
def list_rules():
    from gigamail.core import rules as rules_mod
    return [_rule_view(r) for r in rules_mod.store().list_all()]


@router.post("/rules")
def create_rule(body: RuleCreate):
    """Crea una regola. Hello obbligatorio: e' una pre-approvazione."""
    import time as _t

    from gigamail.core import rules as rules_mod
    aid = body.account_id or _active_id()
    if not aid:
        raise HTTPException(400, "Nessun account")
    try:
        clean = rule_requests.clean_create(
            aid, body.model_dump(exclude={"account_id"}), guard_docs=False)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    values = clean["trigger_values"]
    _require_human_or_http(
        f"GigaMail: creare la regola {clean['mode'].upper()} per {', '.join(values)}?")
    rule_id = rules_mod.store().create(
        account_id=aid, created_by=_who(), hello_verified_at=_t.time(), **clean)
    policy.audit("rule", {"rule_id": rule_id, "mode": clean["mode"], "trigger": values},
                 "rule_created", detail=_who())
    return _rule_view(rules_mod.store().get(rule_id))


@router.put("/rules/{rule_id}")
def update_rule(rule_id: str, body: RuleUpdate):
    """Edit on a rule card: the instruction, trigger, documents, fixed
    attachments or limits change in place, so a wrong detail in a rule
    (a phone number, the floor plans it always attaches) is corrected
    without deleting the rule and losing what it handled. Changing a rule
    is approving another one: Hello, as for creating it. The rule keeps
    its state and expiry."""
    import time as _t

    from gigamail.core import rules as rules_mod
    rule = rules_mod.store().get(rule_id)
    if not rule:
        raise HTTPException(404, "Regola inesistente")
    try:
        fields = rule_requests.clean_update(
            rule, body.model_dump(exclude_none=True), guard_docs=False)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    _require_human_or_http(
        f"GigaMail: modificare la regola {rule_id} ({', '.join(sorted(fields))})?"
        if policy.user_lang() == "it" else
        f"GigaMail: change rule {rule_id} ({', '.join(sorted(fields))})?")
    try:
        rules_mod.store().update(rule_id, _t.time(), **fields)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    policy.audit("rule", {"rule_id": rule_id, "fields": sorted(fields)},
                 "rule_updated", detail=_who())
    return _rule_view(rules_mod.store().get(rule_id))


@router.post("/rules/{rule_id}/pause")
def pause_rule(rule_id: str):
    from gigamail.core import rules as rules_mod
    if not rules_mod.store().pause(rule_id, "pausa dalla console"):
        raise HTTPException(404, "Regola inesistente")
    policy.audit("rule", {"rule_id": rule_id}, "rule_paused", detail=_who())
    return _rule_view(rules_mod.store().get(rule_id))


@router.post("/rules/{rule_id}/resume")
def resume_rule(rule_id: str):
    """Riattivare = ri-approvare: Hello."""
    import time as _t

    from gigamail.core import rules as rules_mod
    if not rules_mod.store().get(rule_id):
        raise HTTPException(404, "Regola inesistente")
    _require_human_or_http(f"GigaMail: riattivare la regola {rule_id}?")
    rules_mod.store().resume(rule_id, _t.time())
    policy.audit("rule", {"rule_id": rule_id}, "rule_resumed", detail=_who())
    return _rule_view(rules_mod.store().get(rule_id))


@router.post("/rules/{rule_id}/renew")
def renew_rule(rule_id: str):
    """Another period of the rule's length from now. Renewing is approving
    again: Hello, as for creating it."""
    import time as _t

    from gigamail.core import rules as rules_mod
    rule = rules_mod.store().get(rule_id)
    if not rule:
        raise HTTPException(404, "Regola inesistente")
    days = int(rule["expiry_days"])
    _require_human_or_http(
        f"GigaMail: rinnovare la regola {rule_id} per {days} giorni?"
        if policy.user_lang() == "it" else
        f"GigaMail: renew rule {rule_id} for {days} days?")
    expires_at = rules_mod.store().renew(rule_id, _t.time())
    policy.audit("rule", {"rule_id": rule_id, "expires_at": expires_at},
                 "rule_renewed", detail=_who())
    return _rule_view(rules_mod.store().get(rule_id))


@router.delete("/rules/{rule_id}")
def delete_rule(rule_id: str):
    from gigamail.core import rules as rules_mod
    if not rules_mod.store().delete(rule_id):
        raise HTTPException(404, "Regola inesistente")
    policy.audit("rule", {"rule_id": rule_id}, "rule_deleted", detail=_who())
    return {"success": True}


@router.get("/rules/{rule_id}/activity")
def rule_activity(rule_id: str, limit: int = 30):
    """Le mail che la regola ha guardato, con esito."""
    from gigamail.core import rules as rules_mod
    rs = rules_mod.store()
    with rs._conn() as conn:
        rows = conn.execute(
            "SELECT message_id, sender, status, reason, request_id, ts"
            " FROM handled WHERE rule_id=? ORDER BY ts DESC LIMIT ?",
            (rule_id, int(limit))).fetchall()
    return [dict(r) for r in rows]


# --- watcher: processo separato, avviato/fermato dal backend ---------------

def _watch_state() -> dict:
    """Delega al watcher: la console non tiene una sua idea di "attivo"."""
    from gigamail.watcher import running_state
    return {**running_state(), "archive_accounts": _archive_accounts()}


def _archive_accounts() -> int:
    """Accounts the watcher archives on every tick: all but the demo."""
    from gigamail.core import accounts as core_accounts
    try:
        return sum(1 for a in core_accounts.get_accounts() if a.get("type") != "demo")
    except Exception:
        return 0


def _pid_alive(pid: int) -> bool:
    from gigamail.watcher import pid_alive
    return pid_alive(pid)

class NewMailNotice(BaseModel):
    account_id: int
    mode: str            # off | all | replied


@router.get("/watch/new-mail")
def watch_new_mail():
    """What the watcher notifies when mail arrives, per account, and
    whether the watcher is running: the console's own "new mail" notice
    leaves an account to the watcher only while the watcher is there."""
    from gigamail.core import accounts as core_accounts
    from gigamail.core import new_mail_notice
    chosen = new_mail_notice.modes()
    listed = [{"id": a["id"], "name": a.get("name") or "", "email": a.get("email") or "",
               "mode": chosen.get(int(a["id"]), "off")}
              for a in core_accounts.get_accounts() if a.get("type") != "demo"]
    return {"accounts": listed, "watcher_running": bool(_watch_state().get("running"))}


@router.post("/watch/new-mail")
def watch_new_mail_set(body: NewMailNotice):
    from gigamail.core import accounts as core_accounts
    from gigamail.core import new_mail_notice
    if body.mode not in new_mail_notice.MODES:
        raise HTTPException(400, f"unknown mode: {body.mode}")
    if not core_accounts.get_account_by_id(body.account_id):
        raise HTTPException(404, "account not found")
    new_mail_notice.set_mode(body.account_id, body.mode)
    policy.audit("watch", {"account_id": body.account_id}, "new_mail_notice",
                 detail=f"{body.mode} ({_who()})")
    return watch_new_mail()


@router.get("/watch/status")
def watch_status():
    from gigamail.core import archive_health
    try:
        sync = archive_health.status()
    except Exception as e:
        sync = []
        print(f"[console] archive sync status not read: {e}", flush=True)
    return {**_watch_state(), "archive_sync": sync}


def _spawn_watch(interval: int) -> int:
    """`gigamail watch` come processo staccato (sopravvive alla console),
    log in app_root()/watch.log. Ritorna il pid."""
    import subprocess
    import sys as _sys

    from gigamail.core import rules as rules_mod
    from gigamail.core.data_paths import app_root
    log_path = os.path.join(str(app_root()), "watch.log")
    log = open(log_path, "a", encoding="utf-8")
    kwargs = {}
    if os.name == "nt":
        kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED | NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    # SPAWNED_ENV: started by the guard or at login, not by hand. Such a
    # watcher never lifts a Stop the user pressed (cli.cmd_watch).
    proc = subprocess.Popen(
        [_sys.executable, "-u", "-m", "gigamail.cli", "watch",
         "--verbose", "--interval", str(max(int(interval), 10))],
        stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
        env={**os.environ, SPAWNED_ENV: "1"}, **kwargs)
    # Written before the watcher's first heartbeat, which can be many
    # seconds away: another process deciding in the meantime (the backend
    # and the login start are two) must see that one is already starting.
    rules_mod.store().kv_set_many({"watch_pid": str(proc.pid),
                                   STARTED_AT_KEY: str(time.time())})
    _SPAWNED[proc.pid] = proc
    _SPAWNED_AT[proc.pid] = time.time()
    return proc.pid


# Every watcher this backend started and may still be running. The handle,
# not just the pid: Windows reuses pids, and a stale pid in rules.db could
# name somebody else's process by the time it gets killed.
_SPAWNED: dict = {}
_SPAWNED_AT: dict = {}
# A new watcher has no heartbeat yet: imports alone take many seconds on a
# slow disk. Taken for hung, it was ended every eleven seconds and never ran.
WATCH_START_GRACE_SECONDS = 180


def _forget_spawned(pid: int) -> None:
    _SPAWNED.pop(pid, None)
    _SPAWNED_AT.pop(pid, None)


# Set in the environment of a watcher GigaMail starts by itself.
SPAWNED_ENV = "GIGAMAIL_WATCH_SPAWNED"

# kv: when the watcher whose pid is in watch_pid was started (time.time).
STARTED_AT_KEY = "watch_started_at"


def _still_starting() -> Optional[int]:
    """The pid of a watcher started moments ago and still running: by
    this process, or by another one (what it wrote when it started it)."""
    for pid, proc in _SPAWNED.items():
        if proc.poll() is None \
                and time.time() - _SPAWNED_AT.get(pid, 0) < WATCH_START_GRACE_SECONDS:
            return pid
    try:
        from gigamail.core import rules as rules_mod
        rs = rules_mod.store()
        pid = int(rs.kv_get("watch_pid", "0") or 0)
        started = float(rs.kv_get(STARTED_AT_KEY, "0") or 0)
    except Exception:
        return None
    if pid and pid not in _SPAWNED and started \
            and time.time() - started < WATCH_START_GRACE_SECONDS and _pid_alive(pid):
        return pid
    return None


# Starting, restarting and stopping the watcher is decided by one process
# at a time: _WATCH_LOCK between this process's threads, this between
# processes (core/process_lock.py).
WATCH_PROCESS_LOCK = "watch-control"


def _stop_left_behind() -> bool:
    """Ends the watchers this backend started that are still running, before
    it starts another. A watcher stuck inside a tick stops beating and looks
    dead, but it only checks whether to give way between ticks, so it never
    leaves: the guard started a new one every few minutes, and seven of them
    were found working the same mail. False when one could not be ended: no
    new watcher then, the guard tries again in a minute."""
    for pid, proc in list(_SPAWNED.items()):
        if proc.poll() is None:
            try:
                _stop_watch_process(pid)
            except Exception as e:
                policy.audit("watch", {"pid": pid}, "watch_stop_failed", detail=str(e)[:200])
                return False
            policy.audit("watch", {"pid": pid}, "watch_hung_stopped")
        _forget_spawned(pid)
    return True


# Held by a watcher for as long as its process lives (cli.cmd_watch).
WATCHER_ALIVE_LOCK = "watcher-alive"


def _process_command_line(pid: int) -> str:
    """The command line of a running process, or '' when it cannot be
    read. Asked of the operating system, each in its own way."""
    import subprocess
    import sys as _sys
    try:
        if _sys.platform.startswith("linux"):
            with open(f"/proc/{int(pid)}/cmdline", "rb") as f:
                return f.read().replace(b"\0", b" ").decode("utf-8", "replace")
        if _sys.platform == "darwin":
            return subprocess.run(["ps", "-p", str(int(pid)), "-o", "command="],
                                  capture_output=True, text=True, timeout=10).stdout
        if os.name == "nt":
            return subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                 f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"],
                capture_output=True, text=True, timeout=20,
                creationflags=0x08000000).stdout          # no console window
    except Exception:
        pass
    return ""


def _is_watcher_process(pid: int) -> bool:
    """True when the process with this pid was started as `gigamail watch`
    (python -m gigamail.cli watch ...), by what the system says its
    command line is. False when that cannot be read."""
    words = _process_command_line(pid).split()
    if "gigamail.cli" not in words:
        return False
    return "watch" in words[words.index("gigamail.cli") + 1:]


def _legacy_watcher() -> int:
    """The pid of a live watcher that holds no lock: one from a version
    before the lock existed, still alive after an update. 0 when there is
    none. Whatever its heartbeat says: one stuck in a tick stops beating
    and is still there.

    The pid is the one in the store, counted only when a process has it
    and the operating system says that process is running `gigamail
    watch`. On Windows and macOS an update replaces the code that watcher
    runs from, and it leaves at its next tick; an AppImage keeps each
    version in a folder of its own (linux_runtime.js), so there the old
    watcher sees no change and stays for good."""
    if process_lock.is_held(WATCHER_ALIVE_LOCK):
        return 0
    try:
        from gigamail.core import rules as rules_mod
        pid = int(rules_mod.store().kv_get("watch_pid", "0") or 0)
    except Exception:
        return 0
    if not pid or pid == os.getpid() or not _pid_alive(pid):
        return 0
    return pid if _is_watcher_process(pid) else 0


def _watcher_pid_to_end() -> int:
    """The pid to end when the watcher must go, or 0 when no process can
    be named as the watcher.

    The holder of the lifetime lock, by the pid it wrote in the lock
    file: that process is alive and is a watcher. Failing that, a watcher
    from before the lock existed (_legacy_watcher), which is named only
    when the operating system says that pid is running `gigamail watch`.

    Never the pid in the store by itself, however recent its heartbeat or
    its start: a watcher that dies leaves that number behind, the system
    gives it to another program within seconds, and "alive, and beat a
    minute ago" then describes a stranger.

    What is not ended here leaves by itself: a watcher that is starting
    finds the Stop when it starts (cli.cmd_watch), a running one at its
    next tick (process_state.should_yield).
    """
    holder = process_lock.holder_pid(WATCHER_ALIVE_LOCK)
    if holder:
        return holder if holder != os.getpid() else 0
    return _legacy_watcher()


def _stop_live_watcher() -> bool:
    """Before a watcher is started: no other one may be alive. One that is
    stuck inside a tick has stopped beating and looks dead, and after the
    start grace nothing in the store says it is running; if it was
    started by another process (the login start, an older version), this
    one holds no handle to end it either.

    A live watcher is the holder of the lifetime lock or, for one from
    before the lock existed, the process the store names when the system
    confirms it is a watcher (_watcher_pid_to_end). It is ended; False
    when it is still there afterwards, or when the lock is held by a
    process that cannot be named: no new watcher then, the guard tries
    again in a minute."""
    if not process_lock.is_held(WATCHER_ALIVE_LOCK) and not _legacy_watcher():
        return True
    pid = _watcher_pid_to_end()
    if pid:
        try:
            _stop_watch_process(pid)
        except Exception as e:
            policy.audit("watch", {"pid": pid}, "watch_stop_failed", detail=str(e)[:200])
            return False
        policy.audit("watch", {"pid": pid}, "watch_hung_stopped")
    if process_lock.is_held(WATCHER_ALIVE_LOCK) or _legacy_watcher():
        policy.audit("watch", {"pid": pid}, "watch_still_alive",
                     detail="a watcher is alive and could not be ended")
        return False
    return True


# kv flag: the user pressed Stop. The guard that restarts a dead watcher
# must not undo a stop someone chose; only an explicit start (the button,
# or `gigamail watch` by hand) clears it. Written BEFORE the process is
# ended, under the same lock the guard takes: a guard that woke up between
# the kill and the flag used to start a watcher again.
USER_STOPPED_KEY = "watch_user_stopped"
_WATCH_LOCK = threading.RLock()


@router.post("/watch/start")
def watch_start(interval: int = 60):
    from gigamail.core import rules as rules_mod
    with _WATCH_LOCK, process_lock.held(WATCH_PROCESS_LOCK):
        rules_mod.store().kv_set(USER_STOPPED_KEY, "0")
        st = _watch_state()
        if st["running"]:
            return st      # also a watcher from an older version: never a second one next to it
        starting = _still_starting()
        if starting:
            return {**st, "running": True, "pid": starting}
        if not _stop_left_behind() or not _stop_live_watcher():
            raise HTTPException(500, "a previous watcher could not be stopped")
        pid = _spawn_watch(interval)
        policy.audit("watch", {"pid": pid, "interval": interval}, "watch_started",
                     detail=_who())
        return {"running": True, "pid": pid, "interval": interval,
                "last_tick_age_seconds": None, "active_rules": st["active_rules"]}


def watch_autostart(reason: str = "backend start") -> Optional[int]:
    """A watcher that should be running, and is not, is started; one that
    runs OLD code (its code stamp differs from the sources on disk: an
    update, a git pull) is stopped and started again, so the new code
    runs without anyone pressing Stop and Start. The watcher is its own
    process: before, only the button in Automations brought it back, and
    a mail a rule should have answered waited until someone noticed.
    Returns the new pid, or None when nothing was started.

    reason is who asked, for the audit trail: the backend's guard, or the
    login start (cli.cmd_watch_ensure)."""
    try:
        with _WATCH_LOCK, process_lock.held(WATCH_PROCESS_LOCK):
            return _watch_autostart_locked(reason)
    except process_lock.LockTimeout:
        return None     # another process is at it: its decision stands


def _watch_autostart_locked(reason: str = "backend start") -> Optional[int]:
    from gigamail.core import rules as rules_mod
    from gigamail.core.code_stamp import code_stamp
    st = _watch_state()
    # Rules are not the only job: every tick also fills the local archive
    # that search and the agents read.
    if not st["active_rules"] and not st.get("archive_accounts"):
        return None
    if rules_mod.store().kv_get(USER_STOPPED_KEY, "0") == "1":
        return None    # stopped on purpose: Start is the user's to press
    if st["running"]:
        stamp = st.get("code_stamp") or ""
        if not stamp or stamp == code_stamp():
            return None
        old = _watcher_pid_to_end()
        if not old:
            # Running old code, holding no lock, and not a process the
            # system can name as a watcher: nothing is ended and nothing
            # is started next to it. The guard looks again in a minute.
            return None
        try:
            _stop_watch_process(old)
        except Exception as e:
            policy.audit("watch", {"pid": old}, "watch_restart_failed", detail=str(e)[:200])
            return None
        _forget_spawned(old)
        rules_mod.store().kv_set("watch_heartbeat", "0")
        reason = "code changed"
    elif _still_starting():
        return None
    if not _stop_left_behind():
        return None
    if not _stop_live_watcher():
        return None
    interval = int(rules_mod.store().kv_get("watch_interval", "60") or 60)
    pid = _spawn_watch(interval)
    policy.audit("watch", {"pid": pid, "interval": interval},
                 "watch_restarted" if reason == "code changed" else "watch_autostarted",
                 detail=reason)
    return pid


WATCH_GUARD_SECONDS = 60


_guard_stop = threading.Event()
_guard_thread: Optional[threading.Thread] = None
# How long a backend that is closing waits for a sweep in progress: a send
# to a slow mail server, with its own timeouts, ends well before this.
GUARD_STOP_SECONDS = 300


def start_watch_guard(interval: int = WATCH_GUARD_SECONDS) -> None:
    """A thread of the backend: watch_autostart now and every minute, and
    the sweep of approved requests nobody sent. Covers the watcher dying
    while the console is open, an update landing while the backend runs,
    and an approval that an older backend recorded without executing it.

    The thread is a daemon one, and the sweep sends mail: a backend that
    exits must stop it first (stop_watch_guard), or the process would end
    in the middle of a send, leaving a request executed with no outcome
    that nothing completes afterwards."""
    global _guard_thread
    from gigamail import completion

    _guard_stop.clear()

    def _loop():
        while not _guard_stop.is_set():
            try:
                pid = watch_autostart()
                if pid:
                    print(f"[console] watcher started (pid {pid})", flush=True)
            except Exception as e:
                print(f"[console] watcher guard: {e}", flush=True)
            # Approved and never sent (an approval an older backend took,
            # or one lost half-way): completed here, not left for good.
            # Not started by a backend that has been asked to stop: the
            # watcher does the same sweep.
            if not _guard_stop.is_set():
                try:
                    for rep in completion.complete_left_behind():
                        print(f"[console] approved request {rep['request_id']} resumed:"
                              f" {rep.get('outcome') or rep.get('status')}"
                              f"{' ' + rep['error'] if rep.get('error') else ''}", flush=True)
                except Exception as e:
                    print(f"[console] approvals sweep: {e}", flush=True)
            _guard_stop.wait(interval)

    _guard_thread = threading.Thread(target=_loop, name="watch-guard", daemon=True)
    _guard_thread.start()


def ask_watch_guard_to_stop() -> None:
    """No new round and no new sweep from now on. Does not wait."""
    _guard_stop.set()


def stop_watch_guard(timeout: Optional[float] = GUARD_STOP_SECONDS) -> bool:
    """Stop the guard and wait for the round it is in, so that a send it
    started is finished and recorded. True when the thread has ended (or
    was never started)."""
    _guard_stop.set()
    thread = _guard_thread
    if thread is None or thread is threading.current_thread():
        return True
    thread.join(timeout)
    return not thread.is_alive()


def _stop_watch_process(pid: int, wait: float = 10.0) -> None:
    """Ends the watcher and its children (on Windows the venv's python.exe
    is a launcher: without /T its child kept running, and the restarted
    watcher ran next to the old one), then waits for it to be gone."""
    if os.name == "nt":
        import subprocess
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=15)
    else:
        import signal
        os.kill(pid, signal.SIGTERM)
    deadline = time.time() + wait
    while time.time() < deadline and _pid_alive(pid):
        time.sleep(0.2)


@router.post("/watch/stop")
def watch_stop():
    from gigamail.core import rules as rules_mod
    # The flag before anything else, and before waiting for the lock: a
    # start being decided elsewhere reads it as soon as it gets there.
    rules_mod.store().kv_set(USER_STOPPED_KEY, "1")
    with _WATCH_LOCK, process_lock.held(WATCH_PROCESS_LOCK):
        rs = rules_mod.store()
        rs.kv_set(USER_STOPPED_KEY, "1")   # first: the guard reads it before it starts anything
        # Not the number in the store by itself: the process that holds
        # the watcher's lock, or a watcher from before the lock existed
        # that the system names as one (_watcher_pid_to_end).
        st = _watch_state()
        pid = _watcher_pid_to_end()
        if pid:
            try:
                _stop_watch_process(pid)
            except Exception as e:
                raise HTTPException(500, f"stop fallito: {e}") from e
        elif st.get("running"):
            # A watcher is running and could not be named, so it was not
            # ended. What the store says about it stays as it is: wiped,
            # the console would show "stopped" until its next heartbeat
            # and a Start would put a second watcher next to it.
            policy.audit("watch", {"pid": st.get("pid")}, "watch_stop_pending",
                         detail="a watcher without a lock is still running")
            return _watch_state()
        _forget_spawned(pid)
        if not _stop_left_behind():
            raise HTTPException(500, "a previous watcher could not be stopped")
        rs.kv_set("watch_pid", "0")
        rs.kv_set("watch_heartbeat", "0")
        policy.audit("watch", {"pid": pid}, "watch_stopped", detail=_who())
        return _watch_state()


@router.get("/watch/log")
def watch_log(lines: int = 60):
    from gigamail.core.data_paths import app_root
    path = os.path.join(str(app_root()), "watch.log")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", errors="replace") as f:
        return [ln.rstrip("\n") for ln in f.readlines()[-int(lines):]]
