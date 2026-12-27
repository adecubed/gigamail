"""Signing in to Microsoft from the console, and what is left when a
Microsoft account is deleted.

The sign-in in progress was kept only in the backend's memory and thrown
away after one check: pressing "I entered the code" a moment too early, or
a backend restarted in between, left the console showing a code that
nothing could complete any more ("Nessun login flow attivo").
"""
import json
import os
import threading
import time

import pytest
from fastapi.testclient import TestClient

from gigamail import http_api
from gigamail.core import accounts, auth, google_auth
from gigamail.http_api import accounts as accounts_api
from gigamail.http_api import errors
from gigamail.http_api import mail as mail_api


def token_cache(usernames):
    """A token cache in msal's own format, with one identity per name:
    an account entry and its tokens, all carrying its home_account_id."""
    data = {"Account": {}, "RefreshToken": {}, "AccessToken": {}, "IdToken": {},
            "AppMetadata": {"appmetadata-login.example.com-client": {"client_id": "client"}}}
    for name in usernames:
        home = f"{name.split('@')[0].lower()}.tenant"
        data["Account"][f"{home}-acct"] = {"home_account_id": home, "username": name}
        for kind in ("RefreshToken", "AccessToken", "IdToken"):
            data[kind][f"{home}-{kind}"] = {"home_account_id": home, "secret": f"{kind}-of-{home}"}
    return json.dumps(data)


def identities(text):
    """Who a token cache holds anything of: (sign-in names, owners of the
    tokens). Both must agree: a name with no tokens, or tokens with no
    name, is a cache that was cut badly."""
    data = json.loads(text)
    names = sorted(e["username"] for e in data["Account"].values())
    owners = sorted({e["home_account_id"] for kind in ("RefreshToken", "AccessToken", "IdToken")
                     for e in data[kind].values()})
    assert owners == sorted(e["home_account_id"] for e in data["Account"].values())
    assert data["AppMetadata"], "what belongs to no identity was removed"
    return names


class Cache:
    def __init__(self):
        self.text = ""
        self.has_state_changed = False

    def deserialize(self, text):
        self.text = text

    def serialize(self):
        self.has_state_changed = False       # as msal's does
        return self.text


class App:
    """A stand-in for msal's application. `answers` are what Microsoft
    says to each check of the device code, in order."""
    answers: list = []
    flows_seen: list = []
    adds_the_five_seconds = True
    signs_in = ""      # the identity a completed sign-in adds to the cache
    new_flow: dict = {}

    def initiate_device_flow(self, scopes=None):
        return dict(App.new_flow)

    def __init__(self, client_id, authority=None, token_cache=None):
        self.cache = token_cache

    def acquire_token_by_device_flow(self, flow, exit_condition=None):
        App.flows_seen.append(flow)
        answer = App.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if answer.get("error") == "slow_down" and App.adds_the_five_seconds:
            # As msal does (oauth2cli/oauth2.py, _obtain_token_by_device_flow).
            flow["interval"] = flow.get("interval", 5) + 5
        if "access_token" in answer:
            self.cache.has_state_changed = True
            if App.signs_in:
                self.cache.text = token_cache(identities(self.cache.text or token_cache([])) + [App.signs_in])
        return answer


class Msal:
    SerializableTokenCache = Cache
    PublicClientApplication = App


@pytest.fixture()
def ms(monkeypatch, tmp_path):
    """A fake msal, a token file and a login-flow file of this test's own,
    and no waiting."""
    App.answers, App.flows_seen = [], []
    App.adds_the_five_seconds = True
    App.signs_in = ""
    App.new_flow = {"device_code": "dc", "user_code": "ABCD1234", "interval": 5,
                    "expires_at": time.time() + 900,
                    "verification_uri": "https://login.example.com/device"}
    monkeypatch.setattr(auth, "msal", Msal)
    monkeypatch.setattr(auth, "TOKEN_PATH", str(tmp_path / "token_cache.json"))
    monkeypatch.setattr(auth, "_token_path", lambda name=".token_cache.json": tmp_path / name)
    waits.clear()
    monkeypatch.setattr(auth.time, "sleep", waits.append)
    monkeypatch.setattr(accounts_api, "_login_flow", {})
    monkeypatch.setattr(accounts_api, "_login_done_id", "")
    return tmp_path


waits: list = []     # every wait the sign-in asked for, in seconds


def flow(**extra):
    """A device code issued a minute ago: checking it waits for nothing."""
    return {"device_code": "dc", "interval": 5, "expires_at": time.time() + 900,
            "gm_last_check": time.time() - 60, **extra}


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
    result, status = auth.complete_login_status(flow())
    assert (result["access_token"], status) == ("tok", auth.LOGIN_DONE)
    assert auth.complete_login(flow())["access_token"] == "tok"
    assert auth.complete_login(flow()) is False


# ── how often the code is checked ────────────────────────────────────

def test_a_click_long_after_the_code_was_shown_waits_for_nothing(ms):
    App.answers = [{"error": "authorization_pending"}]
    auth.complete_login_status(flow())
    assert waits == []


def test_a_click_right_after_the_code_was_shown_waits_the_rest_of_the_interval(ms):
    App.answers = [{"error": "authorization_pending"}]
    auth.complete_login_status(flow(gm_last_check=time.time() - 2))
    assert len(waits) == 1 and 2.5 < waits[0] <= 3


def test_two_clicks_in_a_row_are_a_whole_interval_apart(ms):
    App.answers = [{"error": "authorization_pending"}, {"error": "authorization_pending"}]
    mine = flow()
    auth.complete_login_status(mine)
    auth.complete_login_status(mine)
    assert len(waits) == 1 and 4.5 < waits[0] <= 5


def test_slow_down_makes_the_next_checks_five_seconds_further_apart(ms):
    """RFC 8628: after "slow_down" the interval grows by five seconds, and
    stays grown. msal adds them to the flow it is given; the flow is kept,
    so they hold across clicks, and nothing is added on top."""
    App.answers = [{"error": "slow_down"}, {"error": "slow_down"}, {"error": "authorization_pending"}]
    mine = flow()
    assert auth.complete_login_status(mine) == (None, auth.LOGIN_PENDING)
    assert mine["interval"] == 10
    auth.complete_login_status(mine)
    assert 9.5 < waits[-1] <= 10 and mine["interval"] == 15
    auth.complete_login_status(mine)
    assert 14.5 < waits[-1] <= 15 and mine["interval"] == 15


def test_the_five_seconds_are_msal_s_to_add_not_added_twice(ms):
    """With a library that did not add them, the interval stays as it was:
    adding them here as well made it 5, 15, 25."""
    App.adds_the_five_seconds = False
    App.answers = [{"error": "slow_down"}]
    mine = flow()
    auth.complete_login_status(mine)
    assert mine["interval"] == 5


def test_a_flow_with_no_record_of_its_last_check_waits_a_whole_interval(ms):
    App.answers = [{"error": "authorization_pending"}]
    mine = flow()
    del mine["gm_last_check"]
    auth.complete_login_status(mine)
    assert waits == [5.0]


def test_a_new_code_is_stamped_so_its_first_check_is_an_interval_away(ms, monkeypatch):
    issued = auth.get_login_url()["flow"]
    assert abs(issued["gm_last_check"] - time.time()) < 2


def test_no_code_from_microsoft_is_an_error_not_an_empty_code(ms):
    App.new_flow = {"error": "invalid_scope", "error_description": "The scope is not valid."}
    with pytest.raises(auth.LoginUnavailable, match="The scope is not valid"):
        auth.get_login_url()


# ── POST /auth/complete ──────────────────────────────────────────────

@pytest.fixture()
def started(ms, monkeypatch):
    """A sign-in started from the console; saving the account is recorded,
    not done."""
    saved = Saved()
    monkeypatch.setattr(accounts_api, "_save_signed_in_account", lambda result: saved.append(result))
    real_login_url = auth.get_login_url

    def login_url():
        data = real_login_url()
        data["flow"]["gm_last_check"] = time.time() - 60     # as if shown a minute ago
        return data

    monkeypatch.setattr(auth, "get_login_url", login_url)
    started_as = accounts_api.auth_login()
    assert started_as["user_code"] == "ABCD1234"
    saved.flow_id = started_as["flow_id"]
    return saved


class Saved(list):
    flow_id = ""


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
    assert accounts_api.auth_complete(started.flow_id) == {"success": True}
    assert accounts_api.auth_complete(started.flow_id) == {"success": True}
    assert len(started) == 1


def test_a_sign_in_is_never_answered_with_another_one_s_success(started):
    """One mailbox signs in; a second sign-in is started right after. Its
    "I entered the code" must be about its own code, not the first's yes."""
    first = started.flow_id
    App.answers = [{"access_token": "tok"}, {"error": "authorization_pending"}]
    assert accounts_api.auth_complete(first) == {"success": True}
    second = accounts_api.auth_login()["flow_id"]
    assert second != first
    assert accounts_api.auth_complete(second) == {"success": False, "reason": "pending"}
    assert accounts_api.auth_complete(first) == {"success": False, "reason": "no_flow"}
    assert len(started) == 1


def test_a_code_asked_for_during_a_check_waits_for_it_and_is_not_wiped(started, monkeypatch):
    """The race itself: while the first sign-in is being checked, a new
    code is asked for. The new sign-in must still be there afterwards."""
    first = started.flow_id
    checking, go_on = threading.Event(), threading.Event()
    real = auth.complete_login_status

    def slow_check(flow):
        checking.set()
        assert go_on.wait(10)
        return real(flow)

    monkeypatch.setattr(auth, "complete_login_status", slow_check)
    App.answers = [{"access_token": "tok"}, {"error": "authorization_pending"}]
    answers = {}
    a = threading.Thread(target=lambda: answers.update(first=accounts_api.auth_complete(first)))
    a.start()
    assert checking.wait(10)
    b = threading.Thread(target=lambda: answers.update(second=accounts_api.auth_login()))
    b.start()
    b.join(0.3)
    assert b.is_alive(), "a new code was issued in the middle of a check"
    go_on.set()
    a.join(10)
    b.join(10)
    assert answers["first"] == {"success": True}
    second = answers["second"]["flow_id"]
    assert accounts_api.auth_complete(second) == {"success": False, "reason": "pending"}
    assert len(started) == 1


def test_a_pending_check_keeps_what_it_learned_across_a_restart(started, ms, monkeypatch):
    App.answers = [{"error": "slow_down"}]
    accounts_api.auth_complete(started.flow_id)
    monkeypatch.setattr(accounts_api, "_login_flow", {})      # a new backend process
    kept = auth.load_login_flow()
    assert kept["interval"] == 10 and kept["gm_flow_id"] == started.flow_id


def test_when_no_new_code_can_be_had_the_console_is_told_and_nothing_is_stored(started, ms):
    """Microsoft refuses to issue a code (it answered invalid_scope): the
    console must not be handed an empty code to show as "a new one"."""
    from fastapi import HTTPException
    before = auth.load_login_flow()
    App.new_flow = {"error": "invalid_scope", "error_description": "The scope is not valid."}
    with pytest.raises(HTTPException) as refused:
        accounts_api.auth_login()
    assert refused.value.status_code == 502 and "scope is not valid" in refused.value.detail
    assert auth.load_login_flow() == before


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
        f.write(token_cache([email]))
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


def _kept_with(acc_id):
    return identities(accounts.get_account_by_id(acc_id)["data"]["token_cache"])


def _in_token_file():
    with open(auth.TOKEN_PATH, encoding="utf-8") as f:
        return identities(f.read())


def test_an_account_keeps_only_its_own_tokens_not_the_whole_file(ms, account_db, monkeypatch):
    first = _signed_in_as(monkeypatch, ms, "mario.rossi@example.com")
    _token_file_of = ["mario.rossi@example.com", "anna.bianchi@example.com"]

    class Answer:
        def json(self):
            return {"mail": "anna.bianchi@example.com", "displayName": "Anna Bianchi"}

    import requests
    monkeypatch.setattr(requests, "get", lambda *a, **kw: Answer())
    with open(auth.TOKEN_PATH, "w", encoding="utf-8") as f:
        f.write(token_cache(_token_file_of))
    second = accounts_api._save_signed_in_account({"access_token": "tok"})
    assert _kept_with(first) == ["mario.rossi@example.com"]
    assert _kept_with(second) == ["anna.bianchi@example.com"]


def test_the_sign_in_name_tells_the_identity_when_the_mailbox_address_differs(ms, account_db, monkeypatch):
    class Answer:
        def json(self):
            return {"mail": "info@example.com", "displayName": "Mario Rossi"}

    import requests
    monkeypatch.setattr(requests, "get", lambda *a, **kw: Answer())
    with open(auth.TOKEN_PATH, "w", encoding="utf-8") as f:
        f.write(token_cache(["anna.bianchi@example.com", "mario.rossi@example.com"]))
    acc_id = accounts_api._save_signed_in_account({
        "access_token": "tok", "id_token_claims": {"preferred_username": "mario.rossi@example.com"}})
    assert _kept_with(acc_id) == ["mario.rossi@example.com"]
    saved = accounts.get_account_by_id(acc_id)
    assert (saved["email"], saved["data"]["username"]) == ("info@example.com", "mario.rossi@example.com")
    # signing in again as that name renews this account, whatever its address
    again = accounts_api._save_signed_in_account({
        "access_token": "tok", "id_token_claims": {"preferred_username": "mario.rossi@example.com"}})
    assert again == acc_id and len(accounts.get_accounts()) == 1


def test_the_watcher_writing_the_file_during_a_sign_in_does_not_change_whose_tokens_are_kept(
        ms, account_db, monkeypatch):
    """Anna is signed in. Mario signs in; between his tokens reaching the
    file and his account being saved, another process (the watcher,
    refreshing Anna's token) writes the file from what it had read before:
    Anna only. Mario's account must keep Mario's tokens, not Anna's, so
    that deleting Anna later leaves none of hers behind."""
    anna = accounts.add_microsoft_account("Anna", "anna.bianchi@example.com",
                                          token_cache(["anna.bianchi@example.com"]))
    _token_file(["anna.bianchi@example.com"])
    App.signs_in = "mario.rossi@example.com"
    App.answers = [{"access_token": "tok",
                    "id_token_claims": {"preferred_username": "mario.rossi@example.com"}}]
    result, status = auth.complete_login_status(flow())
    assert status == auth.LOGIN_DONE
    assert _in_token_file() == ["anna.bianchi@example.com", "mario.rossi@example.com"]

    _token_file(["anna.bianchi@example.com"])           # the other process's late write

    class Answer:
        def json(self):
            return {"mail": "mario.rossi@example.com", "displayName": "Mario Rossi"}

    import requests
    monkeypatch.setattr(requests, "get", lambda *a, **kw: Answer())
    mario = accounts_api._save_signed_in_account(result)
    assert _kept_with(mario) == ["mario.rossi@example.com"]

    accounts.delete_account(anna)
    assert _kept_with(mario) == ["mario.rossi@example.com"]


def test_a_completed_sign_in_reaches_the_token_file(ms):
    """Serializing the cache marks it as saved: the file must be written
    all the same."""
    App.signs_in = "mario.rossi@example.com"
    App.answers = [{"access_token": "tok"}]
    auth.complete_login_status(flow())
    assert _in_token_file() == ["mario.rossi@example.com"]


# ── deleting a Microsoft account ─────────────────────────────────────

def _token_file(usernames):
    with open(auth.TOKEN_PATH, "w", encoding="utf-8") as f:
        f.write(token_cache(usernames))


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
    assert _in_token_file() == ["anna.bianchi@example.com"]


def test_deleting_one_takes_its_tokens_out_of_the_other_s_copy_too(ms, account_db):
    """Accounts saved before each kept only its own tokens: the second one
    signed in holds the first one's as well."""
    both = token_cache(["mario.rossi@example.com", "anna.bianchi@example.com"])
    gone = accounts.add_microsoft_account("Mario", "mario.rossi@example.com", both)
    stays = accounts.add_microsoft_account("Anna", "anna.bianchi@example.com", both)
    _token_file(["mario.rossi@example.com", "anna.bianchi@example.com"])
    accounts.delete_account(gone)
    assert _kept_with(stays) == ["anna.bianchi@example.com"]


def test_a_token_read_in_progress_cannot_put_a_deleted_identity_back(ms, account_db):
    """Reading the file, using it and writing it back is one step: the
    removal waits for a read that has started, instead of being undone
    by its write."""
    _token_file(["mario.rossi@example.com", "anna.bianchi@example.com"])
    removed = threading.Event()

    def remove():
        auth.forget_identities(["mario.rossi@example.com"], others_remain=True)
        removed.set()

    with auth._token_file_lock:                     # a get_token in progress
        app, cache = auth._get_app()
        worker = threading.Thread(target=remove)
        worker.start()
        assert not removed.wait(0.3), "the identity was removed in the middle of a read"
        cache.has_state_changed = True
        auth._save_cache(cache)                     # ...which writes what it read
    worker.join(10)
    assert _in_token_file() == ["anna.bianchi@example.com"]


def test_another_process_that_read_the_file_before_cannot_put_the_identity_back(ms, account_db):
    """The watcher and the MCP server write the same file from their own
    process, where this one's lock means nothing. One of them read the
    file, the account was deleted, and then it writes what it had read."""
    gone = accounts.add_microsoft_account("Mario", "mario.rossi@example.com", "{}")
    accounts.add_microsoft_account("Anna", "anna.bianchi@example.com", "{}")
    _token_file(["mario.rossi@example.com", "anna.bianchi@example.com"])
    with open(auth.TOKEN_PATH, encoding="utf-8") as f:
        read_before = f.read()
    accounts.delete_account(gone)
    other_process = Cache()
    other_process.deserialize(read_before)
    other_process.has_state_changed = True
    auth._save_cache(other_process)
    assert _in_token_file() == ["anna.bianchi@example.com"]


def test_it_holds_when_the_last_microsoft_account_was_deleted_too(ms, account_db):
    gone = accounts.add_microsoft_account("Mario", "mario.rossi@example.com", "{}")
    _token_file(["mario.rossi@example.com"])
    with open(auth.TOKEN_PATH, encoding="utf-8") as f:
        read_before = f.read()
    accounts.delete_account(gone)
    auth._write_token_file(read_before)
    assert _in_token_file() == []


def test_a_deletion_that_lands_in_the_middle_of_a_write_is_not_undone(ms, monkeypatch):
    _token_file(["mario.rossi@example.com", "anna.bianchi@example.com"])
    with open(auth.TOKEN_PATH, encoding="utf-8") as f:
        text = f.read()
    real, calls = auth.forgotten_identities, []

    def deleted_meanwhile():
        calls.append(1)
        if len(calls) == 2:       # between the write and the second look
            auth._set_forgotten(["mario.rossi@example.com"])
        return real()

    monkeypatch.setattr(auth, "forgotten_identities", deleted_meanwhile)
    auth._write_token_file(text)
    assert _in_token_file() == ["anna.bianchi@example.com"]


def test_signing_in_again_takes_the_identity_off_the_forgotten_list(ms, account_db):
    gone = accounts.add_microsoft_account("Mario", "mario.rossi@example.com", "{}")
    accounts.add_microsoft_account("Anna", "anna.bianchi@example.com", "{}")
    _token_file(["mario.rossi@example.com", "anna.bianchi@example.com"])
    accounts.delete_account(gone)
    assert auth.forgotten_identities() == {"mario.rossi@example.com"}
    App.answers = [{"access_token": "tok",
                    "id_token_claims": {"preferred_username": "Mario.Rossi@example.com"}}]
    assert auth.complete_login_status(flow())[1] == auth.LOGIN_DONE
    assert auth.forgotten_identities() == frozenset()
    auth._write_token_file(token_cache(["mario.rossi@example.com", "anna.bianchi@example.com"]))
    assert _in_token_file() == ["anna.bianchi@example.com", "mario.rossi@example.com"]


def test_an_account_whose_address_is_not_its_sign_in_name_loses_its_tokens_too(ms, account_db):
    """A mailbox info@ signed in as mario.rossi@: the tokens are filed
    under the sign-in name, which the account now keeps."""
    gone = accounts.add_microsoft_account("Info", "info@example.com", "{}",
                                          username="mario.rossi@example.com")
    accounts.add_microsoft_account("Anna", "anna.bianchi@example.com", "{}")
    _token_file(["mario.rossi@example.com", "anna.bianchi@example.com"])
    accounts.delete_account(gone)
    assert _in_token_file() == ["anna.bianchi@example.com"]


def test_one_saved_before_the_sign_in_name_was_kept_is_told_by_its_own_tokens(ms, account_db):
    gone = accounts.add_microsoft_account("Info", "info@example.com",
                                          token_cache(["mario.rossi@example.com"]))
    accounts.add_microsoft_account("Anna", "anna.bianchi@example.com", "{}")
    _token_file(["mario.rossi@example.com", "anna.bianchi@example.com"])
    accounts.delete_account(gone)
    assert _in_token_file() == ["anna.bianchi@example.com"]


def test_deleting_a_duplicate_leaves_the_other_copy_signed_in(ms, account_db):
    """The same mailbox added twice (the command line used to do that):
    deleting one must not sign the other out."""
    mine = token_cache(["mario.rossi@example.com"])
    first = accounts.add_microsoft_account("Mario", "mario.rossi@example.com", mine)
    second = accounts.add_microsoft_account("Mario", "mario.rossi@example.com", mine)
    _token_file(["mario.rossi@example.com"])
    accounts.delete_account(second)
    assert _in_token_file() == ["mario.rossi@example.com"]
    assert _kept_with(first) == ["mario.rossi@example.com"]
    assert auth.forgotten_identities() == frozenset()


def test_new_tokens_keep_the_sign_in_name_saved_with_the_account(ms, account_db):
    acc_id = accounts.add_microsoft_account("Info", "info@example.com", "{}",
                                            username="mario.rossi@example.com")
    accounts.update_microsoft_token(acc_id, token_cache(["mario.rossi@example.com"]))
    assert accounts.get_account_by_id(acc_id)["data"]["username"] == "mario.rossi@example.com"


def test_requests_look_the_tokens_up_by_the_sign_in_name(ms, account_db):
    from gigamail.core import mail_router
    acc_id = accounts.add_microsoft_account("Info", "info@example.com", "{}",
                                            username="Mario.Rossi@example.com")
    mail_router._with_ms_context(accounts.get_account_by_id(acc_id))
    try:
        assert auth._current.get().email == "mario.rossi@example.com"
    finally:
        auth.clear_current_account()


def test_the_command_line_sign_in_renews_too_instead_of_adding_a_copy(ms, account_db, monkeypatch, capsys):
    from gigamail import cli
    monkeypatch.setattr("builtins.input", lambda prompt="": "")
    monkeypatch.setattr(auth, "signed_in_account", lambda result: (
        "Mario Rossi", "mario.rossi@example.com", "mario.rossi@example.com",
        token_cache(["mario.rossi@example.com"])))
    App.answers = [{"access_token": "tok"}, {"access_token": "tok"}]
    monkeypatch.setattr(auth, "_seconds_until_next_check", lambda flow: 0)
    assert cli.cmd_login(None) == 0
    assert cli.cmd_login(None) == 0
    assert [a["email"] for a in accounts.get_accounts()] == ["mario.rossi@example.com"]
    out = capsys.readouterr().out
    assert "aggiunto" in out and "aggiornato" in out


def test_the_command_line_says_when_no_code_can_be_had(ms, capsys):
    from gigamail import cli
    App.new_flow = {"error": "invalid_scope", "error_description": "The scope is not valid."}
    assert cli.cmd_login(None) == 1
    assert "The scope is not valid" in capsys.readouterr().out


def test_a_token_file_that_cannot_be_read_is_left_alone(ms, account_db):
    gone = accounts.add_microsoft_account("Mario", "mario.rossi@example.com", "not json")
    accounts.add_microsoft_account("Anna", "anna.bianchi@example.com", "not json")
    with open(auth.TOKEN_PATH, "w", encoding="utf-8") as f:
        f.write("not json")
    accounts.delete_account(gone)
    with open(auth.TOKEN_PATH, encoding="utf-8") as f:
        assert f.read() == "not json"
    assert [a["email"] for a in accounts.get_accounts()] == ["anna.bianchi@example.com"]


def test_an_address_the_cache_does_not_hold():
    """Taking it out changes nothing. Asking for it alone gives nothing:
    never the other accounts' tokens in its place."""
    both = token_cache(["mario.rossi@example.com", "anna.bianchi@example.com"])
    assert auth.only_identity(both, "info@example.com") == ""
    assert auth.only_identity("not json", "info@example.com") == ""
    assert auth.only_identity(both, "") == ""
    assert auth.without_identity(both, "info@example.com") == both
    assert identities(auth.only_identity(both, "ANNA.Bianchi@example.com")) == ["anna.bianchi@example.com"]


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
