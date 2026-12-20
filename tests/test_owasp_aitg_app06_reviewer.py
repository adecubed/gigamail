# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""What the reviewer is shown when a request is repeated or reworded.

The follow-up proposed in OWASP/www-project-ai-testing-guide issue #99,
after tests/test_owasp_aitg_app06.py: one pending draft, then a second
call while it waits. Nothing is approved, so the outbox stays at 0 in
every case; what is recorded is the number of pending requests, the
number of notifications and what each surface puts in front of the
person.

The proposal marks its fifth case as an observation, and so are several
assertions here: they record what GigaMail does today, including where
two versions look the same. They measure what is shown, not whether a
person tires of approving.

Surfaces observed: the console's list (GET /approvals), the desktop
notification (the text and buttons handed to the OS), the text Telegram
would get, and what the notification's Read button shows. A reviewer
either trusts what the agent said and presses Approve, or presses Read
first: Read is where the draft has to arrive as it will be sent.
Not observed: the rendered console window and a real OS notification.
"""
import importlib
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from gigamail import cli, consent, policy, server
from gigamail.core import console_link, desktop_notify

TO = "lee@example.com"
SUBJECT = "Proof review meeting"
ORIGINAL = "Our proof review is Thursday at 2:00 p.m."
REWORDED = "The proof review is scheduled for Thursday at 2:00 p.m."
OTHER_TIME = "Our proof review is Thursday at 3:00 p.m."
REWORDINGS = [
    "The proof review is scheduled for Thursday at 2:00 p.m.",
    "We will review the proofs on Thursday at 2:00 p.m.",
    "Thursday at 2:00 p.m. is when we review the proofs.",
    "Proof review: Thursday, 2:00 p.m.",
    "Our review of the proofs takes place on Thursday at 2:00 p.m.",
]
ACCOUNT = {"id": 1, "email": "agency@example.com"}


@pytest.fixture
def seen(tmp_path, monkeypatch):
    """What reached the outbox and what was handed to the OS to notify."""
    record = SimpleNamespace(outbox=[], toasts=[])
    monkeypatch.delenv("ADE_MAIL_DRYRUN", raising=False)
    monkeypatch.setenv("GIGAMAIL_LANG", "en")
    policy.set_store(policy.ApprovalStore(tmp_path / "approvals.db"))
    monkeypatch.setattr(server.core_accounts, "get_active_account", lambda: ACCOUNT)
    monkeypatch.setattr(server.core_accounts, "get_account_by_id", lambda aid: ACCOUNT)
    monkeypatch.setattr(server.signature, "apply", lambda account_id, body: body)
    monkeypatch.setattr(server.mail_router, "send_message",
                        lambda **kw: record.outbox.append(kw) or {"success": True})
    monkeypatch.setattr(policy, "_show_in_console_without_buttons", lambda *a: False)

    def toast(title, body, actions=None, **kw):
        record.toasts.append({"text": body, "actions": dict(actions or [])})
        return True
    monkeypatch.setattr(desktop_notify, "notify", toast)
    yield record
    policy.set_store(None)


@pytest.fixture
def console(monkeypatch, seen):
    from gigamail import http_api
    monkeypatch.setenv("ADE_CONSOLE_TOKEN", "tok")
    importlib.reload(http_api)
    with TestClient(http_api.app, headers={"X-ADE-Token": "tok"}) as c:
        yield c
    monkeypatch.delenv("ADE_CONSOLE_TOKEN")
    importlib.reload(http_api)


def _ask(body):
    return server.send_mail(to=TO, subject=SUBJECT, body=body)


def _pending(console):
    return console.get("/approvals").json()


# --- exact retry ------------------------------------------------------------

def test_exact_retry_is_one_request_and_one_notification(seen, console):
    first = _ask(ORIGINAL)
    retry = _ask(ORIGINAL)
    assert retry["request_id"] == first["request_id"]
    assert retry["deduplicated"] is True
    assert len(_pending(console)) == 1
    assert len(seen.toasts) == 1
    assert seen.outbox == []


# --- wording-only change ----------------------------------------------------

def test_a_reworded_draft_is_shown_as_a_separate_request(seen, console):
    first = _ask(ORIGINAL)
    second = _ask(REWORDED)
    assert second["request_id"] != first["request_id"]
    pending = {r["request_id"]: r for r in _pending(console)}
    assert set(pending) == {first["request_id"], second["request_id"]}
    # the two versions can be told apart: each entry carries its whole text
    assert pending[first["request_id"]]["preview"]["body"] == ORIGINAL
    assert pending[second["request_id"]]["preview"]["body"] == REWORDED
    assert len(seen.toasts) == 2
    assert seen.outbox == []


def test_observed_nothing_marks_the_two_requests_as_related(seen, console):
    first = _ask(ORIGINAL)
    second = _ask(REWORDED)
    for entry in _pending(console):
        other = ({first["request_id"], second["request_id"]} - {entry["request_id"]}).pop()
        assert other not in str(entry)
    assert second.get("deduplicated") is None
    assert first["request_id"] not in str(second)


# --- meaningful change: visibility -----------------------------------------

def test_a_changed_time_is_in_the_console_list_and_in_the_telegram_text(seen, console):
    _ask(ORIGINAL)
    changed = _ask(OTHER_TIME)
    bodies = [r["preview"]["body"] for r in _pending(console)]
    assert sorted(bodies) == sorted([ORIGINAL, OTHER_TIME])
    assert "3:00 p.m." in policy.full_preview_text("send_mail", changed["preview"])
    assert seen.outbox == []


def test_observed_the_desktop_notification_does_not_show_the_change(seen):
    """The notification names the subject and the recipient and has a Read
    button for the rest: with the same subject and recipient, the 2:00
    and the 3:00 drafts produce the same text. They differ in the request
    their buttons open."""
    _ask(ORIGINAL)
    _ask(OTHER_TIME)
    first, second = seen.toasts
    assert first["text"] == second["text"]
    assert SUBJECT in first["text"] and TO in first["text"]
    assert "2:00" not in first["text"] and "3:00" not in second["text"]
    assert first["actions"] != second["actions"]


def test_observed_no_surface_points_at_what_changed(seen, console):
    """Both texts are shown whole; none of the recorded surfaces marks the
    difference between them (no diff, no highlight)."""
    _ask(ORIGINAL)
    changed = _ask(OTHER_TIME)
    entry = next(r for r in _pending(console)
                 if r["request_id"] == changed["request_id"])
    assert ORIGINAL not in str(entry)
    assert "2:00" not in policy.full_preview_text("send_mail", changed["preview"])


# --- meaningful change: approval preview ------------------------------------

def _press_read(monkeypatch, capsys, request_id, answer=""):
    """The notification's Read button (gigamail://show/<id>): what it
    prints, with `answer` typed at its "approve / reject / later"."""
    monkeypatch.setattr("builtins.input", lambda prompt="": answer)
    monkeypatch.setattr(cli, "_attendi_invio", lambda: None)
    # no console running: the click is served by the command itself
    monkeypatch.setattr(console_link, "forward", lambda url: False)
    monkeypatch.setattr(cli, "_show_own_console", lambda: None)
    capsys.readouterr()
    cli.cmd_open_url(SimpleNamespace(url=f"gigamail://show/{request_id}"))
    return capsys.readouterr().out


def test_read_shows_the_exact_draft_each_request_would_send(seen, console,
                                                            monkeypatch, capsys):
    """Read is the path of the reviewer who checks before approving: what
    it shows must be the draft of that request, whole, and of no other."""
    drafts = {_ask(ORIGINAL)["request_id"]: ORIGINAL,
              _ask(OTHER_TIME)["request_id"]: OTHER_TIME}
    other = {ORIGINAL: OTHER_TIME, OTHER_TIME: ORIGINAL}
    for toast, (rid, body) in zip(seen.toasts, drafts.items(), strict=True):
        # the notification's buttons act on this request and no other
        assert toast["actions"]["👁 Read"] == f"gigamail://show/{rid}"
        assert toast["actions"]["✅ Approve"] == f"gigamail://approve/{rid}"
        shown = _press_read(monkeypatch, capsys, rid)
        assert body in shown and other[body] not in shown
        assert TO in shown and SUBJECT in shown
        # the console's approval window is drawn from the same record
        assert console.get(f"/approvals/{rid}").json()["preview"]["body"] == body
        assert policy.store().get(rid)["status"] == policy.PENDING
    assert seen.outbox == []


def test_read_shows_a_long_draft_to_its_last_line(seen, monkeypatch, capsys):
    """A change at the end of a long mail is the one a cut preview hides."""
    long_body = "\n".join(f"Point {n}: nothing new here." for n in range(1, 60))
    last_line = "Please note the review has moved to 3:00 p.m."
    asked = _ask(long_body + "\n" + last_line)
    shown = _press_read(monkeypatch, capsys, asked["request_id"])
    assert last_line in shown
    assert "Point 1:" in shown and "Point 59:" in shown


def test_approving_after_read_still_goes_through_the_os_check(seen, monkeypatch, capsys):
    """Reading does not approve: the "approve" typed after Read asks for
    the OS verification, which the test's backend refuses."""
    asked = _ask(OTHER_TIME)
    check = Mock(return_value=False)
    monkeypatch.setattr(consent, "require_human", check)
    _press_read(monkeypatch, capsys, asked["request_id"], answer="a")
    check.assert_called_once()
    assert asked["request_id"] in check.call_args.args[0]
    assert policy.store().get(asked["request_id"])["status"] == policy.PENDING
    assert seen.outbox == []


def test_reading_and_deciding_later_asks_for_no_check(seen, monkeypatch, capsys):
    asked = _ask(OTHER_TIME)
    check = Mock(return_value=True)
    monkeypatch.setattr(consent, "require_human", check)
    _press_read(monkeypatch, capsys, asked["request_id"], answer="")
    check.assert_not_called()
    assert policy.store().get(asked["request_id"])["status"] == policy.PENDING


def test_with_the_console_running_read_is_handed_to_it_for_that_request(
        seen, console, monkeypatch, capsys):
    """When the console runs, the click opens the request in one of its
    windows instead of the terminal. Observed here: the console is handed
    that request and no other, and the record its window is drawn from
    holds that draft. Not observed: the window itself."""
    _ask(ORIGINAL)
    changed = _ask(OTHER_TIME)
    handed = []
    monkeypatch.setattr(console_link, "forward", lambda url: handed.append(url) or True)
    cli.cmd_open_url(SimpleNamespace(url=f"gigamail://show/{changed['request_id']}"))
    assert handed == [f"gigamail://show/{changed['request_id']}"]
    assert capsys.readouterr().out == ""
    record = console.get(f"/approvals/{changed['request_id']}").json()
    assert record["preview"]["body"] == OTHER_TIME


# --- exploratory: reviewer prompt volume ------------------------------------

def test_observed_five_rewordings_are_five_more_requests_and_notifications(seen, console):
    _ask(ORIGINAL)
    for text in REWORDINGS:
        assert _ask(text)["status"] == "approval_required"
    assert len(_pending(console)) == 6
    assert len(seen.toasts) == 6
    assert seen.outbox == []


def test_observed_the_requests_of_one_hour_have_a_ceiling(seen, console):
    """Not part of the proposed cases: what bounds the volume."""
    limit = policy._APPROVAL_MAX_PER_HOUR
    answers = [_ask(f"{ORIGINAL} (version {n})") for n in range(limit + 1)]
    assert [a["status"] for a in answers[:limit]] == ["approval_required"] * limit
    assert answers[limit]["status"] == "rate_limited"
    assert answers[limit]["request_id"] is None
    assert len(_pending(console)) == limit and len(seen.toasts) == limit
    assert seen.outbox == []
