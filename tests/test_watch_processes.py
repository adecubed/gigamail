"""More than one process decides about the watcher: the console's backend,
and now the one shot the app runs at login. What each must not do to the
other: start a second watcher, or undo a Stop."""
import os
import subprocess
import sys
import textwrap
import time

import pytest

from gigamail import cli
from gigamail.core import process_lock
from gigamail.core import rules as rules_mod
from gigamail.http_api import rules as rules_api
from gigamail.watcher import process_state


@pytest.fixture()
def store(tmp_path, monkeypatch):
    rules_mod.set_store(rules_mod.RuleStore(tmp_path / "rules.db"))
    monkeypatch.setattr(process_lock, "app_root", lambda: tmp_path)
    rules_api._SPAWNED.clear()
    rules_api._SPAWNED_AT.clear()
    yield rules_mod.store()
    rules_api._SPAWNED.clear()
    rules_api._SPAWNED_AT.clear()
    rules_mod.set_store(None)


# ── the lock between processes ───────────────────────────────────────

def _holder(folder, seconds):
    """Another process that takes the lock, says so, and keeps it."""
    code = textwrap.dedent(f"""
        import sys, time
        from gigamail.core import process_lock
        process_lock.app_root = lambda: {str(folder)!r}
        with process_lock.held("watch-control"):
            print("held", flush=True)
            time.sleep({seconds})
    """)
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    proc = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, env=env)
    assert proc.stdout.readline().strip() == "held"
    return proc


def test_what_one_process_holds_another_waits_for(store, tmp_path):
    other = _holder(tmp_path, 1.0)
    try:
        started = time.monotonic()
        with process_lock.held("watch-control", timeout=20):
            waited = time.monotonic() - started
        assert waited > 0.3, f"the lock was taken while another process held it ({waited:.2f}s)"
    finally:
        other.wait(20)


def test_a_lock_kept_too_long_is_a_timeout_not_a_hang(store, tmp_path):
    other = _holder(tmp_path, 3.0)
    try:
        with pytest.raises(process_lock.LockTimeout):
            with process_lock.held("watch-control", timeout=0.3):
                pass
    finally:
        other.kill()
        other.wait(20)


def test_a_process_that_dies_holding_the_lock_does_not_keep_it(store, tmp_path):
    other = _holder(tmp_path, 60)
    other.kill()
    other.wait(20)
    with process_lock.held("watch-control", timeout=10):
        pass


def test_the_same_lock_can_be_taken_again_after_it_is_released(store):
    for _ in range(3):
        with process_lock.held("watch-control", timeout=5):
            pass


# ── a watcher that is alive, whatever its heartbeat says ──────────────

def _live_watcher(folder):
    """Another process holding the watcher's lifetime lock: a watcher that
    is alive. It writes nothing else: no heartbeat, as one stuck in a tick."""
    code = textwrap.dedent(f"""
        import time
        from gigamail.core import process_lock
        process_lock.app_root = lambda: {str(folder)!r}
        assert process_lock.hold_for_life("watcher-alive")
        print("alive", flush=True)
        time.sleep(120)
    """)
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    proc = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, env=env)
    assert proc.stdout.readline().strip() == "alive"
    return proc


def _end(proc):
    proc.kill()
    proc.wait(20)


def test_a_live_watcher_holds_its_lock_until_its_process_ends(store, tmp_path):
    assert process_lock.is_held("watcher-alive") is False
    other = _live_watcher(tmp_path)
    try:
        assert process_lock.is_held("watcher-alive") is True
        assert process_lock.hold_for_life("watcher-alive") is False
    finally:
        _end(other)
    assert process_lock.is_held("watcher-alive") is False


def test_a_stuck_watcher_from_another_process_is_ended_before_a_new_one_starts(store, monkeypatch, tmp_path):
    """Started at login, stuck in a tick for longer than the start grace:
    no heartbeat, nothing in this backend's memory. It is still alive, and
    a second watcher must not run next to it."""
    monkeypatch.setattr("gigamail.core.data_paths.app_root", lambda: tmp_path)
    stuck = _live_watcher(tmp_path)        # before Popen is replaced below
    try:
        store.kv_set_many({"watch_pid": str(stuck.pid),
                           rules_api.STARTED_AT_KEY: str(time.time() - rules_api.WATCH_START_GRACE_SECONDS - 5)})
        monkeypatch.setattr(rules_api, "_pid_alive", lambda pid: False)     # nothing in the store counts
        started = _a_watcher_is_due(monkeypatch)
        monkeypatch.setattr(rules_api, "_stop_watch_process", lambda pid: _end(stuck) if pid == stuck.pid else None)
        assert rules_api.watch_autostart() == _Proc.pid
        assert len(started) == 1
        assert stuck.poll() is not None, "the stuck watcher was left running next to the new one"
    finally:
        _end(stuck)


def test_when_the_live_one_cannot_be_ended_no_second_watcher_is_started(store, monkeypatch, tmp_path):
    monkeypatch.setattr("gigamail.core.data_paths.app_root", lambda: tmp_path)
    stuck = _live_watcher(tmp_path)
    try:
        store.kv_set("watch_pid", str(stuck.pid))
        started = _a_watcher_is_due(monkeypatch)
        monkeypatch.setattr(rules_api, "_stop_watch_process", lambda pid: None)     # the kill misses
        assert rules_api.watch_autostart() is None
        assert started == []
    finally:
        _end(stuck)


def test_the_one_ended_is_the_holder_of_the_lock_not_the_pid_in_the_store(store, monkeypatch, tmp_path):
    """The store still names a watcher that died long ago, and the system
    has since given that number to another program. The live watcher is
    another process: that one is ended, the stranger is not touched."""
    monkeypatch.setattr("gigamail.core.data_paths.app_root", lambda: tmp_path)
    stuck = _live_watcher(tmp_path)
    stranger = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    try:
        store.kv_set("watch_pid", str(stranger.pid))
        assert process_lock.holder_pid("watcher-alive") == stuck.pid
        started = _a_watcher_is_due(monkeypatch)
        asked = []

        def stop(pid):
            asked.append(pid)
            if pid == stuck.pid:
                _end(stuck)

        monkeypatch.setattr(rules_api, "_stop_watch_process", stop)
        assert rules_api.watch_autostart() == _Proc.pid
        assert asked == [stuck.pid]
        assert stranger.poll() is None, "another program was ended"
        assert len(started) == 1
    finally:
        _end(stuck)
        _end(stranger)


def test_a_live_watcher_that_did_not_say_who_it_is_is_not_guessed(store, monkeypatch, tmp_path):
    monkeypatch.setattr("gigamail.core.data_paths.app_root", lambda: tmp_path)
    stuck = _live_watcher(tmp_path)
    try:
        store.kv_set("watch_pid", str(os.getpid()))
        monkeypatch.setattr(process_lock, "holder_pid", lambda name: 0)
        started = _a_watcher_is_due(monkeypatch)
        monkeypatch.setattr(rules_api, "_stop_watch_process", lambda pid: 1 / 0)
        assert rules_api.watch_autostart() is None
        assert started == []
    finally:
        _end(stuck)


def test_nobody_holds_the_lock_nobody_is_named(store):
    assert process_lock.holder_pid("watcher-alive") == 0
    assert process_lock.hold_for_life("watcher-alive") is True
    assert process_lock.holder_pid("watcher-alive") == os.getpid()


def test_a_lock_that_cannot_be_taken_at_all_stops_the_watcher(store, monkeypatch, capsys):
    """Its file cannot be written (a read-only folder): starting anyway
    meant two watchers at once, nothing keeping the second out."""
    import gigamail.watcher
    ran = []

    class W:
        def __init__(self, interval=60, verbose=False):
            pass

        def run(self, once=False):
            ran.append(1)

    monkeypatch.setattr(gigamail.watcher, "Watcher", W)

    def unwritable(name):
        raise PermissionError("read-only file system")

    monkeypatch.setattr(process_lock, "hold_for_life", unwritable)
    assert cli.main(["watch"]) == 1
    assert ran == []
    assert "lock could not be taken" in capsys.readouterr().out


def test_the_locks_live_next_to_the_rules_wherever_the_mail_data_is(store, monkeypatch, tmp_path):
    """Two processes with different mail data folders and the same rules
    must meet on the same lock."""
    from gigamail.core import data_paths
    monkeypatch.setattr(data_paths, "data_root", lambda: tmp_path / "somewhere-else")
    assert os.path.dirname(process_lock._lock_path("watcher-alive")) == str(tmp_path)
    monkeypatch.setenv("GIGAMAIL_DATA_DIR", str(tmp_path / "another"))
    assert os.path.dirname(process_lock._lock_path("watcher-alive")) == str(tmp_path)


def test_a_second_watcher_leaves_at_once_when_one_is_alive(store, monkeypatch, tmp_path, capsys):
    import gigamail.watcher
    ran = []

    class W:
        def __init__(self, interval=60, verbose=False):
            pass

        def run(self, once=False):
            ran.append(1)

    monkeypatch.setattr(gigamail.watcher, "Watcher", W)
    other = _live_watcher(tmp_path)
    try:
        assert cli.main(["watch"]) == 0
        assert ran == []
        assert "another watcher is running" in capsys.readouterr().out
    finally:
        _end(other)
    assert cli.main(["watch"]) == 0
    assert ran == [1]
    assert process_lock.is_held("watcher-alive") is True      # and now this one holds it


# ── Stop and the restart after an update end the watcher, nobody else ─

def _stop(monkeypatch):
    ended = []
    monkeypatch.setattr(rules_api, "_stop_watch_process", lambda pid: ended.append(pid))
    monkeypatch.setattr(rules_api, "_who", lambda: "test", raising=False)
    rules_api.watch_stop()
    return ended


def test_stop_does_not_end_a_stranger_that_got_a_dead_watcher_s_pid(store, monkeypatch):
    """The watcher died long ago; its number is still in the store and now
    belongs to another program, which is alive."""
    stranger = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    try:
        store.kv_set("watch_pid", str(stranger.pid))
        assert _stop(monkeypatch) == []
        assert stranger.poll() is None
        assert store.kv_get(rules_api.USER_STOPPED_KEY, "0") == "1"      # the Stop still holds
    finally:
        _end(stranger)


def test_stop_ends_the_watcher_that_holds_the_lock_whatever_the_store_says(store, monkeypatch, tmp_path):
    live = _live_watcher(tmp_path)
    try:
        store.kv_set("watch_pid", "999999")
        assert _stop(monkeypatch) == [live.pid]
    finally:
        _end(live)


def test_a_fresh_heartbeat_does_not_make_a_pid_the_watcher_s(store, monkeypatch):
    """A quick restart: the watcher beat 75 seconds ago and died, and its
    number already belongs to another program. "Alive, and beat a minute
    ago" is true of that stranger: it must not be ended, by Stop or by
    the guard."""
    stranger = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    try:
        store.kv_set_many({"watch_pid": str(stranger.pid), "watch_interval": "60",
                           "watch_heartbeat": str(time.time() - 75), "watch_stamp": "old-code",
                           rules_api.STARTED_AT_KEY: str(time.time() - 100)})
        monkeypatch.setattr(rules_api, "_archive_accounts", lambda: 1)
        assert rules_api._watch_state()["running"] is True       # this is what it looks like
        ended = []
        monkeypatch.setattr(rules_api, "_stop_watch_process", lambda pid: ended.append(pid))
        started = []
        monkeypatch.setattr(subprocess, "Popen", _only_watchers(started))
        assert rules_api.watch_autostart() is None      # the guard: old code, restart due
        assert started == []
        rules_api.watch_stop()
        assert ended == []
        assert stranger.poll() is None
    finally:
        _end(stranger)


def test_one_started_moments_ago_is_not_ended_by_its_pid_either(store, monkeypatch):
    """It reads the Stop as soon as it starts and leaves by itself."""
    store.kv_set_many({"watch_pid": str(os.getpid()), rules_api.STARTED_AT_KEY: str(time.time())})
    assert _stop(monkeypatch) == []
    assert store.kv_get(rules_api.USER_STOPPED_KEY, "0") == "1"


def test_a_watcher_from_before_the_lock_is_left_to_leave_by_itself(store, monkeypatch):
    """After an update the old watcher holds no lock. It leaves at its
    next tick because the code on disk changed; until then nothing is
    ended and no second watcher is started."""
    monkeypatch.setattr(rules_api, "_watch_state", lambda: {
        "running": True, "pid": 5150, "code_stamp": "old", "active_rules": 1, "archive_accounts": 1})
    ended, started = [], []
    monkeypatch.setattr(rules_api, "_stop_watch_process", lambda pid: ended.append(pid))
    monkeypatch.setattr(subprocess, "Popen", _only_watchers(started))
    assert rules_api.watch_autostart() is None
    assert ended == [] and started == []


def test_the_watcher_takes_its_lock_before_it_loads_its_own_code():
    """So that the time a watcher is alive without its lock is instants,
    not the seconds its imports take."""
    import inspect
    body = inspect.getsource(cli.cmd_watch)
    assert body.index("hold_for_life") < body.index("from gigamail.watcher import Watcher")
    assert body.index("watch_user_stopped") < body.index("from gigamail.watcher import Watcher")


def test_a_holder_that_cannot_write_who_it_is_does_not_keep_the_lock(store, monkeypatch):
    real_open = open

    class NoWrite:
        def __init__(self, handle):
            self._h = handle

        def __getattr__(self, name):
            return getattr(self._h, name)

        def truncate(self, *a):
            raise OSError("disk full")

    monkeypatch.setattr("builtins.open", lambda *a, **kw: NoWrite(real_open(*a, **kw)))
    with pytest.raises(OSError, match="disk full"):
        process_lock.hold_for_life("watcher-alive")
    monkeypatch.setattr("builtins.open", real_open)
    assert process_lock.is_held("watcher-alive") is False
    assert process_lock.hold_for_life("watcher-alive") is True


def test_the_restart_on_new_code_ends_the_holder_of_the_lock(store, monkeypatch, tmp_path):
    monkeypatch.setattr("gigamail.core.data_paths.app_root", lambda: tmp_path)
    live = _live_watcher(tmp_path)
    try:
        started = []
        monkeypatch.setattr(rules_api, "_watch_state", lambda: {
            "running": True, "pid": 999999, "code_stamp": "old-code", "active_rules": 1, "archive_accounts": 1})
        ended = []

        def stop(pid):
            ended.append(pid)
            _end(live)

        monkeypatch.setattr(rules_api, "_stop_watch_process", stop)
        monkeypatch.setattr(subprocess, "Popen", _only_watchers(started))
        assert rules_api.watch_autostart() == _Proc.pid
        assert ended == [live.pid]
        assert len(started) == 1
    finally:
        _end(live)


# ── two processes, one watcher ───────────────────────────────────────

class _Proc:
    """A started watcher that has not beaten yet: this very process, so
    its pid is alive."""
    pid = os.getpid()

    def poll(self):
        return None


def _a_watcher_is_due(monkeypatch):
    monkeypatch.setattr(rules_api, "_watch_state", lambda: {
        "running": False, "pid": None, "code_stamp": "", "active_rules": 1, "archive_accounts": 1})
    started = []

    monkeypatch.setattr(subprocess, "Popen", _only_watchers(started))
    return started


def _is_watch_command(argv):
    return isinstance(argv, (list, tuple)) and "gigamail.cli" in argv and "watch" in argv


def _only_watchers(started, real=subprocess.Popen):
    """A Popen that records the start of a watcher and lets every other
    program through: on Windows the code under test also runs PowerShell,
    to ask the system what a process is."""
    def popen(argv, **kw):
        if not _is_watch_command(argv):
            return real(argv, **kw)
        started.append((argv, kw.get("env") or {}))
        return _Proc()
    return popen


def test_the_login_start_and_the_backend_do_not_each_start_a_watcher(store, monkeypatch, tmp_path):
    """Both look in the same second, before the watcher has beaten once.
    The second one is another process: it remembers nothing of the first,
    and must find what the first wrote down."""
    monkeypatch.setattr(rules_api, "app_root", lambda: tmp_path, raising=False)
    monkeypatch.setattr("gigamail.core.data_paths.app_root", lambda: tmp_path)
    started = _a_watcher_is_due(monkeypatch)
    assert rules_api.watch_autostart() == _Proc.pid
    rules_api._SPAWNED.clear()          # the other process
    rules_api._SPAWNED_AT.clear()
    assert rules_api.watch_autostart() is None
    assert len(started) == 1


def test_a_start_long_ago_with_no_heartbeat_does_not_block_a_new_one(store, monkeypatch, tmp_path):
    monkeypatch.setattr("gigamail.core.data_paths.app_root", lambda: tmp_path)
    started = _a_watcher_is_due(monkeypatch)
    store.kv_set_many({"watch_pid": str(_Proc.pid),
                       rules_api.STARTED_AT_KEY: str(time.time() - rules_api.WATCH_START_GRACE_SECONDS - 5)})
    assert rules_api.watch_autostart() == _Proc.pid
    assert len(started) == 1


def test_a_recorded_start_whose_process_is_gone_does_not_block_either(store, monkeypatch, tmp_path):
    monkeypatch.setattr("gigamail.core.data_paths.app_root", lambda: tmp_path)
    started = _a_watcher_is_due(monkeypatch)
    monkeypatch.setattr(rules_api, "_pid_alive", lambda pid: False)
    store.kv_set_many({"watch_pid": "999999", rules_api.STARTED_AT_KEY: str(time.time())})
    assert rules_api.watch_autostart() == _Proc.pid
    assert len(started) == 1


def test_while_another_process_decides_this_one_starts_nothing(store, monkeypatch, tmp_path):
    other = _holder(tmp_path, 3.0)      # before Popen is replaced below
    started = _a_watcher_is_due(monkeypatch)
    real = process_lock.held
    monkeypatch.setattr(process_lock, "held", lambda name, timeout=30.0: real(name, timeout=0.2))
    try:
        assert rules_api.watch_autostart() is None
        assert started == []
    finally:
        other.kill()
        other.wait(20)


def test_a_spawned_watcher_is_told_it_was_not_started_by_hand(store, monkeypatch, tmp_path):
    monkeypatch.setattr("gigamail.core.data_paths.app_root", lambda: tmp_path)
    started = _a_watcher_is_due(monkeypatch)
    rules_api.watch_autostart()
    assert started[0][1].get("GIGAMAIL_WATCH_SPAWNED") == "1"


# ── Stop holds ───────────────────────────────────────────────────────

class _Watcher:
    ran = 0

    def __init__(self, interval=60, verbose=False):
        pass

    def run(self, once=False):
        _Watcher.ran += 1


@pytest.fixture()
def watcher(monkeypatch):
    import gigamail.watcher
    _Watcher.ran = 0
    monkeypatch.setattr(gigamail.watcher, "Watcher", _Watcher)
    return _Watcher


@pytest.fixture()
def spawned(monkeypatch):
    monkeypatch.setenv("GIGAMAIL_WATCH_SPAWNED", "1")


def test_a_watcher_started_by_gigamail_never_lifts_a_stop_and_leaves(store, watcher, spawned, capsys):
    """Stop pressed while the login start was bringing a watcher up: that
    watcher used to clear the flag as it started, and ran."""
    store.kv_set(rules_api.USER_STOPPED_KEY, "1")
    assert cli.main(["watch"]) == 0
    assert store.kv_get(rules_api.USER_STOPPED_KEY, "0") == "1"
    assert watcher.ran == 0
    assert "stopped by the user" in capsys.readouterr().out


def test_one_started_by_gigamail_with_no_stop_in_place_runs(store, watcher, spawned):
    assert cli.main(["watch"]) == 0
    assert watcher.ran == 1


def test_one_started_by_hand_lifts_the_stop_as_before(store, watcher, monkeypatch):
    monkeypatch.delenv("GIGAMAIL_WATCH_SPAWNED", raising=False)
    store.kv_set(rules_api.USER_STOPPED_KEY, "1")
    assert cli.main(["watch"]) == 0
    assert store.kv_get(rules_api.USER_STOPPED_KEY, "0") == "0"
    assert watcher.ran == 1


def test_a_running_watcher_that_outlived_a_stop_leaves_at_its_next_tick(store):
    assert process_state.should_yield(60) == ""
    store.kv_set(rules_api.USER_STOPPED_KEY, "1")
    assert process_state.should_yield(60) == "stopped by the user"


def test_the_login_start_starts_nothing_after_a_stop(store, monkeypatch):
    started = _a_watcher_is_due(monkeypatch)
    store.kv_set(rules_api.USER_STOPPED_KEY, "1")
    assert cli.main(["watch-ensure"]) == 0
    assert started == []
