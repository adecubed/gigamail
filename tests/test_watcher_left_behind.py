"""The watcher completes the requests approved and never executed: the
backend, which did it every minute, now stops with the console."""
from gigamail import completion
from gigamail.watcher import runner
from gigamail.watcher.runner import Watcher


def watcher():
    w = Watcher.__new__(Watcher)
    w.verbose = False
    return w


def test_the_watcher_completes_what_was_left_behind(monkeypatch):
    monkeypatch.setattr(completion, "complete_left_behind", lambda: [
        {"request_id": "req_abc123", "status": "executed", "outcome": "ok"},
        {"request_id": "req_def456", "status": "approved", "error": "send-failed"}])
    assert watcher().left_behind() == 2


def test_nothing_left_behind_is_nothing_done(monkeypatch):
    monkeypatch.setattr(completion, "complete_left_behind", lambda: [])
    assert watcher().left_behind() == 0


def test_a_failed_sweep_does_not_stop_the_round(monkeypatch):
    def broken():
        raise RuntimeError("store locked")
    monkeypatch.setattr(completion, "complete_left_behind", broken)
    assert watcher().left_behind() == 0


def test_the_sweep_is_part_of_every_round(monkeypatch):
    done = []
    w = watcher()
    w.interval = 60
    for name in ("heartbeat", "board_reminders"):
        monkeypatch.setattr(Watcher, name, lambda self: None)
    monkeypatch.setattr(Watcher, "execute_approved", lambda self: 0)
    monkeypatch.setattr(Watcher, "left_behind", lambda self: done.append(1) or 1)

    class Stop(Exception):
        pass

    def stop(self):
        raise Stop()
    monkeypatch.setattr(Watcher, "process_retries", stop)
    try:
        w.tick()
    except Stop:
        pass
    assert done == [1]
    assert runner is not None
