"""An attachment whose long name is folded over two header lines.

The compat32 parser kept the line break inside the name. The console asks
for an attachment by its name in the URL, a route does not match a path
with a line break in it, and opening the file answered 404.
"""
import email
import email.policy
from urllib.parse import quote

import pytest

from gigamail.core import imap_client

FOLDED = "Monthly report Via Roma 10_11-12-26.pdf"

RAW = (
    "From: Mario Rossi <mario.rossi@example.com>\r\n"
    "To: me@example.com\r\n"
    "Subject: Reports\r\n"
    "Date: Fri, 11 Dec 2026 10:00:00 +0000\r\n"
    "MIME-Version: 1.0\r\n"
    'Content-Type: multipart/mixed; boundary="b1"\r\n'
    "\r\n"
    "--b1\r\n"
    "Content-Type: text/plain; charset=utf-8\r\n"
    "\r\n"
    "Here they are.\r\n"
    "--b1\r\n"
    'Content-Type: application/pdf; name="Monthly report Via Roma\r\n'
    ' 10_11-12-26.pdf"\r\n'
    'Content-Disposition: attachment; filename="Monthly report Via Roma\r\n'
    ' 10_11-12-26.pdf"\r\n'
    "Content-Transfer-Encoding: base64\r\n"
    "\r\n"
    "JVBERi0xLjQK\r\n"
    "--b1--\r\n"
).encode()


def test_the_folded_name_is_read_on_one_line():
    part = [p for p in email.message_from_bytes(RAW).walk() if p.get_filename()][0]
    assert "\n" in part.get_filename()          # what compat32 hands over
    assert imap_client._attachment_name(part.get_filename()) == FOLDED
    # the archive's parser (policy.default) already gave this name
    archived = [p for p in email.message_from_bytes(RAW, policy=email.policy.default).walk()
                if p.get_filename()][0]
    assert archived.get_filename() == FOLDED


@pytest.fixture
def mailbox(monkeypatch):
    class Conn:
        def select(self, folder):
            return "OK", [b"1"]

    conn = Conn()
    monkeypatch.setattr(imap_client, "_connect", lambda *a, **kw: conn)
    monkeypatch.setattr(imap_client, "_acquire_connection", lambda *a, **kw: ("key", conn))
    monkeypatch.setattr(imap_client, "_release_connection", lambda *a, **kw: None)
    monkeypatch.setattr(imap_client, "_resolve_folder", lambda c, f: "INBOX")
    monkeypatch.setattr(imap_client, "_uid_fetch",
                        lambda c, uid, query: ("OK", [(b"1 (UID 7 FLAGS ())", RAW)]))
    return conn


def test_the_mail_lists_the_name_on_one_line(mailbox):
    msg = imap_client.get_message("host", 993, "me@example.com", "pw", "7", folder="INBOX")
    assert [a["name"] for a in msg["attachments"]] == [FOLDED]


def test_the_attachment_opens_by_that_name(mailbox):
    data, ctype = imap_client.get_attachment("host", 993, "me@example.com", "pw", "7",
                                             FOLDED, folder="INBOX")
    assert data.startswith(b"%PDF") and ctype == "application/pdf"


def test_the_console_url_reaches_the_attachment(monkeypatch):
    """The name the console now gets travels in the URL and finds the route;
    the folded one did not even reach it."""
    monkeypatch.setenv("ADE_CONSOLE_TOKEN", "tok-fold")
    import importlib

    from fastapi.testclient import TestClient

    from gigamail import http_api
    importlib.reload(http_api)
    from gigamail.http_api import mail as mail_api
    asked = []
    monkeypatch.setattr(mail_api.mail_router, "get_attachment",
                        lambda **kw: asked.append(kw["filename"]) or (b"%PDF-1.4", "application/pdf"))
    try:
        with TestClient(http_api.app, headers={"X-ADE-Token": "tok-fold"}) as client:
            ok = client.get(f"/mail/7/attachment/{quote(FOLDED, safe='')}?account_id=1&folder=INBOX")
            assert ok.status_code == 200 and asked == [FOLDED]
            folded = FOLDED.replace("Roma ", "Roma\r\n ")
            gone = client.get(f"/mail/7/attachment/{quote(folded, safe='')}?account_id=1")
            assert gone.status_code == 404 and asked == [FOLDED]
    finally:
        monkeypatch.delenv("ADE_CONSOLE_TOKEN")
        importlib.reload(http_api)
