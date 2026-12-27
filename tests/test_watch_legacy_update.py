"""The update that brings the watcher's lock, on a Linux AppImage.

An AppImage keeps each version in a folder of its own
(runtime/<version>/gigamail/src). The watcher started by the old version
goes on running from the old folder after the update: nothing changes
under it, so it never leaves by itself, it holds no lock, and it does not
know the Stop flag. Left alone, a Stop showed "stopped" until its next
heartbeat, and Stop followed by Start ran two watchers on the same rules.

Here: two runtime folders, a real process running the old one as
`python -m gigamail.cli watch`, the same rules database, and the new
version's code deciding about it.
"""
import os
import subprocess
import sys
import textwrap
import time

import pytest

from gigamail.core import process_lock
from gigamail.core import rules as rules_mod
from gigamail.http_api import rules as rules_api

pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"),
                                reason="per-version runtime folders are the AppImage's")

OLD_STAMP = "311-1700000000000000000"

# What the old version's watcher does, as far as the new one can see: it
# beats (pid, heartbeat, its own code stamp), takes no lock, reads no Stop.
OLD_WATCHER = textwrap.dedent('''
    import os, sqlite3, sys, time
    if __name__ == "__main__" and sys.argv[1:2] == ["watch"]:
        db = os.environ["OLD_RULES_DB"]
        print("old watcher up", flush=True)
        while True:
            with sqlite3.connect(db, timeout=10) as conn:
                for key, value in (("watch_pid", str(os.getpid())), ("watch_interval", "60"),
                                   ("watch_heartbeat", str(time.time())), ("watch_stamp", %r)):
                    conn.execute("INSERT OR REPLACE INTO kv (key, value) VALUES (?, ?)", (key, value))
            time.sleep(0.2)
''') % OLD_STAMP


@pytest.fixture()
def updated(tmp_path, monkeypatch):
    """runtime/0.6.10 with its watcher running, runtime/0.7.0 being this
    test process, one rules.db for both."""
    old_src = tmp_path / "runtime" / "0.6.10" / "gigamail" / "src"
    (old_src / "gigamail").mkdir(parents=True)
    (old_src / "gigamail" / "__init__.py").write_text("")
    (old_src / "gigamail" / "cli.py").write_text(OLD_WATCHER)
    (tmp_path / "runtime" / "0.7.0").mkdir()

    db = tmp_path / "rules.db"
    rules_mod.set_store(rules_mod.RuleStore(db))
    monkeypatch.setattr(process_lock, "app_root", lambda: tmp_path)
    monkeypatch.setattr("gigamail.core.data_paths.app_root", lambda: tmp_path)
    monkeypatch.setattr(rules_api, "_archive_accounts", lambda: 1)
    rules_api._SPAWNED.clear()
    rules_api._SPAWNED_AT.clear()

    old = subprocess.Popen(
        [sys.executable, "-u", "-m", "gigamail.cli", "watch", "--verbose", "--interval", "60"],
        cwd=str(tmp_path), stdout=subprocess.PIPE, text=True,
        env={"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(old_src), "OLD_RULES_DB": str(db)})
    assert old.stdout.readline().strip() == "old watcher up"
    # The old watcher is this test's child: once ended it stays a zombie
    # until the test collects it, and would look alive for the whole wait.
    real_alive = rules_api._pid_alive
    monkeypatch.setattr(rules_api, "_pid_alive",
                        lambda pid: old.poll() is None if pid == old.pid else real_alive(pid))
    deadline = time.time() + 10
    while not rules_api._watch_state()["running"] and time.time() < deadline:
        time.sleep(0.05)
    yield old
    old.kill()
    old.wait(20)
    rules_api._SPAWNED.clear()
    rules_api._SPAWNED_AT.clear()
    rules_mod.set_store(None)


class _New:
    """The new version's watcher, as started by the console."""
    pid = os.getpid()

    def poll(self):
        return None


def _count_starts(monkeypatch):
    started = []
    real = subprocess.Popen

    def popen(argv, **kw):
        if "gigamail.cli" in argv and "watch" in argv:
            started.append(argv)
            return _New()
        return real(argv, **kw)

    monkeypatch.setattr(subprocess, "Popen", popen)
    return started


def _gone(proc, seconds=15):
    try:
        proc.wait(seconds)
        return True
    except subprocess.TimeoutExpired:
        return False


def test_the_old_watcher_is_seen_running_with_no_lock(updated):
    st = rules_api._watch_state()
    assert st["running"] is True and st["pid"] == updated.pid and st["code_stamp"] == OLD_STAMP
    assert process_lock.is_held(rules_api.WATCHER_ALIVE_LOCK) is False
    assert rules_api._is_watcher_process(updated.pid) is True
    assert rules_api._legacy_watcher(st) == updated.pid


def test_stop_ends_it_and_it_stays_stopped(updated, monkeypatch):
    monkeypatch.setattr(rules_api, "_who", lambda: "test", raising=False)
    after = rules_api.watch_stop()
    assert _gone(updated), "the old watcher is still running after Stop"
    assert after["running"] is False
    time.sleep(1.0)                                   # several of its heartbeats
    assert rules_api._watch_state()["running"] is False


def test_stop_then_start_leaves_one_watcher(updated, monkeypatch):
    monkeypatch.setattr(rules_api, "_who", lambda: "test", raising=False)
    started = _count_starts(monkeypatch)
    rules_api.watch_stop()
    rules_api.watch_start()
    assert _gone(updated), "the old watcher runs next to the new one"
    assert len(started) == 1


def test_the_guard_replaces_it_with_one_new_watcher(updated, monkeypatch):
    started = _count_starts(monkeypatch)
    assert rules_api.watch_autostart() == _New.pid
    assert _gone(updated)
    assert len(started) == 1
    assert rules_api.watch_autostart() is None        # the new one is starting: not a second
    assert len(started) == 1


def test_start_alone_does_not_put_a_second_one_next_to_it(updated, monkeypatch):
    monkeypatch.setattr(rules_api, "_who", lambda: "test", raising=False)
    started = _count_starts(monkeypatch)
    assert rules_api.watch_start()["running"] is True
    assert started == []
    assert updated.poll() is None


def test_when_it_cannot_be_named_nothing_is_ended_and_nothing_is_started(updated, monkeypatch):
    """Its command line cannot be read: it is not ended on its pid, and
    what the store says about it is kept, so that neither Start nor the
    guard starts a second watcher while it lives."""
    monkeypatch.setattr(rules_api, "_who", lambda: "test", raising=False)
    monkeypatch.setattr(rules_api, "_process_command_line", lambda pid: "")
    ended = []
    monkeypatch.setattr(rules_api, "_stop_watch_process", lambda pid: ended.append(pid))
    started = _count_starts(monkeypatch)

    after = rules_api.watch_stop()
    assert after["running"] is True and ended == []
    time.sleep(0.6)
    assert rules_api._watch_state()["running"] is True          # not "stopped" for a heartbeat
    rules_mod.store().kv_set(rules_api.USER_STOPPED_KEY, "0")
    assert rules_api.watch_start()["running"] is True
    assert rules_api.watch_autostart() is None
    assert started == [] and ended == []
    assert updated.poll() is None


def test_a_program_that_is_not_a_watcher_is_never_named_as_one():
    stranger = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        assert rules_api._is_watcher_process(stranger.pid) is False
        assert rules_api._is_watcher_process(os.getpid()) is False       # pytest itself
    finally:
        stranger.kill()
        stranger.wait(20)
    assert rules_api._is_watcher_process(stranger.pid) is False          # gone


def test_only_a_command_line_that_runs_the_watch_command_counts(monkeypatch):
    for line, expected in [
        ("/opt/GigaMail/python3 -u -m gigamail.cli watch --verbose --interval 60", True),
        ("C:\\\\GigaMail\\\\python.exe -u -m gigamail.cli watch --interval 45", True),
        ("/usr/bin/python3 -m gigamail.cli index", False),
        ("/usr/bin/python3 -c from gigamail.http_api import main; main()", False),
        ("watch -n 1 ls", False),
        ("vim gigamail.cli notes-on-watch.txt", False),
        ("", False),
    ]:
        monkeypatch.setattr(rules_api, "_process_command_line", lambda pid, line=line: line)
        assert rules_api._is_watcher_process(4242) is expected, line
