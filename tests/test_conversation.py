"""The mails of a conversation, rebuilt from the archive for the reply
window (core/conversation, GET /mail/{id}/conversation)."""
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import format_datetime

import pytest

from gigamail.core import archivio, conversation

ME = "office@example.com"
CLIENT = "mario.rossi@example.com"
OTHER = "anna.bianchi@example.com"
START = datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc)


class FakeMail:
    """Stands for mail_router: the account, and the server's copy of a
    mail the archive does not have yet."""

    def __init__(self, server=None):
        self.server = server or {}
        self.read = []

    def _account(self, account_id):
        return {"id": account_id, "email": ME, "type": "imap"}

    def get_message(self, account_id=None, message_id="", folder=""):
        self.read.append(message_id)
        if message_id not in self.server:
            raise ValueError("not found")
        return self.server[message_id]


@pytest.fixture()
def st(tmp_path):
    s = archivio.ArchiveStore(tmp_path / "a.db", tmp_path / "mail")
    archivio.set_store(s)
    yield s
    archivio.set_store(None)


def _save(st, n, sender, to, subject, text, folder="INBOX", account=1, cc=""):
    m = EmailMessage()
    m["Message-ID"] = f"<m{n}@example.com>"
    m["From"] = sender
    m["To"] = to
    if cc:
        m["Cc"] = cc
    m["Subject"] = subject
    m["Date"] = format_datetime(START + timedelta(hours=n))
    m.set_content(text)
    st.salva(account, m.as_bytes(), folder=folder, provider_id=str(n))
    return str(n)


def _texts(result):
    return [m["text"] for m in result["messages"]]


def test_the_received_mails_and_the_answers_sent_come_back_newest_first(st):
    _save(st, 1, CLIENT, ME, "Visit on Thursday", "Can I see the flat?")
    _save(st, 2, ME, CLIENT, "Re: Visit on Thursday", "Yes, at ten.", folder="Sent")
    last = _save(st, 3, CLIENT, ME, "RE: Re: Visit on Thursday", "Ten is fine.")

    got = conversation.of(1, last, "INBOX", mail=FakeMail())

    assert _texts(got) == ["Yes, at ten.", "Can I see the flat?"]
    sent, first = got["messages"]
    assert sent["own"] is True and sent["folder"] == "Sent" and sent["to"] == CLIENT
    assert first["own"] is False and first["from"] == CLIENT
    assert first["id"].startswith("arch-") and first["date"].startswith("2026-03-02")
    assert archivio.leggi(1, first["id"])["body_text"].strip() == "Can I see the flat?"


def test_the_same_subject_from_someone_else_is_another_conversation(st):
    _save(st, 1, OTHER, ME, "Information request", "Is the garage included?")
    _save(st, 2, ME, OTHER, "Re: Information request", "It is.", folder="Sent")
    _save(st, 3, CLIENT, ME, "Information request", "What is the price?")
    last = _save(st, 4, CLIENT, ME, "Re: Information request", "Any news?")

    got = conversation.of(1, last, "INBOX", mail=FakeMail())

    assert _texts(got) == ["What is the price?"]


def test_someone_in_copy_keeps_a_mail_in_the_conversation(st):
    _save(st, 1, OTHER, ME, "Contract", "Draft attached.", cc=CLIENT)
    last = _save(st, 2, CLIENT, ME, "Re: Contract", "Looks fine to me.")

    assert _texts(conversation.of(1, last, "INBOX", mail=FakeMail())) == ["Draft attached."]


def test_other_subjects_drafts_and_other_accounts_stay_out(st):
    _save(st, 1, CLIENT, ME, "Offer", "First offer.")
    _save(st, 2, CLIENT, ME, "Offer for the garage", "Another matter.")
    _save(st, 3, ME, CLIENT, "Re: Offer", "Unfinished answer", folder="Drafts")
    _save(st, 4, CLIENT, ME, "Offer", "The other mailbox.", account=2)
    last = _save(st, 5, CLIENT, ME, "Re: Offer", "Did you see it?")

    assert _texts(conversation.of(1, last, "INBOX", mail=FakeMail())) == ["First offer."]


def test_a_subject_with_wildcards_is_matched_as_it_is_written(st):
    _save(st, 1, CLIENT, ME, "100% sure_thing", "The real one.")
    _save(st, 2, CLIENT, ME, "100 percent sureXthing", "Looks alike to LIKE.")
    last = _save(st, 3, CLIENT, ME, "Re: 100% sure_thing", "Confirmed.")

    assert _texts(conversation.of(1, last, "INBOX", mail=FakeMail())) == ["The real one."]
    narrowed = {r["subject"] for r in st.with_subject(1, "100% sure_thing")}
    assert narrowed == {"100% sure_thing", "Re: 100% sure_thing"}
    assert st.with_subject(1, "   ") == []


def test_a_mail_not_archived_yet_is_read_from_the_server_for_its_subject(st):
    _save(st, 1, CLIENT, ME, "Keys", "Where do I collect the keys?")
    _save(st, 2, ME, CLIENT, "Re: Keys", "At the office.", folder="Sent")
    mail = FakeMail({"901": {
        "subject": "Re: Keys",
        "from": {"emailAddress": {"name": "Mario Rossi", "address": CLIENT}},
        "toRecipients": [{"emailAddress": {"address": ME}}],
    }})

    got = conversation.of(1, "901", "INBOX", mail=mail)

    assert _texts(got) == ["At the office.", "Where do I collect the keys?"]
    assert mail.read == ["901"]


def test_an_archived_mail_costs_no_call_to_the_server(st):
    _save(st, 1, CLIENT, ME, "Keys", "Where do I collect the keys?")
    last = _save(st, 2, CLIENT, ME, "Re: Keys", "Still waiting.")
    mail = FakeMail()

    assert len(conversation.of(1, last, "INBOX", mail=mail)["messages"]) == 1
    assert mail.read == []


def test_nothing_to_match_on_is_an_empty_conversation(st):
    _save(st, 1, CLIENT, ME, "", "No subject.")
    bare = _save(st, 2, CLIENT, ME, "Re:", "Still none.")
    mail = FakeMail()

    assert conversation.of(1, bare, "INBOX", mail=mail) == {"messages": []}
    assert conversation.of(1, "404", "INBOX", mail=mail) == {"messages": []}
    assert conversation.of(1, "arch-999", mail=mail) == {"messages": []}
    assert conversation.of(None, "1", mail=mail) == {"messages": []}
    assert conversation.of(1, "", mail=mail) == {"messages": []}


def test_a_broken_archive_is_an_empty_conversation_not_an_error(st, monkeypatch):
    last = _save(st, 1, CLIENT, ME, "Keys", "Where?")

    def boom(*a, **k):
        raise RuntimeError("database is locked")

    monkeypatch.setattr(st, "with_subject", boom)
    assert conversation.of(1, last, "INBOX", mail=FakeMail()) == {"messages": []}


def test_a_long_conversation_returns_its_newest_mails_only(st, monkeypatch):
    monkeypatch.setattr(conversation, "LIMIT", 3)
    for n in range(1, 7):
        _save(st, n, CLIENT, ME, "Re: Works", f"mail {n}")

    got = conversation.of(1, "6", "INBOX", mail=FakeMail())

    assert _texts(got) == ["mail 5", "mail 4", "mail 3"]


def test_the_console_asks_for_it_by_mail_id(st, monkeypatch):
    from gigamail.core import mail_router
    from gigamail.http_api import mail as mail_api

    monkeypatch.setattr(mail_router, "_account",
                        lambda account_id=None: {"id": 1, "email": ME, "type": "imap"})
    _save(st, 1, CLIENT, ME, "Visit", "Can I come?")
    last = _save(st, 2, CLIENT, ME, "Re: Visit", "Hello?")

    got = mail_api.conversation(last, folder="INBOX", account_id=1)

    assert _texts(got) == ["Can I come?"]
