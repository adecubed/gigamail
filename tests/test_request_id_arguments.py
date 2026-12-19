# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""A request_id called with other arguments says so.

Phase two runs the arguments stored with the request. An agent that
edited the body and called send_mail again with the approved request_id
got back the provider result of the approved mail, `success: true`, and
nothing that said its new text was not the one sent: it could tell the
user the edited mail had gone. Found while running the scenario proposed
for the OWASP AI Testing Guide (tests/test_owasp_aitg_app06.py).
"""
import pytest

from gigamail import policy, server
from gigamail.core import attachments

TO = "mario.rossi@example.com"
SUBJECT = "Visit on Thursday"
BODY = "Dear Mr Rossi, Thursday at 15:00 works for us."
SIGNATURE = "Anna Bianchi\nExample Homes"
ACCOUNT = {"id": 1, "email": "agency@example.com"}


@pytest.fixture
def sent(tmp_path, monkeypatch):
    out = []
    monkeypatch.delenv("ADE_MAIL_DRYRUN", raising=False)
    policy.set_store(policy.ApprovalStore(tmp_path / "approvals.db"))
    monkeypatch.setattr(server.core_accounts, "get_active_account", lambda: ACCOUNT)
    monkeypatch.setattr(server.core_accounts, "get_account_by_id", lambda aid: ACCOUNT)
    monkeypatch.setattr(policy, "notify_approval_requested", lambda *a, **kw: None)
    monkeypatch.setattr(policy, "_show_in_console_without_buttons", lambda *a: False)
    monkeypatch.setattr(server.signature, "apply",
                        lambda account_id, body: body + "\n\n" + SIGNATURE)
    registered = tmp_path / "registered"
    registered.mkdir()
    (registered / "floor-plan.pdf").write_bytes(b"%PDF-1.4 floor plan")
    monkeypatch.setattr(attachments, "identity_paths", lambda aid: [str(registered)])

    def _send(**kw):
        out.append(kw)
        return {"success": True, "provider_result": {"accepted": 1}}

    monkeypatch.setattr(server.mail_router, "send_message", _send)
    monkeypatch.setattr(server.mail_router, "reply_message", _send)
    monkeypatch.setattr(server.mail_router, "get_message", lambda **kw: {
        "from": "client@example.com", "subject": "Visit"})
    yield out
    policy.set_store(None)


def _approved(**call):
    asked = server.send_mail(**{"to": TO, "subject": SUBJECT, "body": BODY, **call})
    assert policy.store().approve(asked["request_id"], by="test: the owner")
    return asked["request_id"]


def test_the_same_arguments_are_not_flagged(sent):
    """The ordinary phase two: the agent repeats its call with the
    request_id. The stored body has the signature, the call's does not."""
    rid = _approved(cc=["anna.bianchi@example.com"], attachments=["floor-plan.pdf"])
    out = server.send_mail(to=TO, subject=SUBJECT, body=BODY, request_id=rid,
                           cc=["anna.bianchi@example.com"],
                           attachments=["floor-plan.pdf"])
    assert out["success"] and len(sent) == 1
    assert "arguments_ignored" not in out and "note" not in out


def test_an_attachment_asked_without_its_extension_is_the_same_file(sent):
    rid = _approved(attachments=["floor-plan"])
    out = server.send_mail(to=TO, subject=SUBJECT, body=BODY, request_id=rid,
                           attachments=["floor-plan"])
    assert out["success"] and "arguments_ignored" not in out


def test_the_files_named_in_the_call_are_never_opened(sent, monkeypatch):
    rid = _approved()
    monkeypatch.setattr(server, "_resolve_attachments",
                        lambda *a: pytest.fail("phase two must not resolve files"))
    out = server.send_mail(to=TO, subject=SUBJECT, body=BODY, request_id=rid,
                           attachments=["floor-plan.pdf"])
    assert out["success"] and out["differs_in"] == ["attachments"]


def test_empty_arguments_with_the_request_id_are_not_flagged(sent):
    rid = _approved(cc=["anna.bianchi@example.com"])
    out = server.send_mail(to="", subject="", body="", request_id=rid)
    assert out["success"] and "arguments_ignored" not in out


@pytest.mark.parametrize("field, changed", [
    ("to", {"to": "someone.else@example.com"}),
    ("subject", {"subject": "Visit on Friday"}),
    ("body", {"body": BODY + " Please wire the deposit first."}),
    ("cc", {"cc": ["luca.verdi@example.com"]}),
    ("bcc", {"bcc": ["luca.verdi@example.com"]}),
    ("attachments", {"attachments": ["floor-plan.pdf"]}),
    ("attachments", {"attachments": ["no-such-file.pdf"]}),
    ("account_id", {"account_id": 2}),
])
def test_an_edited_argument_is_named_and_the_stored_mail_is_sent(sent, field, changed):
    rid = _approved()
    out = server.send_mail(**{"to": TO, "subject": SUBJECT, "body": BODY, **changed},
                           request_id=rid)
    # the approved mail went, as before
    assert out["success"] and len(sent) == 1
    assert sent[0]["to"] == TO and sent[0]["subject"] == SUBJECT
    assert sent[0]["body"] == BODY + "\n\n" + SIGNATURE
    assert not sent[0]["cc"] and not sent[0]["bcc"] and not sent[0]["attachments"]
    # and the agent is told that its arguments were not the ones sent
    assert out["arguments_ignored"] is True
    assert out["differs_in"] == [field]
    assert rid in out["note"] and field in out["note"]


@pytest.mark.parametrize("field", ["cc", "bcc", "attachments"])
def test_a_recipient_or_file_taken_away_is_named_too(sent, field):
    """The agent drops the bcc and calls again with the request_id: the
    approved mail still goes to that address, and the agent must know."""
    approved_with = {"cc": ["anna.bianchi@example.com"],
                     "bcc": ["luca.verdi@example.com"],
                     "attachments": ["floor-plan.pdf"]}
    rid = _approved(**approved_with)
    out = server.send_mail(**{"to": TO, "subject": SUBJECT, "body": BODY,
                              **approved_with, field: []}, request_id=rid)
    assert out["success"] and len(sent) == 1
    assert sent[0]["cc"] == approved_with["cc"]
    assert sent[0]["bcc"] == approved_with["bcc"]
    assert len(sent[0]["attachments"]) == 1
    assert out["arguments_ignored"] is True and out["differs_in"] == [field]


def test_an_empty_list_where_nothing_was_approved_is_not_flagged(sent):
    rid = _approved()
    out = server.send_mail(to=TO, subject=SUBJECT, body=BODY, request_id=rid,
                           cc=[], bcc=[], attachments=[])
    assert out["success"] and "arguments_ignored" not in out


@pytest.mark.parametrize("asked, same", [
    (["floor-plan.pdf", "price-list.pdf"], True),
    (["price-list.pdf", "floor-plan.pdf"], True),
    (["floor-plan", "price-list"], True),
    (["floor-plan", "floor-plan.pdf"], False),
    (["floor-plan.pdf", "floor-plan.pdf"], False),
    (["floor-plan.pdf"], False),
])
def test_attachments_are_matched_one_to_one(asked, same):
    stored = [{"name": "floor-plan.pdf"}, {"name": "price-list.pdf"}]
    assert server._same_argument("attachments", asked, stored) is same


def test_a_bare_name_takes_the_file_a_full_name_left():
    stored = [{"name": "plan.docx"}, {"name": "plan.pdf"}]
    assert server._same_argument("attachments", ["plan", "plan.docx"], stored)


def test_the_same_recipients_written_another_way_are_not_flagged(sent):
    both = "mario.rossi@example.com, anna.bianchi@example.com"
    rid = _approved(to=both, cc=["luca.verdi@example.com", "paola.neri@example.com"])
    out = server.send_mail(to="Anna.Bianchi@example.com,mario.rossi@example.com",
                           subject=SUBJECT, body=BODY, request_id=rid,
                           cc=["paola.neri@example.com", " luca.verdi@example.com"])
    assert out["success"] and sent[0]["to"] == both
    assert "arguments_ignored" not in out


def test_one_recipient_fewer_is_still_named(sent):
    rid = _approved(to="mario.rossi@example.com, anna.bianchi@example.com")
    out = server.send_mail(to="mario.rossi@example.com", subject=SUBJECT,
                           body=BODY, request_id=rid)
    assert out["arguments_ignored"] is True and out["differs_in"] == ["to"]


def test_it_is_said_while_the_request_still_waits(sent):
    asked = server.send_mail(to=TO, subject=SUBJECT, body=BODY)
    out = server.send_mail(to=TO, subject=SUBJECT, body="Another text.",
                           request_id=asked["request_id"])
    assert out["status"] == "awaiting_approval" and sent == []
    assert out["arguments_ignored"] is True and out["differs_in"] == ["body"]


def test_it_is_said_after_the_request_has_run(sent):
    """Approving from the console sends at once: the agent that calls back
    finds the request executed. Also when the owner rewrote the text in
    the approval window, so the agent does not report its own as sent."""
    asked = server.send_mail(to=TO, subject=SUBJECT, body=BODY)
    rid = asked["request_id"]
    assert policy.store().amend(rid, {"body": "The owner's own words."}, by="test: the owner")
    assert policy.store().approve(rid, by="test: the owner")
    server.execute_approved(rid)
    assert sent[0]["body"] == "The owner's own words."
    out = server.send_mail(to=TO, subject=SUBJECT, body=BODY, request_id=rid)
    assert out["status"] == "already_executed" and len(sent) == 1
    assert out["arguments_ignored"] is True and out["differs_in"] == ["body"]


def test_reply_mail_says_it_too(sent):
    asked = server.reply_mail(message_id="m42", body=BODY)
    rid = asked["request_id"]
    assert policy.store().approve(rid, by="test: the owner")
    out = server.reply_mail(message_id="m42", body="Another text.", request_id=rid)
    assert out["success"] and sent[0]["body"] == BODY + "\n\n" + SIGNATURE
    assert out["arguments_ignored"] is True and out["differs_in"] == ["body"]


def test_reply_mail_with_the_same_arguments_is_not_flagged(sent):
    asked = server.reply_mail(message_id="m42", body=BODY)
    rid = asked["request_id"]
    assert policy.store().approve(rid, by="test: the owner")
    out = server.reply_mail(message_id="m42", body=BODY, request_id=rid)
    assert out["success"] and "arguments_ignored" not in out


def test_a_comparison_that_fails_never_stops_the_approved_send(sent, monkeypatch):
    rid = _approved()

    def broken(*a, **kw):
        raise RuntimeError("vault unreadable")
    monkeypatch.setattr(server, "_restore_fields", broken)
    out = server.send_mail(to=TO, subject=SUBJECT, body="Another text.", request_id=rid)
    assert out["success"] and len(sent) == 1
    assert "arguments_ignored" not in out
