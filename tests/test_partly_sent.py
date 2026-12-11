"""A mail the SMTP server accepted for some recipients and refused for
others went out, but not to everyone: every place that reports an
approval says so, instead of "Done"."""
from types import SimpleNamespace

import pytest

from gigamail import cli, completion, consent, policy

PARTIAL = {"provider": "smtp", "requested": 2, "accepted": 1,
           "accepted_recipients": ["mario.rossi@example.com"],
           "refused": {"anna.bianchi@example.com": {"code": 550, "message": "5.1.1 no such user"}}}


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    from gigamail.core import accounts
    account = {"id": 1, "email": "owner@example.com"}
    monkeypatch.setattr(accounts, "get_active_account", lambda: account)
    monkeypatch.setattr(accounts, "get_account_by_id", lambda aid: account)
    monkeypatch.setattr(policy, "user_lang", lambda: "en")
    policy.set_store(policy.ApprovalStore(tmp_path / "approvals.db"))
    monkeypatch.setattr(cli, "_hide_own_console", lambda: None)
    yield
    policy.set_store(None)


def _sent(provider_result):
    """A request approved and sent, with what the provider answered."""
    args = {"to": "mario.rossi@example.com", "cc": ["anna.bianchi@example.com"],
            "subject": "Offer", "body": "Hello"}
    rid = policy.store().create("send_mail", args, {"to": args["to"], "subject": "Offer", "body": "Hello"})
    store = policy.store()
    assert store.approve(rid, by="test", verified=True)
    assert store.consume_approved(rid, "send_mail")
    store.record_outcome(rid, "ok", provider_result)
    return rid


def test_the_report_names_the_refused_recipients():
    rid = _sent(PARTIAL)
    report = completion._report(rid, "agent")
    assert report["outcome"] == "ok"
    assert report["refused"] == ["anna.bianchi@example.com"]
    assert "anna.bianchi@example.com" in completion.partly_sent(report)


def test_every_recipient_accepted_says_nothing_more():
    rid = _sent({**PARTIAL, "accepted": 2, "refused": {}})
    report = completion._report(rid, "agent")
    assert report["refused"] == [] and completion.partly_sent(report) == ""
    # a provider that does not answer per recipient (Microsoft 365)
    assert completion.refused_recipients({"provider": "graph"}) == []
    assert completion.refused_recipients(None) == []


def test_the_notification_says_sent_only_in_part(monkeypatch):
    args = {"to": "mario.rossi@example.com", "subject": "Offer", "body": "Hello"}
    rid = policy.store().create("send_mail", args, {"to": args["to"], "subject": "Offer", "body": "Hello"})
    shown = []
    monkeypatch.setattr(cli, "_notify_outcome", shown.append)
    monkeypatch.setattr(consent, "require_human", lambda reason: True)
    monkeypatch.setattr(completion, "complete", lambda r: {
        "status": policy.EXECUTED, "outcome": "ok", "refused": ["anna.bianchi@example.com"]})
    assert cli._decide_from_notification("approve", rid) == 0
    assert len(shown) == 1
    assert "Sent only in part" in shown[0] and "anna.bianchi@example.com" in shown[0]
    assert not shown[0].startswith("Done")


def test_the_command_line_names_them(monkeypatch, capsys):
    args = {"to": "mario.rossi@example.com", "subject": "Offer", "body": "Hello"}
    rid = policy.store().create("send_mail", args, {"to": args["to"], "subject": "Offer", "body": "Hello"})
    monkeypatch.setattr(consent, "require_human", lambda reason: True)
    monkeypatch.setattr(completion, "complete", lambda r: {
        "status": policy.EXECUTED, "outcome": "ok", "refused": ["anna.bianchi@example.com"]})
    assert cli.cmd_approvals_approve(SimpleNamespace(request_id=rid)) == 0
    assert "anna.bianchi@example.com" in capsys.readouterr().out


def test_telegram_says_sent_only_in_part(monkeypatch):
    from gigamail.watcher import telegram as tg_watcher
    monkeypatch.setattr(completion, "complete", lambda r: {
        "status": policy.EXECUTED, "outcome": "ok", "refused": ["anna.bianchi@example.com"]})
    said = []
    tg = SimpleNamespace(send=lambda text, *a, **kw: said.append(text))
    tg_watcher._complete_agent_request(tg, "req_1")
    assert len(said) == 1
    assert "Sent only in part" in said[0] and "anna.bianchi@example.com" in said[0]
    assert "Done" not in said[0]
