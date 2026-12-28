"""A backend that exits waits for the guard's round: its sweep sends mail,
and its thread is a daemon one."""
import threading
import time

import pytest

from gigamail import completion
from gigamail.http_api import rules as rules_api


@pytest.fixture()
def guard(monkeypatch):
    monkeypatch.setattr(rules_api, "watch_autostart", lambda *a, **kw: None)
    yield
    rules_api.stop_watch_guard(timeout=5)
    monkeypatch.setattr(rules_api, "_guard_thread", None)


def test_stopping_waits_for_a_send_in_progress(guard, monkeypatch):
    started, finished = threading.Event(), []

    def slow_sweep():
        started.set()
        time.sleep(0.4)            # the provider is sending
        finished.append("sent")
        return []
    monkeypatch.setattr(completion, "complete_left_behind", slow_sweep)
    rules_api.start_watch_guard(interval=60)
    assert started.wait(5)
    assert rules_api.stop_watch_guard(timeout=5) is True
    assert finished == ["sent"]


def test_no_new_sweep_starts_once_asked_to_stop(guard, monkeypatch):
    sweeps = []
    monkeypatch.setattr(completion, "complete_left_behind", lambda: sweeps.append(1) or [])
    rules_api.start_watch_guard(interval=0.05)
    time.sleep(0.2)
    rules_api.ask_watch_guard_to_stop()
    assert rules_api.stop_watch_guard(timeout=5) is True
    seen = len(sweeps)
    time.sleep(0.2)
    assert seen >= 1 and len(sweeps) == seen


def test_a_sweep_that_does_not_end_is_reported_not_waited_for_ever(guard, monkeypatch):
    release = threading.Event()
    monkeypatch.setattr(completion, "complete_left_behind", lambda: release.wait(10) and [])
    rules_api.start_watch_guard(interval=60)
    time.sleep(0.1)
    assert rules_api.stop_watch_guard(timeout=0.2) is False
    release.set()


def test_stopping_a_guard_that_never_started_is_nothing(monkeypatch):
    monkeypatch.setattr(rules_api, "_guard_thread", None)
    assert rules_api.stop_watch_guard(timeout=1) is True
