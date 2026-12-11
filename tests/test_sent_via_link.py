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
