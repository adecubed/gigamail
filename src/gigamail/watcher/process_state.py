"""Stato del processo watcher: pid, heartbeat, "e' vivo?".

La stessa risposta serve a tre chiamanti — console, CLI e l'attivita'
pianificata — e tre copie divergerebbero: basta che una dica 'fermo'
quando e' vivo e si ritrovano due watcher sulle stesse regole.
"""
import contextlib
import os
import threading
import time
from typing import Any, Dict

from gigamail.core import rules as rules_mod

from .log import logger


def pid_alive(pid: int) -> bool:
    if not pid:
        return False
    try:
        if os.name == "nt":
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if not h:
                return False
            ctypes.windll.kernel32.CloseHandle(h)
            return True
        os.kill(pid, 0)
        return True
    except (OSError, AttributeError, ValueError):
        return False


_MY_STAMP = ""


def my_code_stamp() -> str:
    """The sources this watcher process loaded, computed once: after an
    update the files on disk differ, and the backend's guard restarts
    the watcher so the new code runs."""
    global _MY_STAMP
    if not _MY_STAMP:
        try:
            from gigamail.core.code_stamp import code_stamp
            _MY_STAMP = code_stamp()
        except Exception:
            _MY_STAMP = "?"
    return _MY_STAMP


_LAST_BEAT = 0.0
HEARTBEAT_MIN_SECONDS = 2.0


def heartbeat(interval: int, force: bool = False) -> None:
    """Stato del processo per la console: pid, intervallo e ultimo
    giro, in rules.db (kv). 'attivo' = heartbeat recente.

    One transaction, and at most one every couple of seconds: a tick
    beats a dozen times, and a dozen commits with fsync each stalled a
    slow disk for longer than the tick itself."""
    global _LAST_BEAT
    now = time.time()
    if not force and now - _LAST_BEAT < HEARTBEAT_MIN_SECONDS:
        return
    try:
        rs = rules_mod.store()
        rs.kv_set_many({"watch_pid": str(os.getpid()),
                        "watch_interval": str(interval),
                        "watch_heartbeat": str(now),
                        "watch_stamp": my_code_stamp()})
        _LAST_BEAT = now
    except Exception as e:
        # Senza heartbeat la console dira' "fermo" mentre il watcher gira,
        # e chi lancia il task ne avviera' un secondo: va detto.
        logger.warning("heartbeat non scritto: %s", e)


BUSY_BEAT_SECONDS = 30.0


@contextlib.contextmanager
def beating(interval: int, limit_seconds: float):
    """Keeps the heartbeat fresh while one long step runs (a draft).

    The watcher beats between steps, and a draft with its retries can last
    longer than the silence after which the backend's guard takes the
    watcher for hung: it was ended in the middle of every draft, the mail
    stayed taken and never got a reply. A side thread beats until the step
    ends, and at most for limit_seconds: a step stuck past every timeout
    still goes silent, and the guard still ends it."""
    done = threading.Event()

    def _beat() -> None:
        deadline = time.time() + max(float(limit_seconds), 0.0)
        while not done.wait(BUSY_BEAT_SECONDS) and time.time() < deadline:
            heartbeat(interval, force=True)

    thread = threading.Thread(target=_beat, name="watch-busy-beat", daemon=True)
    thread.start()
    try:
        yield
    finally:
        done.set()
        thread.join(timeout=5)


def should_yield(interval: int) -> str:
    """Why this watcher process should stop, or "" to go on.

    Two watchers on the same rules draft and send twice. It happened:
    the guard restarted the watcher after an update, the old one lived
    on (a venv python.exe launcher whose child survived the kill), and
    three of them took turns on the same approvals. So at every tick a
    watcher checks that it is still the one: if another process, alive
    and ticking, holds the heartbeat with the current code, this one
    leaves; and if the code on disk changed since it started, it leaves
    so the guard starts one with the new code."""
    try:
        from gigamail.core.code_stamp import code_stamp
        on_disk = code_stamp()
    except Exception:
        on_disk = ""
    mine = my_code_stamp()
    if on_disk and mine not in ("", "?") and on_disk != mine:
        return "code changed on disk"
    try:
        rs = rules_mod.store()
        other = int(rs.kv_get("watch_pid", "0") or 0)
        hb = float(rs.kv_get("watch_heartbeat", "0") or 0)
        stamp = rs.kv_get("watch_stamp", "") or ""
        stopped = rs.kv_get("watch_user_stopped", "0") == "1"
    except Exception:
        return ""
    if stopped:
        # Stop was pressed and this process outlived it (it was still
        # starting, or the kill missed it): it leaves by itself.
        return "stopped by the user"
    if other and other != os.getpid() and pid_alive(other) \
            and hb and time.time() - hb < max(interval * 3, 90) \
            and stamp == mine:
        return f"another watcher is running (pid {other})"
    return ""


def running_state() -> Dict[str, Any]:
    """C'e' un watcher vivo? Il watcher registra pid, intervallo e
    battito a ogni giro: un pid ancora esistente ma fermo da piu' di
    tre giri e' un processo morto male, non un watcher."""
    rs = rules_mod.store()
    hb = float(rs.kv_get("watch_heartbeat", "0") or 0)
    interval = int(rs.kv_get("watch_interval", "60") or 60)
    pid = int(rs.kv_get("watch_pid", "0") or 0)
    age = time.time() - hb if hb else None
    alive = pid_alive(pid)
    running = alive and age is not None and age < max(interval * 3, 90)
    return {"running": running, "pid": pid if alive else None,
            "interval": interval,
            "code_stamp": rs.kv_get("watch_stamp", "") or "",
            "last_tick_age_seconds": int(age) if age is not None else None,
            "active_rules": len(rs.active())}
