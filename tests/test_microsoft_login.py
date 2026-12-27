"""Signing in to Microsoft from the console, and what is left when a
Microsoft account is deleted.

The sign-in in progress was kept only in the backend's memory and thrown
away after one check: pressing "I entered the code" a moment too early, or
a backend restarted in between, left the console showing a code that
nothing could complete any more ("Nessun login flow attivo").
"""
import json
import os
import time

import pytest
from fastapi.testclient import TestClient

from gigamail import http_api
from gigamail.core import accounts, auth, google_auth
from gigamail.http_api import accounts as accounts_api
from gigamail.http_api import errors
from gigamail.http_api import mail as mail_api


class Cache:
    def __init__(self):
        self.usernames = []
        self.has_state_changed = False

    def deserialize(self, text):
        self.usernames = json.loads(text).get("usernames", [])

    def serialize(self):
        return json.dumps({"usernames": self.usernames})


class App:
    """A stand-in for msal's application. `answers` are what Microsoft
    says to each check of the device code, in order."""
    answers: list = []
    flows_seen: list = []

    def __init__(self, client_id, authority=None, token_cache=None):
        self.cache = token_cache

    def acquire_token_by_device_flow(self, flow, exit_condition=None):
        App.flows_seen.append(flow)
        flow["touched_by_the_library"] = True
        answer = App.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if "access_token" in answer:
            self.cache.has_state_changed = True
        return answer

    def get_accounts(self):
        return [{"username": u} for u in self.cache.usernames]

    def remove_account(self, identity):
        self.cache.usernames.remove(identity["username"])
        self.cache.has_state_changed = True


class Msal:
    SerializableTokenCache = Cache
    PublicClientApplication = App


@pytest.fixture()
def ms(monkeypatch, tmp_path):
    """A fake msal, a token file and a login-flow file of this test's own,
    and no waiting."""
    App.answers, App.flows_seen = [], []
    monkeypatch.setattr(auth, "msal", Msal)
    monkeypatch.setattr(auth, "TOKEN_PATH", str(tmp_path / "token_cache.json"))
    monkeypatch.setattr(auth, "_token_path", lambda name=".token_cache.json": tmp_path / name)
    monkeypatch.setattr(auth.time, "sleep", lambda s: None)
    monkeypatch.setattr(accounts_api, "_login_flow", {})
    monkeypatch.setattr(accounts_api, "_login_done_at", 0.0)
    return tmp_path


def flow(**extra):
    return {"device_code": "dc", "interval": 5, "expires_at": time.time() + 900, **extra}


# ── one check of the device code ─────────────────────────────────────

def test_a_code_not_entered_yet_is_pending(ms):
    App.answers = [{"error": "authorization_pending"}]
    assert auth.complete_login_status(flow()) == (None, auth.LOGIN_PENDING)


def test_a_code_that_ran_out_is_expired_without_asking_microsoft(ms):
    assert auth.complete_login_status(flow(expires_at=time.time() - 1)) == (None, auth.LOGIN_EXPIRED)
    assert App.flows_seen == []


def test_microsoft_saying_the_code_expired_is_expired(ms):
    App.answers = [{"error": "expired_token"}]
    assert auth.complete_login_status(flow())[1] == auth.LOGIN_EXPIRED


def test_a_refusal_or_a_failed_request_is_failed(ms):
    App.answers = [{"error": "access_denied"}, OSError("network down")]
    assert auth.complete_login_status(flow())[1] == auth.LOGIN_FAILED
    assert auth.complete_login_status(flow())[1] == auth.LOGIN_FAILED


def test_a_completed_sign_in_gives_the_result_and_the_old_call_still_works(ms):
    App.answers = [{"access_token": "tok"}, {"access_token": "tok"}, {"error": "authorization_pending"}]
    assert auth.complete_login_status(flow()) == ({"access_token": "tok"}, auth.LOGIN_DONE)
    assert auth.complete_login(flow()) == {"access_token": "tok"}
    assert auth.complete_login(flow()) is False


def test_the_flow_is_left_as_it_was_so_it_can_be_tried_again(ms):
    App.answers = [{"error": "authorization_pending"}]
    mine = flow()
    before = dict(mine)
    auth.complete_login_status(mine)
    assert mine == before


# ── POST /auth/complete ──────────────────────────────────────────────

@pytest.fixture()
def started(ms, monkeypatch):
    """A sign-in started from the console; saving the account is recorded,
    not done."""
    saved = []
    monkeypatch.setattr(accounts_api, "_save_signed_in_account", lambda result: saved.append(result))
    monkeypatch.setattr(auth, "get_login_url", lambda: {
        "verification_uri": "https://login.example.com/device", "user_code": "ABCD1234",
        "flow": flow()})
    assert accounts_api.auth_login()["user_code"] == "ABCD1234"
    return saved


def test_pressing_too_early_keeps_the_same_code_good(started):
    App.answers = [{"error": "authorization_pending"}, {"access_token": "tok"}]
    assert accounts_api.auth_complete() == {"success": False, "reason": "pending"}
    assert accounts_api.auth_complete() == {"success": True}
    assert len(started) == 1


def test_the_sign_in_survives_a_backend_restart(started, monkeypatch):
    monkeypatch.setattr(accounts_api, "_login_flow", {})      # a new backend process
    App.answers = [{"access_token": "tok"}]
    assert accounts_api.auth_complete() == {"success": True}
    assert len(started) == 1


def test_a_second_click_after_it_is_done_is_still_a_yes_and_saves_once(started):
    App.answers = [{"access_token": "tok"}]
    assert accounts_api.auth_complete() == {"success": True}
    assert accounts_api.auth_complete() == {"success": True}
    assert len(started) == 1


def test_with_nothing_started_the_console_is_told_to_start_again(ms):
    assert accounts_api.auth_complete() == {"success": False, "reason": "no_flow"}


@pytest.mark.parametrize("answer, reason", [
    ({"error": "expired_token"}, "expired"),
    ({"error": "access_denied"}, "failed"),
])
def test_a_code_that_is_gone_is_forgotten_and_named(started, ms, answer, reason):
    App.answers = [answer]
    assert accounts_api.auth_complete() == {"success": False, "reason": reason}
    assert not (ms / ".ms_login_flow.json").exists()
    assert accounts_api.auth_complete() == {"success": False, "reason": "no_flow"}
    assert started == []


def test_the_flow_file_goes_when_the_sign_in_is_done(started, ms):
    assert (ms / ".ms_login_flow.json").exists()
    App.answers = [{"access_token": "tok"}]
    accounts_api.auth_complete()
    assert not (ms / ".ms_login_flow.json").exists()


# ── the account that signed in ───────────────────────────────────────

@pytest.fixture()
def account_db(monkeypatch, tmp_path):
    monkeypatch.setattr(accounts, "DB_PATH", str(tmp_path / "accounts.db"))
    accounts._init_db()


def _signed_in_as(monkeypatch, ms, email, name="Mario Rossi"):
    class Answer:
        def json(self):
            return {"mail": email, "displayName": name}

    import requests
    monkeypatch.setattr(requests, "get", lambda *a, **kw: Answer())
    with open(auth.TOKEN_PATH, "w", encoding="utf-8") as f:
        f.write(json.dumps({"usernames": [email]}))
    return accounts_api._save_signed_in_account({"access_token": "tok"})


def test_a_first_sign_in_adds_the_account_and_makes_it_active(ms, account_db, monkeypatch):
    acc_id = _signed_in_as(monkeypatch, ms, "mario.rossi@example.com")
    listed = accounts.get_accounts()
    assert [(a["id"], a["type"], a["email"], a["active"]) for a in listed] == [
        (acc_id, "microsoft", "mario.rossi@example.com", 1)]


def test_signing_in_again_renews_the_account_instead_of_adding_a_second(ms, account_db, monkeypatch):
    first = _signed_in_as(monkeypatch, ms, "mario.rossi@example.com")
    again = _signed_in_as(monkeypatch, ms, "Mario.Rossi@example.com")
    assert again == first
    assert len(accounts.get_accounts()) == 1


# ── deleting a Microsoft account ─────────────────────────────────────

def _token_file(usernames):
    with open(auth.TOKEN_PATH, "w", encoding="utf-8") as f:
        f.write(json.dumps({"usernames": usernames}))


def test_deleting_the_only_microsoft_account_removes_the_token_file(ms, account_db):
    acc_id = accounts.add_microsoft_account("Mario", "mario.rossi@example.com", "{}")
    _token_file(["mario.rossi@example.com"])
    accounts.delete_account(acc_id)
    assert not os.path.exists(auth.TOKEN_PATH)
    assert auth.is_logged_in() is False


def test_deleting_one_of_two_removes_only_its_identity(ms, account_db):
    gone = accounts.add_microsoft_account("Mario", "mario.rossi@example.com", "{}")
    accounts.add_microsoft_account("Anna", "anna.bianchi@example.com", "{}")
    _token_file(["mario.rossi@example.com", "anna.bianchi@example.com"])
    accounts.delete_account(gone)
    with open(auth.TOKEN_PATH, encoding="utf-8") as f:
        assert json.load(f) == {"usernames": ["anna.bianchi@example.com"]}


def test_deleting_an_imap_account_leaves_the_microsoft_tokens(ms, account_db):
    accounts.add_microsoft_account("Mario", "mario.rossi@example.com", "{}")
    imap = accounts.add_imap_account("Posta", "info@example.com", "x",
                                     "imap.example.com", 993, "smtp.example.com", 465)
    _token_file(["mario.rossi@example.com"])
    accounts.delete_account(imap)
    assert os.path.exists(auth.TOKEN_PATH)


def test_tokens_that_cannot_be_removed_do_not_stop_the_deletion(ms, account_db, monkeypatch):
    acc_id = accounts.add_microsoft_account("Mario", "mario.rossi@example.com", "{}")
    _token_file(["mario.rossi@example.com"])

    def locked(path):
        raise PermissionError(path)

    monkeypatch.setattr(auth.os, "remove", locked)
    accounts.delete_account(acc_id)
    assert accounts.get_accounts() == []


# ── a request for an account that must sign in again ─────────────────

@pytest.fixture()
def logfile(monkeypatch, tmp_path):
    path = tmp_path / "logs" / "console.log"
    monkeypatch.setattr(errors, "log_path", lambda: path)
    monkeypatch.setattr(errors, "_logger", None)
    yield path
    for handler in list(errors.log().handlers):
        handler.close()
        errors.log().removeHandler(handler)
    errors._logger = None


@pytest.mark.parametrize("kind, provider, word", [
    (auth.AuthRequired, "microsoft", "Microsoft"),
    (google_auth.AuthRequired, "google", "Google"),
])
def test_it_is_told_to_sign_in_again_not_that_something_broke(monkeypatch, logfile, kind, provider, word):
    def no_token(*a, **kw):
        raise kind("Nessun token valido per mario.rossi@example.com: esegui il login")

    monkeypatch.setattr(mail_api.mail_router, "get_messages", no_token)
    with TestClient(http_api.app, raise_server_exceptions=False) as client:
        r = client.get("/mail?top=1&account_id=2")
    assert r.status_code == 409
    body = r.json()
    assert (body["code"], body["provider"]) == ("sign_in_required", provider)
    assert word in body["detail"] and "+ Account" in body["detail"]
    assert "Errore interno" not in body["detail"]
    text = logfile.read_text(encoding="utf-8")
    assert f"GET /mail -> sign-in required ({provider})" in text
    assert "Traceback" not in text and "in no_token" not in text      # one line, no stack
    assert "mario.rossi" not in text                                  # and no address
