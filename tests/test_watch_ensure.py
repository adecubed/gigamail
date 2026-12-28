"""`gigamail watch-ensure`: what the app runs when the user logs in to the
computer, so the watcher works before anyone opens the console."""
from gigamail import cli
from gigamail.http_api import rules as rules_api


def _run(argv):
    return cli.main(argv)


def test_it_starts_a_watcher_that_is_due_and_says_so(monkeypatch, capsys):
    monkeypatch.setattr(rules_api, "watch_autostart", lambda reason="": 4321)
    assert _run(["watch-ensure"]) == 0
    assert "watcher started (pid 4321)" in capsys.readouterr().out


def test_with_nothing_due_it_starts_nothing_and_still_ends_well(monkeypatch, capsys):
    monkeypatch.setattr(rules_api, "watch_autostart", lambda reason="": None)
    assert _run(["watch-ensure"]) == 0
    assert "no watcher to start" in capsys.readouterr().out


def test_it_takes_the_backend_s_own_decision_not_one_of_its_own(monkeypatch):
    """No rules and no archive, or a Stop the user pressed: the guard does
    not start a watcher, and neither does the login start."""
    spawned = []
    monkeypatch.setattr(rules_api, "_spawn_watch", lambda interval: spawned.append(interval) or 1)
    monkeypatch.setattr(rules_api, "_watch_state", lambda: {
        "running": False, "active_rules": 0, "archive_accounts": 0})
    assert _run(["watch-ensure"]) == 0
    assert spawned == []


def test_the_audit_trail_says_the_login_started_it_not_the_backend(monkeypatch):
    seen = []
    monkeypatch.setattr(rules_api, "watch_autostart", lambda reason="backend start": seen.append(reason))
    _run(["watch-ensure"])
    assert seen == ["login start"]


def test_the_reason_reaches_the_audit_line(monkeypatch):
    audited = []
    monkeypatch.setattr(rules_api.policy, "audit",
                        lambda kind, target, outcome, detail="": audited.append((outcome, detail)))
    monkeypatch.setattr(rules_api, "_watch_state", lambda: {
        "running": False, "pid": None, "code_stamp": "", "active_rules": 1, "archive_accounts": 1})
    monkeypatch.setattr(rules_api, "_stop_live_watcher", lambda: True)
    monkeypatch.setattr(rules_api, "_spawn_watch", lambda interval: 777)
    assert rules_api.watch_autostart(reason="login start") == 777
    assert ("watch_autostarted", "login start") in audited
    audited.clear()
    assert rules_api.watch_autostart() == 777
    assert ("watch_autostarted", "backend start") in audited
