"""A reply waiting for approval, and a thread that moved meanwhile.

The draft is frozen when it is requested; a request saved for later can
wait days. Before it is approved, the mails that arrived in its thread
since then are shown, and new mails from others hold Approve back until
they are read (core/thread_drift).
"""
import importlib
import time
from datetime import datetime, timezone
from email.utils import format_datetime

import pytest
from fastapi.testclient import TestClient

from gigamail import policy
from gigamail.core import thread_drift


@pytest.fixture(autouse=True)
def isolated_store(tmp_path):
    policy.set_store(policy.ApprovalStore(tmp_path / "approvals.db"))
    yield
    policy.set_store(None)


def _graph_date(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _imap_date(ts):
    return format_datetime(datetime.fromtimestamp(ts, tz=timezone.utc))


def _from(addr, name=""):
    return {"emailAddress": {"address": addr, "name": name}}


class FakeMail:
    """The two calls thread_drift makes, on an invented mailbox."""

    def __init__(self, inbox, sent=(), bodies=None, own="me@example.com", fail=False):
        self.inbox, self.sent = list(inbox), list(sent)
        self.bodies = bodies or {}
        self.own = own
        self.fail = fail
        self.reads = []

    def _account(self, account_id=None):
        return {"id": 1, "email": self.own}

    def get_message(self, account_id=None, message_id="", folder=""):
        if self.fail:
            raise ConnectionError("server down")
        self.reads.append(message_id)
        if message_id == "orig":
            return {"id": "orig", "subject": "Offer for Via Roma 10",
                    "from": _from("mario.rossi@example.com", "Mario Rossi")}
        return {"id": message_id, "body": self.bodies.get(message_id, "")}

    def get_messages(self, account_id=None, folder="inbox", top=20):
        if self.fail:
            raise ConnectionError("server down")
        return [dict(m) for m in (self.sent if folder == "sent" else self.inbox)]


def _reply_request(saved_ago=3700):
    rid = policy.store().create(
        "reply_mail",
        {"message_id": "orig", "account_id": 1, "folder": "inbox", "body": "Yes, Monday works."},
        {"replying_to": {"from": "mario.rossi@example.com", "subject": "Offer for Via Roma 10"},
         "body": "Yes, Monday works."})
    # drafted a little over an hour ago
    with policy.store()._conn() as conn:
        conn.execute("UPDATE approvals SET created_at=? WHERE request_id=?",
                     (time.time() - saved_ago, rid))
    return policy.store().get(rid)


def _moved_mailbox():
    now = time.time()
    return FakeMail(
        inbox=[
            {"id": "orig", "subject": "Offer for Via Roma 10",
             "from": _from("mario.rossi@example.com"), "receivedDateTime": _graph_date(now - 7200)},
            # after the draft, same correspondent, same thread
            {"id": "n1", "subject": "Re: Offer for Via Roma 10", "from": _from("mario.rossi@example.com", "Mario Rossi"),
             "receivedDateTime": _graph_date(now - 600), "bodyPreview": "Monday is no longer possible, can we do Tuesday?"},
            # after the draft, someone else, unrelated
            {"id": "x1", "subject": "Newsletter", "from": _from("news@example.com"),
             "receivedDateTime": _graph_date(now - 300)},
            # before the draft: already known when it was written
            {"id": "old", "subject": "Re: Offer for Via Roma 10", "from": _from("mario.rossi@example.com"),
             "receivedDateTime": _graph_date(now - 5000)},
        ],
        sent=[
            # the person answered from their phone meanwhile
            {"id": "s1", "subject": "RE: Offer for Via Roma 10", "from": _from("me@example.com"),
             "receivedDateTime": _graph_date(now - 400)},
        ])


def test_new_mails_from_the_correspondent_are_found_with_their_text():
    drift = thread_drift.check(_reply_request(), mail=_moved_mailbox())
    assert drift["checked"] is True
    assert [e["id"] for e in drift["new"]] == ["n1"]
    assert drift["new"][0]["from_name"] == "Mario Rossi"
    assert "Tuesday" in drift["new"][0]["preview"]
    # what the person wrote is shown, and does not hold anything back
    assert [e["id"] for e in drift["own"]] == ["s1"] and drift["own"][0]["own"] is True
    assert drift["token"]


def test_a_mail_from_the_same_person_on_another_subject_counts():
    now = time.time()
    mail = FakeMail(inbox=[{"id": "n2", "subject": "One more thing", "from": _from("Mario.Rossi@example.com"),
                            "receivedDateTime": _graph_date(now - 60)}])
    drift = thread_drift.check(_reply_request(), mail=mail)
    assert [e["id"] for e in drift["new"]] == ["n2"]


def test_imap_lists_no_preview_so_the_mail_is_read():
    now = time.time()
    mail = FakeMail(
        inbox=[{"id": "77", "subject": "R: Offer for Via Roma 10", "from": _from("mario.rossi@example.com"),
                "receivedDateTime": _imap_date(now - 60), "bodyPreview": "", "folder": "INBOX"}],
        bodies={"77": "Found the papers, no need to send them."})
    drift = thread_drift.check(_reply_request(), mail=mail)
    assert drift["new"][0]["preview"] == "Found the papers, no need to send them."
    assert "77" in mail.reads


def test_an_own_mail_in_the_inbox_does_not_hold_back():
    now = time.time()
    mail = FakeMail(inbox=[{"id": "c1", "subject": "Re: Offer for Via Roma 10", "from": _from("me@example.com"),
                            "receivedDateTime": _graph_date(now - 60)}])
    drift = thread_drift.check(_reply_request(), mail=mail)
    assert drift["new"] == [] and [e["id"] for e in drift["own"]] == ["c1"]
    assert thread_drift.holds_back(drift) is False


def test_nothing_new_nothing_held():
    drift = thread_drift.check(_reply_request(), mail=FakeMail(inbox=[]))
    assert drift == {"checked": True, "new": [], "own": [], "token": ""}
    assert thread_drift.holds_back(drift) is False


def test_a_failed_lookup_never_holds_the_approval():
    drift = thread_drift.check(_reply_request(), mail=FakeMail(inbox=[], fail=True))
    assert drift["checked"] is False and "server down" in drift["error"]
    assert thread_drift.holds_back(drift) is False


def test_only_replies_are_checked():
    rid = policy.store().create("send_mail", {"to": "anna.bianchi@example.com"}, {"body": "hi"})
    mail = _moved_mailbox()
    assert thread_drift.check(policy.store().get(rid), mail=mail)["checked"] is False
    assert mail.reads == []


def test_reading_releases_the_approval_until_another_mail_arrives():
    mail = _moved_mailbox()
    rec = _reply_request()
    drift = thread_drift.check(rec, mail=mail)
    assert thread_drift.holds_back(drift) is True
    assert thread_drift.holds_back(drift, drift["token"]) is False
    # one more mail between reading and approving: asked again
    mail.inbox.append({"id": "n3", "subject": "Re: Offer for Via Roma 10",
                       "from": _from("mario.rossi@example.com"), "receivedDateTime": _graph_date(time.time() - 5)})
    again = thread_drift.check(rec, mail=mail)
    assert thread_drift.holds_back(again, drift["token"]) is True


def test_only_a_reply_that_waited_is_worth_a_look():
    now = time.time()
    assert thread_drift.worth_checking(_reply_request(saved_ago=3700), now=now) is True
    fresh = _reply_request(saved_ago=60)
    assert thread_drift.worth_checking(fresh, now=now) is False
    # saved for later: looked at however recent
    policy.store().save_for_later(fresh["request_id"], by="test")
    assert thread_drift.worth_checking(policy.store().get(fresh["request_id"]), now=now) is True
    # decided: nothing to look at
    policy.store().reject(fresh["request_id"], by="test")
    assert thread_drift.worth_checking(policy.store().get(fresh["request_id"]), now=now) is False


def test_without_previews_no_mail_is_opened():
    now = time.time()
    mail = FakeMail(
        inbox=[{"id": "77", "subject": "R: Offer for Via Roma 10", "from": _from("mario.rossi@example.com"),
                "receivedDateTime": _imap_date(now - 60), "bodyPreview": "", "folder": "INBOX"}],
        bodies={"77": "Found the papers, no need to send them."})
    drift = thread_drift.check(_reply_request(), mail=mail, previews=False)
    assert [e["id"] for e in drift["new"]] == ["77"] and drift["new"][0]["preview"] == ""
    assert mail.reads == ["orig"]


def test_subject_prefixes_do_not_split_a_thread():
    assert thread_drift.normalize_subject("Re: FWD: R: Offer") == "offer"
    assert thread_drift.normalize_subject("AW: Offer  for  you") == "offer for you"
    assert thread_drift.normalize_subject("Re[2]: Offer") == "offer"


def test_text_for_telegram_and_cli():
    drift = thread_drift.check(_reply_request(), mail=_moved_mailbox())
    it = thread_drift.text(drift, it=True)
    en = thread_drift.text(drift, it=False)
    assert "1 mail" in it and "Tuesday" in it and "Tu —" in it
    assert en.startswith("⚠ 1 new message in the thread") and "You —" in en


# ── the console endpoint ─────────────────────────────────────────────

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ADE_CONSOLE_TOKEN", "tok")
    from gigamail import http_api
    importlib.reload(http_api)
    with TestClient(http_api.app, headers={"X-ADE-Token": "tok"}) as c:
        yield c
    monkeypatch.delenv("ADE_CONSOLE_TOKEN")
    importlib.reload(http_api)


@pytest.fixture
def moved(monkeypatch):
    mail = _moved_mailbox()
    real = thread_drift.check
    monkeypatch.setattr(thread_drift, "check", lambda rec, mail_=None, **kw: real(rec, mail=mail, **kw))
    from gigamail import consent
    monkeypatch.setattr(consent, "require_human", lambda reason: True)
    from gigamail.http_api import approvals
    monkeypatch.setattr(approvals, "complete_agent_request", lambda rid: {})
    return mail


def test_approve_is_refused_until_the_new_mails_are_shown(client, moved):
    rid = _reply_request()["request_id"]
    thread = client.get(f"/approvals/{rid}/thread").json()
    assert [e["id"] for e in thread["new"]] == ["n1"]

    r = client.post(f"/approvals/{rid}/approve")
    assert r.status_code == 409
    assert r.headers["X-GigaMail-Error"] == "thread_moved"
    assert policy.store().get(rid)["status"] == policy.PENDING

    r = client.post(f"/approvals/{rid}/approve", params={"seen_thread": thread["token"]})
    assert r.status_code == 200, r.text
    assert policy.store().get(rid)["status"] == policy.APPROVED


def test_a_stale_token_is_refused(client, moved):
    rid = _reply_request()["request_id"]
    token = client.get(f"/approvals/{rid}/thread").json()["token"]
    moved.inbox.append({"id": "n3", "subject": "Re: Offer for Via Roma 10",
                        "from": _from("mario.rossi@example.com"), "receivedDateTime": _graph_date(time.time() - 5)})
    r = client.post(f"/approvals/{rid}/approve", params={"seen_thread": token})
    assert r.status_code == 409


def test_a_reply_approved_soon_after_its_draft_is_not_looked_at(client, moved):
    rid = _reply_request(saved_ago=60)["request_id"]
    assert client.get(f"/approvals/{rid}/thread").json() == {"checked": False, "new": [], "own": [], "token": ""}
    r = client.post(f"/approvals/{rid}/approve")
    assert r.status_code == 200, r.text
    assert moved.reads == []


def test_approve_opens_no_mail_for_its_preview(client, moved):
    rid = _reply_request()["request_id"]
    moved.reads.clear()
    assert client.post(f"/approvals/{rid}/approve").status_code == 409
    assert moved.reads == ["orig"]


def test_a_lookup_that_breaks_never_holds_the_approval(client, moved, monkeypatch):
    def broken(rec, **kw):
        raise RuntimeError("unexpected")
    monkeypatch.setattr(thread_drift, "check", broken)
    rid = _reply_request()["request_id"]
    assert client.post(f"/approvals/{rid}/approve").status_code == 200


def test_a_send_is_approved_without_any_lookup(client, moved):
    rid = policy.store().create("send_mail", {"to": "anna.bianchi@example.com"}, {"body": "hi"})
    assert client.post(f"/approvals/{rid}/approve").status_code == 200
    assert moved.reads == []


# ── Telegram: the first tap shows the mails, the second approves ─────

class _TG:
    chat_id = 1

    def __init__(self):
        self.sent = []

    def send(self, text, buttons=None, html=False):
        self.sent.append(text)
        return True


class _RS:
    def __init__(self):
        self.kv = {}

    def kv_get(self, k, default=""):
        return self.kv.get(k, default)

    def kv_set(self, k, v):
        self.kv[k] = v

    def kv_delete(self, k):
        return self.kv.pop(k, None) is not None


def test_telegram_first_tap_shows_the_new_mails(monkeypatch):
    from gigamail.watcher import telegram
    mail = _moved_mailbox()
    real = thread_drift.check
    monkeypatch.setattr(thread_drift, "check", lambda rec, **kw: real(rec, mail=mail, **kw))
    rec = _reply_request()
    tg, rs = _TG(), _RS()
    assert telegram.thread_moved(tg, rec["request_id"], rec, rs) is True
    assert "Tuesday" in tg.sent[-1] and rec["request_id"] in tg.sent[-1]
    # second tap on the same mails: through, and the mark goes
    assert telegram.thread_moved(tg, rec["request_id"], rec, rs) is False
    assert rs.kv == {}
    # a new mail meanwhile: stopped again
    mail.inbox.append({"id": "n3", "subject": "Re: Offer for Via Roma 10",
                       "from": _from("mario.rossi@example.com"), "receivedDateTime": _graph_date(time.time() - 5)})
    assert telegram.thread_moved(tg, rec["request_id"], rec, rs) is True


def test_telegram_approves_a_recent_reply_in_one_tap(monkeypatch):
    from gigamail.watcher import telegram
    mail = _moved_mailbox()
    real = thread_drift.check
    monkeypatch.setattr(thread_drift, "check", lambda rec, **kw: real(rec, mail=mail, **kw))
    rec = _reply_request(saved_ago=60)
    tg, rs = _TG(), _RS()
    assert telegram.thread_moved(tg, rec["request_id"], rec, rs) is False
    assert tg.sent == [] and mail.reads == []


def test_cli_prints_the_new_mails(monkeypatch, capsys):
    from gigamail import cli
    mail = _moved_mailbox()
    real = thread_drift.check
    monkeypatch.setattr(thread_drift, "check", lambda rec, **kw: real(rec, mail=mail, **kw))
    cli._print_thread_drift(_reply_request())
    out = capsys.readouterr().out
    assert "Tuesday" in out
