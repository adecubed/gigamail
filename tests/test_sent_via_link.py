"""The "Sent via gigamail.ai" line is a link, with the flower, in the HTML
part of the mail; the plain-text part stays the approved text."""
import email
from types import SimpleNamespace

from gigamail.core import imap_client, mail, signature

BODY = ("Hello Mario,\n  see https://example.com/plan.\n<b>not bold</b>\n\n"
        + signature.SENT_VIA + "\n")


# ── the HTML part ────────────────────────────────────────────────────

def test_html_only_for_a_mail_with_the_line():
    assert signature.html_body("Hello") is None
    assert signature.html_body("") is None
    assert signature.html_body(BODY) is not None


def test_the_line_links_to_the_site_with_the_flower():
    html = signature.html_body(BODY)
    assert f'<a href="{signature.SITE_URL}"' in html
    assert f'<img src="{signature.FLOWER_URL}"' in html
    assert signature.FLOWER_URL.startswith("https://gigamail.ai/")
    assert html.count(signature.SENT_VIA) == 1


def test_the_text_above_is_escaped_and_its_addresses_clickable():
    html = signature.html_body(BODY)
    assert "&lt;b&gt;not bold&lt;/b&gt;" in html
    assert "<b>" not in html
    # The full stop after the address stays outside the link.
    assert ('<a href="https://example.com/plan">https://example.com/plan</a>.'
            in html)
    assert "&nbsp;&nbsp;see" in html
    assert "Hello Mario,<br>" in html


def test_a_quote_in_an_address_cannot_break_out_of_the_link():
    html = signature.html_body('Look https://example.com/a"onmouseover=x\n\n'
                               + signature.SENT_VIA)
    assert '<a href="https://example.com/a">https://example.com/a</a>' in html
    assert '"onmouseover' not in html


def test_the_flower_is_on_the_site():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    name = signature.FLOWER_URL.rsplit("/", 1)[1]
    assert (root / "docs" / "brand" / name).is_file()


# ── on the wire ──────────────────────────────────────────────────────

def _smtp(monkeypatch):
    sent = {}

    class SMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def login(self, *args):
            pass

        def starttls(self, **kwargs):
            pass

        def sendmail(self, sender, recipients, payload):
            sent["payload"] = payload
            return {}

    monkeypatch.setattr(imap_client.smtplib, "SMTP_SSL", SMTP)
    monkeypatch.setattr(imap_client.smtplib, "SMTP", SMTP)
    return sent


def _send(body):
    return imap_client.send_message(
        "smtp.test", 465, "me@example.com", "password",
        "mario.rossi@example.com", "Subject", body)


def test_smtp_sends_plain_and_html_alternatives(monkeypatch):
    sent = _smtp(monkeypatch)
    assert _send(BODY)["success"]
    message = email.message_from_string(sent["payload"])
    alternative = [p for p in message.walk()
                   if p.get_content_type() == "multipart/alternative"]
    assert len(alternative) == 1
    plain, html = alternative[0].get_payload()
    assert plain.get_content_type() == "text/plain"
    assert plain.get_payload(decode=True).decode("utf-8") == BODY
    assert html.get_content_type() == "text/html"
    assert signature.SITE_URL in html.get_payload(decode=True).decode("utf-8")


def test_smtp_without_the_line_stays_plain_text(monkeypatch):
    sent = _smtp(monkeypatch)
    assert _send("Hello")["success"]
    message = email.message_from_string(sent["payload"])
    types = [p.get_content_type() for p in message.walk()]
    assert "text/html" not in types
    assert "text/plain" in types


def _graph(monkeypatch):
    sent = {}

    def post(url, *, headers, json):
        sent.update(url=url, payload=json)
        return SimpleNamespace(status_code=202, headers={}, text="")

    monkeypatch.setattr(mail.requests, "post", post)
    monkeypatch.setattr(mail, "_headers", lambda: {})
    return sent


def test_graph_new_mail_goes_out_as_html_with_the_link(monkeypatch):
    sent = _graph(monkeypatch)
    assert mail.send_message("mario.rossi@example.com", "Subject", BODY)["success"]
    body = sent["payload"]["message"]["body"]
    assert body["contentType"] == "HTML"
    assert signature.FLOWER_URL in body["content"]


def test_graph_mail_without_the_line_stays_text(monkeypatch):
    sent = _graph(monkeypatch)
    assert mail.send_message("mario.rossi@example.com", "Subject", "Hello")["success"]
    assert sent["payload"]["message"]["body"] == {
        "contentType": "Text", "content": "Hello"}


# ── the flower can be switched off, the link stays ───────────────────

def _settings(monkeypatch):
    from gigamail.core import accounts
    store = {}
    monkeypatch.setattr(accounts, "get_setting", lambda key, default=None: store.get(key, default))
    monkeypatch.setattr(accounts, "set_setting", lambda key, value: store.__setitem__(key, value))
    return store


def test_without_the_flower_the_link_goes_alone():
    html = signature.html_body(BODY, flower=False)
    assert f'href="{signature.SITE_URL}"' in html and signature.SENT_VIA in html
    assert signature.FLOWER_URL not in html and "<img" not in html


def test_the_flower_is_on_until_switched_off_per_account(monkeypatch):
    _settings(monkeypatch)
    assert signature.flower_enabled(1) and signature.flower_enabled(None)
    signature.set_flower(1, False)
    assert not signature.flower_enabled(1)
    assert signature.flower_enabled(2), "another account keeps it"


def test_the_send_takes_the_accounts_choice(monkeypatch):
    from gigamail.core import mail_router
    _settings(monkeypatch)
    signature.set_flower(1, False)
    monkeypatch.setattr(mail_router, "_account", lambda account_id=None: {
        "id": 1, "type": "imap", "email": "me@example.com"})
    seen = {}
    monkeypatch.setattr(imap_client, "send_message",
                        lambda *a, **k: seen.update(k) or {"success": True})
    mail_router._send_backend(account_id=1, to="mario.rossi@example.com",
                              subject="Subject", body=BODY)
    assert seen["flower"] is False


def test_smtp_without_the_flower(monkeypatch):
    sent = _smtp(monkeypatch)
    imap_client.send_message("smtp.test", 465, "me@example.com", "password",
                             "mario.rossi@example.com", "Subject", BODY, flower=False)
    html = [p for p in email.message_from_string(sent["payload"]).walk()
            if p.get_content_type() == "text/html"][0].get_payload(decode=True).decode("utf-8")
    assert signature.SITE_URL in html and signature.FLOWER_URL not in html


def test_graph_without_the_flower(monkeypatch):
    sent = _graph(monkeypatch)
    assert mail.send_message("mario.rossi@example.com", "Subject", BODY, flower=False)["success"]
    content = sent["payload"]["message"]["body"]["content"]
    assert signature.SITE_URL in content and signature.FLOWER_URL not in content


def test_the_console_reads_and_saves_the_switch(monkeypatch):
    from gigamail.core import accounts
    from gigamail.http_api import accounts as accounts_api
    _settings(monkeypatch)
    monkeypatch.setattr(accounts_api.core_accounts, "get_account_by_id", lambda aid: {"id": aid})
    assert accounts_api.get_signature(1)["flower"] is True
    out = accounts_api.set_signature(1, accounts_api.SignatureRequest(signature="", flower=False))
    assert out["flower"] is False
    assert accounts_api.get_signature(1)["flower"] is False
    # a save that does not name the flower leaves it as it is
    accounts_api.set_signature(1, accounts_api.SignatureRequest(signature="Mario"))
    assert accounts.get_setting("sent_via_flower_account_1") == "0"
