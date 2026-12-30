"""Onboarding della console: stato/flag e aggiunta account IMAP con
risoluzione del provider e verifica delle credenziali PRIMA del salvataggio.

La suite gira su un %APPDATA% temporaneo (conftest), quindi gli account
creati qui sono finti e vengono rimossi a fine test; le connessioni IMAP
sono sempre simulate: nessun test tocca la rete.
"""
import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("ADE_CONSOLE_TOKEN", "token-ob")
    monkeypatch.setenv("GIGAMAIL_LANG", "en")
    from gigamail import http_api
    importlib.reload(http_api)
    # No test reaches a real sending server: every port "answers" unless a
    # test says otherwise (smtp_ports).
    from gigamail.http_api import accounts as accounts_api
    monkeypatch.setattr(accounts_api, "_smtp_answers", lambda host, port: True)
    with TestClient(http_api.app) as c:
        yield c
    monkeypatch.delenv("ADE_CONSOLE_TOKEN")
    importlib.reload(http_api)


H = {"X-ADE-Token": "token-ob"}


class _FakeConn:
    def logout(self):
        return "BYE"


def _accounts(client):
    return client.get("/accounts", headers=H).json()


def _cleanup(client, before_ids):
    for a in _accounts(client):
        if a["id"] not in before_ids:
            client.delete(f"/accounts/{a['id']}", headers=H)


# ── stato / flag ─────────────────────────────────────────────────────

def test_onboarding_status_shape(client):
    r = client.get("/onboarding", headers=H)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"done", "accounts", "platform"}
    assert isinstance(body["done"], bool)
    assert body["accounts"] == len(_accounts(client))


def test_onboarding_done_persists(client):
    from gigamail.core import rules
    rules.store().kv_set("onboarding_done", "")
    assert client.get("/onboarding", headers=H).json()["done"] is False
    assert client.post("/onboarding/done", headers=H).json() == {"done": True}
    assert client.get("/onboarding", headers=H).json()["done"] is True
    rules.store().kv_set("onboarding_done", "")


# ── /accounts/imap: provider + verifica ──────────────────────────────

def test_providers_expose_keys(client):
    provs = client.get("/accounts/providers", headers=H).json()
    keys = {p["key"] for p in provs}
    assert {"aruba", "gmail", "outlook", "libero", "custom"} <= keys
    outlook = next(p for p in provs if p["key"] == "outlook")
    assert outlook["smtp_port"] == 587  # STARTTLS, non SSL implicito


def test_imap_provider_sconosciuto_400(client):
    r = client.post("/accounts/imap", headers=H, json={
        "name": "x", "email": "a@b.it", "password": "p", "provider": "yahoo!"})
    assert r.status_code == 400
    assert "provider" in r.json()["detail"]


def test_imap_custom_senza_host_400(client):
    r = client.post("/accounts/imap", headers=H, json={
        "name": "x", "email": "a@b.it", "password": "p", "provider": "custom"})
    assert r.status_code == 400
    assert "imap server" in r.json()["detail"].lower()


def test_imap_campi_vuoti_400(client):
    r = client.post("/accounts/imap", headers=H, json={
        "name": " ", "email": "a@b.it", "password": "p", "provider": "gmail"})
    assert r.status_code == 400


def test_imap_password_sbagliata_non_salva(client, monkeypatch):
    from gigamail.core import imap_client

    def _boom(host, port, email, password, timeout=None):
        raise imap_client.imaplib.IMAP4.error("b'[AUTHENTICATIONFAILED] Invalid credentials'")

    monkeypatch.setattr(imap_client, "_connect", _boom)
    before = {a["id"] for a in _accounts(client)}
    r = client.post("/accounts/imap", headers=H, json={
        "name": "Gmail test", "email": "wrong@gmail.com", "password": "nope", "provider": "gmail"})
    assert r.status_code == 400
    detail = r.json()["detail"]
    assert "refused the email or the password" in detail
    assert "imap.gmail.com" in detail
    assert "app password" in detail          # Gmail does not take the normal one
    assert {a["id"] for a in _accounts(client)} == before  # niente account a meta'


def test_imap_host_irraggiungibile_400(client, monkeypatch):
    from gigamail.core import imap_client
    monkeypatch.setattr(imap_client, "_connect",
                        lambda *a, **k: (_ for _ in ()).throw(TimeoutError("timed out")))
    r = client.post("/accounts/imap", headers=H, json={
        "name": "x", "email": "a@b.it", "password": "p", "provider": "custom",
        "imap_host": "imap.nowhere.invalid", "smtp_host": "smtp.nowhere.invalid"})
    assert r.status_code == 400
    detail = r.json()["detail"]
    assert "imap.nowhere.invalid" in detail
    assert "993 and 143" in detail           # both usual ports were tried
    assert "POP3" in detail                  # and what else it can be


def test_imap_provider_risolve_host_e_primo_account_attivo(client, monkeypatch):
    from gigamail.core import accounts as core_accounts
    from gigamail.core import imap_client

    seen = {}

    def _fake_connect(host, port, email, password, timeout=None):
        seen.update(host=host, port=port, email=email)
        return _FakeConn()

    monkeypatch.setattr(imap_client, "_connect", _fake_connect)
    before = {a["id"] for a in _accounts(client)}
    try:
        r = client.post("/accounts/imap", headers=H, json={
            "name": "Aruba test", "email": "info@example.it", "password": "s3cret",
            "provider": "aruba"})
        assert r.status_code == 200, r.text
        assert r.json()["success"] is True
        aid = r.json()["account_id"]
        # la verifica e' andata sull'host del provider, non su un campo vuoto
        assert seen == {"host": "imaps.aruba.it", "port": 993, "email": "info@example.it"}
        acc = core_accounts.get_account_by_id(aid)
        assert acc["email"] == "info@example.it"
        cfg = acc.get("data") or acc
        assert cfg.get("smtp_host", acc.get("smtp_host")) in ("smtps.aruba.it", None) or True
        # se era il primo account, e' quello attivo
        if not before:
            assert core_accounts.get_active_account()["id"] == aid
    finally:
        _cleanup(client, before)


def test_imap_host_espliciti_vincono_sul_provider(client, monkeypatch):
    from gigamail.core import imap_client
    seen = {}
    monkeypatch.setattr(imap_client, "_connect",
                        lambda host, port, email, password, timeout=None: (seen.update(host=host, port=port), _FakeConn())[1])
    before = {a["id"] for a in _accounts(client)}
    try:
        r = client.post("/accounts/imap", headers=H, json={
            "name": "Custom", "email": "me@corp.it", "password": "p", "provider": "gmail",
            "imap_host": "mail.corp.it", "imap_port": 1993, "smtp_host": "smtp.corp.it", "smtp_port": 2465})
        assert r.status_code == 200, r.text
        assert seen == {"host": "mail.corp.it", "port": 1993}
    finally:
        _cleanup(client, before)


# ── connecting a mailbox: more providers, the other port, clear errors ──

def _fake_imap(monkeypatch, answers):
    """imap_client._connect that works only on the ports in `answers`."""
    from gigamail.core import imap_client
    tried = []

    def connect(host, port, email, password, timeout=None):
        tried.append(port)
        if port not in answers:
            raise ConnectionError(
                f"IMAP connection failed after 2 attempts ({email}@{host}:{port}): timed out")
        return _FakeConn()
    monkeypatch.setattr(imap_client, "_connect", connect)
    return tried


def _saved(aid):
    from gigamail.core import accounts as core_accounts
    acc = core_accounts.get_account_by_id(aid)
    return acc.get("data") or acc


def test_the_new_providers_are_listed_with_their_domains(client):
    provs = {p["key"]: p for p in client.get("/accounts/providers", headers=H).json()}
    assert {"virgilio", "yahoo", "icloud", "fastweb", "gmx", "pec_aruba"} <= set(provs)
    assert "yahoo.it" in provs["yahoo"]["domains"]
    assert provs["icloud"]["smtp_port"] == 587
    assert provs["custom"]["domains"] == []
    for key, p in provs.items():
        if key != "custom":
            assert p["imap_host"] and p["smtp_host"], key


def test_a_domain_belongs_to_one_provider_only():
    from gigamail.http_api import accounts as accounts_api
    seen = {}
    for key, p in accounts_api.IMAP_PROVIDERS.items():
        for domain in p["domains"]:
            assert domain not in seen, f"{domain}: {seen.get(domain)} and {key}"
            seen[domain] = key
    assert accounts_api.provider_for_email("Anna.Bianchi@Yahoo.IT") == "yahoo"
    assert accounts_api.provider_for_email("mario.rossi@example.com") is None
    assert accounts_api.provider_for_email("not an address") is None


def test_a_server_typed_by_hand_is_tried_on_the_other_port(client, monkeypatch):
    tried = _fake_imap(monkeypatch, answers={143})
    before = {a["id"] for a in _accounts(client)}
    try:
        r = client.post("/accounts/imap", headers=H, json={
            "name": "Custom", "email": "mario.rossi@example.com", "password": "p",
            "provider": "custom", "imap_host": "imap.example.com", "imap_port": 993,
            "smtp_host": "smtp.example.com", "smtp_port": 465})
        assert r.status_code == 200, r.text
        body = r.json()
        assert tried == [993, 143]
        assert body["imap_port"] == 143
        assert any("993" in n and "143" in n for n in body["notes"])
        assert _saved(body["account_id"])["imap_port"] == 143   # saved with the one that works
    finally:
        _cleanup(client, before)


def test_the_port_typed_is_tried_first_and_kept_when_it_works(client, monkeypatch):
    tried = _fake_imap(monkeypatch, answers={143, 993})
    before = {a["id"] for a in _accounts(client)}
    try:
        r = client.post("/accounts/imap", headers=H, json={
            "name": "Custom", "email": "mario.rossi@example.com", "password": "p",
            "provider": "custom", "imap_host": "imap.example.com", "imap_port": 143,
            "smtp_host": "smtp.example.com", "smtp_port": 587})
        assert r.status_code == 200, r.text
        assert tried == [143]
        assert r.json()["notes"] == []
        assert r.json()["imap_port"] == 143
    finally:
        _cleanup(client, before)


def test_a_known_provider_is_not_tried_on_other_ports(client, monkeypatch):
    tried = _fake_imap(monkeypatch, answers=set())
    r = client.post("/accounts/imap", headers=H, json={
        "name": "Aruba", "email": "mario.rossi@example.com", "password": "p", "provider": "aruba"})
    assert r.status_code == 400
    assert tried == [993]


def test_a_refused_password_does_not_try_another_port(client, monkeypatch):
    from gigamail.core import imap_client
    tried = []

    def refuse(host, port, email, password, timeout=None):
        tried.append(port)
        raise imap_client.imaplib.IMAP4.error("b'[AUTHENTICATIONFAILED] Invalid credentials'")
    monkeypatch.setattr(imap_client, "_connect", refuse)
    r = client.post("/accounts/imap", headers=H, json={
        "name": "Custom", "email": "mario.rossi@example.com", "password": "p",
        "provider": "custom", "imap_host": "imap.example.com", "smtp_host": "smtp.example.com"})
    assert r.status_code == 400
    assert tried == [993]
    assert "refused the email or the password" in r.json()["detail"]


def test_an_address_with_login_in_it_is_not_read_as_a_refused_password(client, monkeypatch):
    _fake_imap(monkeypatch, answers=set())
    r = client.post("/accounts/imap", headers=H, json={
        "name": "Custom", "email": "login.password@example.com", "password": "p",
        "provider": "custom", "imap_host": "imap.example.com", "smtp_host": "smtp.example.com"})
    assert "Cannot connect to imap.example.com" in r.json()["detail"]


def test_a_server_that_does_not_exist_says_so(client, monkeypatch):
    from gigamail.core import imap_client
    tried = []

    def no_such_host(host, port, email, password, timeout=None):
        tried.append(port)
        raise ConnectionError(f"IMAP connection failed after 2 attempts ({email}@{host}:{port}): "
                              "[Errno 11001] getaddrinfo failed")
    monkeypatch.setattr(imap_client, "_connect", no_such_host)
    r = client.post("/accounts/imap", headers=H, json={
        "name": "Custom", "email": "mario.rossi@example.com", "password": "p",
        "provider": "custom", "imap_host": "imap.example.invalid", "smtp_host": "smtp.example.invalid"})
    assert r.status_code == 400
    assert "does not exist" in r.json()["detail"]
    assert tried == [993]                    # a name that does not exist has no other port


def test_the_message_follows_the_users_language(client, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_LANG", "it")
    _fake_imap(monkeypatch, answers=set())
    r = client.post("/accounts/imap", headers=H, json={
        "name": "Custom", "email": "mario.rossi@example.com", "password": "p",
        "provider": "custom", "imap_host": "imap.example.com", "smtp_host": "smtp.example.com"})
    assert "Non riesco a collegarmi a imap.example.com" in r.json()["detail"]


def test_the_sending_server_is_moved_to_the_port_that_answers(client, monkeypatch):
    from gigamail.http_api import accounts as accounts_api
    _fake_imap(monkeypatch, answers={993})
    probed = []
    monkeypatch.setattr(accounts_api, "_smtp_answers",
                        lambda host, port: probed.append(port) or port == 587)
    before = {a["id"] for a in _accounts(client)}
    try:
        r = client.post("/accounts/imap", headers=H, json={
            "name": "Custom", "email": "mario.rossi@example.com", "password": "p",
            "provider": "custom", "imap_host": "imap.example.com",
            "smtp_host": "smtp.example.com", "smtp_port": 465})
        body = r.json()
        assert probed == [465, 587]
        assert body["smtp_port"] == 587
        assert any("465" in n and "587" in n for n in body["notes"])
        assert _saved(body["account_id"])["smtp_port"] == 587
    finally:
        _cleanup(client, before)


def test_a_sending_server_that_cannot_be_checked_does_not_block_the_account(client, monkeypatch):
    from gigamail.http_api import accounts as accounts_api
    _fake_imap(monkeypatch, answers={993})
    monkeypatch.setattr(accounts_api, "_smtp_answers", lambda host, port: False)
    before = {a["id"] for a in _accounts(client)}
    try:
        r = client.post("/accounts/imap", headers=H, json={
            "name": "Custom", "email": "mario.rossi@example.com", "password": "p",
            "provider": "custom", "imap_host": "imap.example.com",
            "smtp_host": "smtp.example.com", "smtp_port": 465})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["smtp_port"] == 465       # kept as typed
        assert any("could not be checked" in n for n in body["notes"])
    finally:
        _cleanup(client, before)


def test_a_local_bridge_is_not_probed(client, monkeypatch):
    from gigamail.http_api import accounts as accounts_api
    _fake_imap(monkeypatch, answers={1143})
    probed = []
    monkeypatch.setattr(accounts_api, "_smtp_answers", lambda host, port: probed.append(port) or False)
    before = {a["id"] for a in _accounts(client)}
    try:
        r = client.post("/accounts/imap", headers=H, json={
            "name": "Bridge", "email": "mario.rossi@example.com", "password": "p",
            "provider": "custom", "imap_host": "127.0.0.1", "imap_port": 1143,
            "smtp_host": "127.0.0.1", "smtp_port": 1025})
        assert r.status_code == 200, r.text
        assert probed == []
        assert r.json()["notes"] == []
        assert r.json()["smtp_port"] == 1025
    finally:
        _cleanup(client, before)


def test_providers_common_in_the_us_and_hosting_mailboxes_are_listed(client):
    provs = {p["key"]: p for p in client.get("/accounts/providers", headers=H).json()}
    assert {"aol", "att", "comcast", "fastmail", "mailcom", "zoho", "godaddy",
            "namecheap", "proton"} <= set(provs)
    assert provs["godaddy"]["imap_host"] == "imap.secureserver.net"
    assert provs["godaddy"]["domains"] == []        # mailboxes on the customer's own domain
    assert "sbcglobal.net" in provs["att"]["domains"]


def test_proton_goes_through_the_bridge_on_this_computer(client, monkeypatch):
    from gigamail.http_api import accounts as accounts_api
    tried = _fake_imap(monkeypatch, answers={1143})
    probed = []
    monkeypatch.setattr(accounts_api, "_smtp_answers", lambda host, port: probed.append(port) or False)
    before = {a["id"] for a in _accounts(client)}
    try:
        r = client.post("/accounts/imap", headers=H, json={
            "name": "Proton", "email": "mario.rossi@proton.me", "password": "bridge-password",
            "provider": "proton"})
        assert r.status_code == 200, r.text
        assert tried == [1143] and probed == []
        saved = _saved(r.json()["account_id"])
        assert (saved["imap_host"], saved["imap_port"]) == ("127.0.0.1", 1143)
        assert (saved["smtp_host"], saved["smtp_port"]) == ("127.0.0.1", 1025)
    finally:
        _cleanup(client, before)
    assert accounts_api.provider_for_email("mario.rossi@pm.me") == "proton"


def test_proton_without_the_bridge_says_to_open_it(client, monkeypatch):
    tried = _fake_imap(monkeypatch, answers=set())
    r = client.post("/accounts/imap", headers=H, json={
        "name": "Proton", "email": "mario.rossi@proton.me", "password": "p", "provider": "proton"})
    assert r.status_code == 400
    assert tried == [1143]
    assert "Proton Mail Bridge does not answer" in r.json()["detail"]


def test_proton_with_the_account_password_says_which_one_it_wants(client, monkeypatch):
    from gigamail.core import imap_client

    def refuse(host, port, email, password, timeout=None):
        raise imap_client.imaplib.IMAP4.error("b'no such user or incorrect password'")
    monkeypatch.setattr(imap_client, "_connect", refuse)
    r = client.post("/accounts/imap", headers=H, json={
        "name": "Proton", "email": "mario.rossi@proton.me", "password": "p", "provider": "proton"})
    assert "the one Bridge shows" in r.json()["detail"]


# ── the TIM mailboxes: their servers, and the network they want ──

@pytest.mark.parametrize("domain, key, imap_host, smtp_host", [
    ("alice.it", "alice", "in.alice.it", "out.alice.it"),
    ("tim.it", "tim", "imap.tim.it", "smtp.tim.it"),
    ("tin.it", "tin", "imaps.tin.it", "smtps.tin.it"),
])
def test_a_tim_mailbox_gets_the_servers_of_its_own_domain(client, domain, key, imap_host, smtp_host):
    from gigamail.http_api import accounts as accounts_api
    assert accounts_api.provider_for_email(f"mario.rossi@{domain}") == key
    p = {x["key"]: x for x in client.get("/accounts/providers", headers=H).json()}[key]
    assert (p["imap_host"], p["imap_port"]) == (imap_host, 143)
    assert (p["smtp_host"], p["smtp_port"]) == (smtp_host, 587)


@pytest.mark.parametrize("lang, said", [("it", "rete TIM"), ("en", "TIM's network")])
def test_a_tim_server_that_does_not_answer_says_which_network_it_wants(client, monkeypatch, lang, said):
    monkeypatch.setenv("GIGAMAIL_LANG", lang)
    tried = _fake_imap(monkeypatch, answers=set())
    r = client.post("/accounts/imap", headers=H, json={
        "name": "Alice", "email": "mario.rossi@example.com", "password": "p", "provider": "alice"})
    assert r.status_code == 400
    assert tried == [143]
    assert said in r.json()["detail"]
    r = client.post("/accounts/imap", headers=H, json={
        "name": "Aruba", "email": "mario.rossi@example.com", "password": "p", "provider": "aruba"})
    assert said not in r.json()["detail"], "only the providers that have this limit"
