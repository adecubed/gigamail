"""Which authorities a mail server's certificate is checked against.

Windows downloads a root authority the first time one of its own programs
meets it. Python reads the store as it is, so on a PC that never met a
recent root a valid certificate was refused and the mailbox could not be
connected.
"""
import ssl

import certifi
import pytest

from gigamail.core import imap_client, tls


def _roots(ctx):
    return set(ctx.get_ca_certs(binary_form=True))


@pytest.fixture
def empty_store(monkeypatch):
    """A system whose own store has no authority at all."""
    real = ssl.create_default_context

    def bare(*a, **kw):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname
        return ctx
    monkeypatch.setattr(ssl, "create_default_context", bare)
    return real


def test_the_authorities_shipped_with_the_app_are_used_too(empty_store):
    shipped = _roots(empty_store(cafile=certifi.where()))
    assert shipped
    assert shipped <= _roots(tls.client_context())


def test_the_authorities_of_the_system_stay():
    # a company's own authority is only there
    assert _roots(ssl.create_default_context()) <= _roots(tls.client_context())


def test_certificate_and_name_are_still_checked():
    ctx = tls.client_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    assert ctx.check_hostname is True


def test_without_the_shipped_list_the_system_store_is_used(monkeypatch):
    monkeypatch.setattr(certifi, "where", lambda: "no-such-file.pem")
    ctx = tls.client_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    assert _roots(ctx) == _roots(ssl.create_default_context())


def test_receiving_sending_and_the_check_of_a_new_account_use_it(monkeypatch):
    import smtplib

    from gigamail.http_api import accounts as accounts_api
    asked = []
    real = tls.client_context
    monkeypatch.setattr(tls, "client_context", lambda: asked.append(1) or real())

    def no_server(*a, **kw):
        raise OSError("no network in tests")
    monkeypatch.setattr(smtplib, "SMTP", no_server)
    monkeypatch.setattr(smtplib, "SMTP_SSL", no_server)

    ctx = imap_client._tls_context("imap.example.com", 993, "mario.rossi@example.com")
    assert ctx.verify_mode == ssl.CERT_REQUIRED and len(asked) == 1
    assert accounts_api._smtp_answers("smtp.example.com", 587) is False
    assert len(asked) == 2
    imap_client.send_message(
        smtp_host="smtp.example.com", smtp_port=587, email_addr="mario.rossi@example.com",
        password="p", to="anna.bianchi@example.com", subject="s", body="b")
    assert len(asked) == 3
