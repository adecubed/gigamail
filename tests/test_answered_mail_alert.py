"""The mail the user has just answered is not a reply to that answer.

A client wrote, the user answered from the notification within minutes, and
a "the client replied" alert came a moment later for the same mail: the
answer opens the thread, and the watcher then found in the inbox the very
mail that had been answered. It was left out only by its age, over five
minutes."""
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from gigamail import policy, server
from gigamail.core import accounts, appointments, extensions, mail_router
from gigamail.watcher import approvals

CLIENT = "mario.rossi@example.com"
SUBJECT = "Via Roma 10"


def _mail(mid, text="Thanks, I will think about it", minutes_ago=2.0):
    when = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    return {"id": mid, "subject": SUBJECT, "body_text": text,
            "from": {"emailAddress": {"address": CLIENT, "name": "Mario Rossi"}},
            "receivedDateTime": when.isoformat()}


class Sent(list):
    """What was sent, and the account it was sent from."""
    account = None


@pytest.fixture()
def world(tmp_path, monkeypatch, appointments_on):
    policy.set_store(policy.ApprovalStore(tmp_path / "approvals.db"))
    appointments.set_store(appointments.AppointmentStore(tmp_path / "a.db"))
    assert extensions.enabled("appointments")
    account = {"id": 2, "type": "imap", "email": "sales@office.example.com"}
    monkeypatch.setattr(accounts, "get_accounts", lambda: [account])
    monkeypatch.setattr(mail_router, "_account", lambda aid=None: account)
    monkeypatch.setattr(mail_router, "get_message", lambda *a, **kw: _mail("70"))
    monkeypatch.setattr(mail_router, "_close_reply_cards", lambda *a: None)
    monkeypatch.setattr(server, "_approved_mail_account", lambda a: a["account_id"])
    sent = Sent()
    sent.account = account
    monkeypatch.setattr(mail_router, "_send_backend",
                        lambda **kw: sent.append(kw) or {"success": True})
    monkeypatch.setattr(appointments, "dalla_mail_async", lambda *a: False)
    yield sent
    policy.set_store(None)
    appointments.set_store(None)


ARGS = {"account_id": 2, "message_id": "70", "subject": f"Re: {SUBJECT}",
        "body": "Of course.", "folder": "INBOX"}


def _by_the_watcher(args):
    rid = policy.store().create("reply_mail", args, {}, ttl=600)
    policy.store().approve(rid, by="test")
    approvals._execute_reply(rid, args)


def _alerts(messages):
    got = []
    appointments.sweep(2, messages, avvisa=lambda row, m, *rest: got.append(m["id"]))
    return got


@pytest.mark.parametrize("send", [_by_the_watcher, server._exec_reply_mail],
                         ids=["watcher", "server"])
@pytest.mark.parametrize("args", [dict(ARGS, to=CLIENT), ARGS],
                         ids=["named recipient", "plain reply"])
def test_the_mail_just_answered_raises_no_alert(world, send, args):
    send(args)
    assert len(world) == 1
    assert _alerts([_mail("70")]) == []
    # What the client writes next does, and so does a mail that came in
    # together with the answered one and has had no answer.
    assert _alerts([_mail("72", minutes_ago=0), _mail("71"), _mail("70")]) == ["71", "72"]
    assert _alerts([_mail("72", minutes_ago=0), _mail("71"), _mail("70")]) == []


@pytest.mark.parametrize("send", [_by_the_watcher, server._exec_reply_mail],
                         ids=["watcher", "server"])
@pytest.mark.parametrize("args", [dict(ARGS, to=CLIENT), ARGS],
                         ids=["named recipient", "plain reply"])
def test_the_same_number_in_another_folder_is_another_mail(world, send, args):
    """An IMAP number is unique in its folder only: answering number 70 of
    Clients must not hide number 70 of the inbox, a reply of the client."""
    send(dict(args, folder="Clients"))
    assert _alerts([_mail("70", "Can we talk?", minutes_ago=0)]) == ["70"]


def test_a_microsoft_id_is_the_same_mail_in_every_folder(world):
    world.account["type"] = "microsoft"
    server._exec_reply_mail(dict(ARGS, to=CLIENT, folder="Clients"))
    assert _alerts([_mail("70")]) == []


@pytest.mark.parametrize("folder, alerts", [("INBOX", []), ("Clients", ["70"])])
def test_a_mail_answered_from_the_archive_counts_for_its_own_folder(
        world, monkeypatch, folder, alerts):
    monkeypatch.setattr(mail_router, "get_message", lambda *a, **kw: dict(
        _mail("arch-9"), provider_id="70", folder=folder))
    server._exec_reply_mail(dict(ARGS, message_id="arch-9", folder="inbox"))
    assert _alerts([_mail("70")]) == alerts


@pytest.mark.parametrize("folder, alerts", [("INBOX", []), ("Clients", ["70"])])
def test_an_answer_written_in_the_console_says_the_folder_too(
        world, monkeypatch, folder, alerts):
    from gigamail.http_api import mail as http_mail
    monkeypatch.setattr(http_mail, "_human_action",
                        lambda tool, args, prompt, run, **kw: run(args))
    monkeypatch.setattr(http_mail, "_save_address", lambda to: None)
    monkeypatch.setattr(http_mail.signature, "apply", lambda aid, body: body)
    http_mail.send_mail(http_mail.SendRequest(
        to=CLIENT, subject=f"Re: {SUBJECT}", body="Of course.", reply_to_id="70",
        answers_folder=folder, account_id=2), request=None)
    assert _alerts([_mail("70")]) == alerts


def test_a_mail_named_as_answered_is_still_sent_as_before(world):
    """Naming the mail does not turn a new mail into a provider's reply."""
    server._exec_reply_mail(dict(ARGS, to=CLIENT))
    assert world[0]["reply_to_id"] is None


def test_on_a_thread_already_followed_the_answered_mail_is_still_read(world):
    """There it is a real reply of the client and may confirm a time: the
    calendar must not miss it because the user was quick to answer."""
    appointments.segui(2, SUBJECT, CLIENT)
    server._exec_reply_mail(dict(ARGS, to=CLIENT))
    assert _alerts([_mail("70")]) == ["70"]


def test_a_reply_that_did_not_leave_follows_nothing(world, monkeypatch):
    monkeypatch.setattr(mail_router, "_send_backend", lambda **kw: {"success": False})
    server._exec_reply_mail(dict(ARGS, to=CLIENT))
    assert appointments.store().aperti(2) == []


def test_a_store_from_an_older_version_gets_the_column(tmp_path):
    path = tmp_path / "old.db"
    appointments.AppointmentStore(path)
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO appuntamenti (account_id, thread_key, event_id, stato,"
                 " inizio, fine, con, updated_at) VALUES (2,'k','','in_attesa','','','',1)")
    if "answered_id" in {r[1] for r in conn.execute("PRAGMA table_info(appuntamenti)")}:
        conn.execute("ALTER TABLE appuntamenti DROP COLUMN answered_id")
    conn.commit()
    conn.close()
    assert appointments.AppointmentStore(path).get(2, "k")["answered_id"] == ""
