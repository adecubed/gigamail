"""The console's "waiting for you" panel: pending requests say who sends
them once approved, and recently decided ones say what happened.

Before this the new console showed only the requests its own agent bar
raised: a draft the watcher prepared from a rule was visible on Telegram
and in `gigamail approvals list`, and nowhere on screen.
"""
import importlib
import time

import pytest
from fastapi.testclient import TestClient

from gigamail import policy
from gigamail.core import rules as rules_mod


@pytest.fixture(autouse=True)
def isolated_store(tmp_path):
    policy.set_store(policy.ApprovalStore(tmp_path / "approvals.db"))
    yield
    policy.set_store(None)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ADE_CONSOLE_TOKEN", "tok")
    from gigamail import http_api
    importlib.reload(http_api)
    with TestClient(http_api.app, headers={"X-ADE-Token": "tok"}) as c:
        yield c
    monkeypatch.delenv("ADE_CONSOLE_TOKEN")
    importlib.reload(http_api)


def _request(to="mario.rossi@example.com", ttl=900.0, tool="send_mail"):
    preview = {"to": to, "subject": "Visit", "body": "hello"}
    return policy.store().create(tool, {"to": to}, preview, ttl=ttl)


def _born_from_rule(rid):
    # a rule's draft is a reply_mail request, sent by the watcher's path
    rules_mod.store().record("rule_x", 1, "m1", "mario.rossi@example.com",
                             "awaiting_approval", request_id=rid)


def test_pending_requests_say_who_completes_them(client):
    agent_rid = _request()
    watcher_rid = _request(to="anna.bianchi@example.com")
    _born_from_rule(watcher_rid)
    by_id = {r["request_id"]: r for r in client.get("/approvals").json()}
    assert by_id[agent_rid]["completed_by"] == "agent"
    assert by_id[watcher_rid]["completed_by"] == "watcher"
    assert by_id[agent_rid]["preview"]["subject"] == "Visit"


def test_recent_lists_what_was_decided_and_how_it_went(client):
    rejected = _request()
    policy.store().reject(rejected, by="console:tester")
    sent = _request(to="anna.bianchi@example.com")
    policy.store().approve(sent, by="console:tester")
    assert policy.store().consume_approved(sent, "send_mail")
    policy.store().record_outcome(sent, "ok", {"accepted": 1})
    still_waiting = _request(to="luca.verdi@example.com")
    expired = _request(to="old@example.com", ttl=0.001)
    time.sleep(0.01)

    recent = {r["request_id"]: r for r in client.get("/approvals/recent").json()}
    assert set(recent) == {rejected, sent, expired}
    assert recent[rejected]["status"] == "rejected"
    assert recent[rejected]["decided_by"] == "console:tester"
    assert recent[sent]["status"] == "executed"
    assert recent[sent]["execution_outcome"] == "ok"
    assert recent[sent]["provider_result"] == {"accepted": 1}
    assert recent[expired]["status"] == "pending" and recent[expired]["expired"] is True
    # the one still waiting is in the pending list, not here
    assert [r["request_id"] for r in client.get("/approvals").json()] == [still_waiting]


def test_recent_window_is_bounded(client):
    rid = _request()
    policy.store().reject(rid, by="console:tester")
    assert client.get("/approvals/recent?hours=0").json() == []
    assert client.get("/approvals/recent?hours=-5").json() == []
    assert [r["request_id"] for r in client.get("/approvals/recent?hours=99999").json()] == [rid]


def test_approving_reports_who_sends(client, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_CONSENT_BACKEND", "allow")
    monkeypatch.setenv("ADE_MAIL_DRYRUN", "1")
    agent_rid = _request()
    watcher_rid = _request(to="anna.bianchi@example.com", tool="reply_mail")
    _born_from_rule(watcher_rid)
    r = client.post(f"/approvals/{agent_rid}/approve")
    assert r.status_code == 200 and r.json()["completed_by"] == "agent"
    r = client.post(f"/approvals/{watcher_rid}/approve")
    assert r.status_code == 200 and r.json()["completed_by"] == "watcher"
    # a rule's draft is sent here too (dry run: consumed, nothing leaves)
    assert r.json()["status"] == "executed" and r.json()["outcome"] == "dryrun"
    assert policy.store().get(watcher_rid)["status"] == policy.EXECUTED
    assert rules_mod.store().get_handled("rule_x", "m1")["status"] == "sent"


def test_an_agent_request_approved_here_is_executed_by_gigamail(client, monkeypatch):
    """Approved from this page (or Telegram, or the CLI) a request of the
    agent stayed "approved" for good: only the agent bar made the agent
    call the tool again. GigaMail now completes it with the stored
    arguments, and says what happened."""
    from gigamail import consent, server
    monkeypatch.setattr(consent, "require_human", lambda reason: True)
    monkeypatch.delenv("ADE_MAIL_DRYRUN", raising=False)
    sent = []
    monkeypatch.setitem(server.APPROVED_EXECUTORS, "send_mail",
                        lambda a: sent.append(a) or {"success": True, "provider_result": {"accepted": [a["to"]]}})
    rid = _request()
    r = client.post(f"/approvals/{rid}/approve")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "executed" and r.json()["outcome"] == "ok"
    assert sent == [{"to": "mario.rossi@example.com"}]
    rec = policy.store().get(rid)
    assert rec["status"] == policy.EXECUTED and rec["execution_outcome"] == "ok"
    # a second approval cannot send it again
    assert client.post(f"/approvals/{rid}/approve").status_code == 409

    # a failure is recorded and reported, not hidden behind "approved"
    monkeypatch.setitem(server.APPROVED_EXECUTORS, "send_mail",
                        lambda a: (_ for _ in ()).throw(RuntimeError("SMTP down")))
    rid2 = _request(to="anna.bianchi@example.com")
    r = client.post(f"/approvals/{rid2}/approve")
    assert r.status_code == 200
    assert r.json()["status"] == "executed" and r.json()["outcome"] == "failed"
    assert "SMTP down" in r.json()["error"]
    # a watcher draft goes out now, by the watcher's own send path
    from gigamail.watcher import execution
    gone = []
    monkeypatch.setattr(execution, "_execute_reply",
                        lambda rid, a: gone.append(rid) or policy.store().consume_approved(rid, "reply_mail") and {"success": True})
    rid3 = _request(to="w@example.com", tool="reply_mail")
    _born_from_rule(rid3)
    r = client.post(f"/approvals/{rid3}/approve").json()
    assert r["status"] == "executed" and r["completed_by"] == "watcher", r
    assert gone == [rid3]
    assert rules_mod.store().get_handled("rule_x", "m1")["status"] == "sent"


def test_approved_requests_nobody_sent_are_resumed(client, monkeypatch):
    """An approval taken by an older backend, or lost half-way, left the
    request "approved" for good and the card said "executing" for days.
    The backend's sweep completes it, and the audit says it was resumed."""
    from gigamail import completion, server
    sent = []
    monkeypatch.setitem(server.APPROVED_EXECUTORS, "send_mail",
                        lambda a: sent.append(a["to"]) or {"success": True})
    old = _request(to="left@example.com")
    policy.store().approve(old, by="console:older-backend")
    _decided_ago(old, 300)
    just_now = _request(to="clicked@example.com")
    policy.store().approve(just_now, by="console:tester (console click)")
    expired = _request(to="late@example.com")
    assert policy.store().approve(expired, by="console:older-backend")
    # Expire it after the approval: with a 10 ms TTL the slower Windows
    # runners reached approve() already past the deadline, and the
    # request stayed pending.
    with policy.store()._conn() as conn:
        conn.execute("UPDATE approvals SET expires_at=? WHERE request_id=?",
                     (time.time() - 60, expired))
    still_pending = _request(to="pending@example.com")
    audit = []
    monkeypatch.setattr(policy, "audit", lambda tool, args, outcome, *a, **k: audit.append((args.get("request_id"), outcome)))
    reps = completion.complete_left_behind()
    assert [r["request_id"] for r in reps] == [old]
    assert reps[0]["status"] == "executed" and reps[0]["outcome"] == "ok"
    assert sent == ["left@example.com"]
    assert (old, "approval_resumed") in audit
    assert policy.store().get(still_pending)["status"] == policy.PENDING
    assert policy.store().get(expired)["status"] == policy.APPROVED
    # approved a moment ago: the click that approved it is sending it,
    # the sweep does not race it
    assert policy.store().get(just_now)["status"] == policy.APPROVED
    # nothing left: the sweep is idempotent
    assert completion.complete_left_behind() == []


def _decided_ago(request_id, seconds):
    with policy.store()._conn() as conn:
        conn.execute("UPDATE approvals SET decided_at=? WHERE request_id=?",
                     (time.time() - seconds, request_id))


def test_a_completion_that_lost_the_race_reports_the_send_not_a_failure(client, monkeypatch):
    """The click's completion and the sweep both reached an approved
    request; consume is atomic, so one sent it. The loser read "approval
    no longer valid" and the window said the send had failed, while the
    mail had gone. The loser now reports what the record says."""
    from gigamail import completion, server
    monkeypatch.setitem(server.APPROVED_EXECUTORS, "send_mail",
                        lambda a: {"success": True})
    rid = _request(to="once@example.com")
    policy.store().approve(rid, by="console:tester (console click)")
    # the other path wins the consume and completes the send
    assert policy.store().consume_approved(rid, "send_mail")
    policy.store().record_outcome(rid, "ok", {"accepted": 1})
    rep = completion.complete(rid)
    assert rep["status"] == "executed"
    assert rep["outcome"] == "ok"
    assert rep["error"] == ""
    # a request that does not exist still reports the reason
    rep = completion.complete("req_nobody")
    assert rep["outcome"] == "failed" and "not found" in rep["error"]


def test_edit_closes_the_request_with_a_note_and_requeues_a_rule_draft(client, monkeypatch):
    """The popup's Edit: a request is frozen to what would run, so editing
    closes this one with a note; a draft born from a rule is redrafted
    by the watcher with it."""
    from gigamail.http_api import console_click
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        H = {console_click.HEADER: secret}
        rid = _request()
        _born_from_rule(rid)
        assert client.post(f"/approvals/{rid}/edit", json={"note": "shorter"}).status_code == 403
        assert client.post(f"/approvals/{rid}/edit", json={"note": " "}, headers=H).status_code == 400
        r = client.post(f"/approvals/{rid}/edit", json={"note": "shorter"}, headers=H)
        assert r.status_code == 200 and r.json()["requeued"] is True
        assert policy.store().get(rid)["status"] == policy.REJECTED
        h = rules_mod.store().get_handled("rule_x", "m1")
        assert h["status"] == "retry" and h["feedback"] == "shorter"
        # the agent's own request: closed, the note is for the agent
        rid2 = _request(to="anna.bianchi@example.com")
        r = client.post(f"/approvals/{rid2}/edit", json={"note": "add the price"}, headers=H)
        assert r.status_code == 200 and r.json()["requeued"] is False
        assert client.post(f"/approvals/{rid2}/edit", json={"note": "x"}, headers=H).status_code == 409
    finally:
        console_click.set_secret("")


def test_amend_rewrites_the_text_and_the_approval_sends_the_corrected_version(client, monkeypatch):
    """The window's in-place edit: the person corrects the body (and the
    subject) of a pending request, then approves it; GigaMail sends the
    corrected text, not what the agent asked. The addressing cannot be
    touched, a request without a body has nothing to amend, and only a
    console click can do it."""
    from gigamail import consent, server
    from gigamail.http_api import console_click
    # the real consent backend would open the OS prompt (and wait for it)
    monkeypatch.setattr(consent, "require_human", lambda reason: True)
    monkeypatch.delenv("ADE_MAIL_DRYRUN", raising=False)
    sent = []
    monkeypatch.setitem(server.APPROVED_EXECUTORS, "send_mail",
                        lambda a: sent.append(a) or {"success": True})
    original = {"to": "mario.rossi@example.com", "subject": "Visit", "body": "at 5pm"}
    rid = policy.store().create("send_mail", dict(original),
                                {"to": original["to"], "subject": "Visit", "body": "at 5pm"})
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        H = {console_click.HEADER: secret}
        assert client.post(f"/approvals/{rid}/amend", json={"body": "at 6pm"}).status_code == 403
        assert client.post(f"/approvals/{rid}/amend", json={}, headers=H).status_code == 400
        bare = _request()   # {"to": ...} only: nothing to rewrite
        r = client.post(f"/approvals/{bare}/amend", json={"body": "x"}, headers=H)
        assert r.status_code == 400 and "no body" in r.json()["detail"]
        r = client.post(f"/approvals/{rid}/amend",
                        json={"body": "at 6pm", "subject": "Visit, new time",
                              "to": "someone.else@example.com"}, headers=H)
        assert r.status_code == 200, r.text
        assert r.json()["preview"]["body"] == "at 6pm"
        rec = policy.store().get(rid)
        assert rec["status"] == policy.PENDING
        assert rec["args"] == {"to": original["to"], "subject": "Visit, new time", "body": "at 6pm"}
        assert rec["preview"]["subject"] == "Visit, new time"
        # the amended request no longer answers for the agent's original payload
        assert policy.store().find_pending("send_mail", original) is None
        assert policy.store().find_pending("send_mail", rec["args"]) == rid
        # the same text again changes nothing
        assert client.post(f"/approvals/{rid}/amend", json={"body": "at 6pm"}, headers=H).status_code == 409
        assert client.post(f"/approvals/{rid}/approve").status_code == 200
        assert sent == [{"to": original["to"], "subject": "Visit, new time", "body": "at 6pm"}]
        # once decided, the text is frozen
        assert client.post(f"/approvals/{rid}/amend", json={"body": "at 7pm"}, headers=H).status_code == 409
    finally:
        console_click.set_secret("")


def test_the_reply_alert_popup_reads_the_context_and_queues_the_instruction(client, monkeypatch):
    from gigamail.core import mail_router
    from gigamail.http_api import console_click
    from gigamail.watcher import tg_risposte
    monkeypatch.setattr(mail_router, "get_message",
                        lambda **kw: {"bodyPreview": "Quanto costa il trilocale?"})
    key = tg_risposte.register_context(1, {"id": "m7", "subject": "Info",
                                           "from": {"emailAddress": {"name": "Bruna", "address": "bruna@example.com"}}})
    assert client.get("/alerts/nope1234").status_code == 404
    ctx = client.get(f"/alerts/{key}").json()
    assert ctx["mittente"] == "bruna@example.com" and ctx["testo"].startswith("Quanto costa")
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        H = {console_click.HEADER: secret}
        assert client.post(f"/alerts/{key}/reply", json={"instruction": "ok"}).status_code == 403
        assert client.post(f"/alerts/{key}/reply", json={"instruction": " "}, headers=H).status_code == 400
        # Draft: no instruction, a reply of the agent's own
        assert client.post(f"/alerts/{key}/reply", json={"instruction": "", "auto": True},
                           headers=H).status_code == 200
        assert client.post(f"/alerts/{key}/reply", json={"instruction": "ok, va bene"}, headers=H).status_code == 200
        assert rules_mod.store().kv_keys(tg_risposte._KV_DESKTOP)
    finally:
        console_click.set_secret("")


def _b64(data: bytes) -> str:
    import base64
    return base64.b64encode(data).decode("ascii")


def test_a_person_adds_a_file_from_anywhere_to_a_draft_and_it_is_sent(client, monkeypatch):
    """Correcting a draft, the person attaches a file that is not among the
    account's registered ones: it joins the request (arguments and
    preview), the approval sends those bytes, and only a console click
    can do it. A program, a second file under a name already taken, a
    request that sends no mail and a decided request are refused."""
    from gigamail import consent, server
    from gigamail.core import attachments
    from gigamail.http_api import console_click
    monkeypatch.setattr(consent, "require_human", lambda reason: True)
    monkeypatch.delenv("ADE_MAIL_DRYRUN", raising=False)
    sent = []
    monkeypatch.setitem(
        server.APPROVED_EXECUTORS, "send_mail",
        lambda a: sent.append(attachments.payload(a.get("attachments"))) or {"success": True})
    args = {"to": "mario.rossi@example.com", "subject": "Visit", "body": "at 5pm"}
    rid = policy.store().create("send_mail", dict(args), dict(args))
    plan = {"name": "C:/somewhere/else/floor plan.pdf", "data_b64": _b64(b"%PDF plan")}
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        H = {console_click.HEADER: secret}
        url = f"/approvals/{rid}/amend"
        assert client.post(url, json={"attachments": [plan]}).status_code == 403
        r = client.post(url, json={"attachments": [{"name": "setup.exe", "data_b64": _b64(b"MZ")}]},
                        headers=H)
        assert r.status_code == 400 and "setup.exe" in r.json()["detail"]
        r = client.post(url, json={"attachments": [{"name": "x.pdf", "data_b64": "not base64!"}]},
                        headers=H)
        assert r.status_code == 400
        assert "attachments" not in policy.store().get(rid)["args"]

        r = client.post(url, json={"attachments": [plan]}, headers=H)
        assert r.status_code == 200, r.text
        rec = policy.store().get(rid)
        assert rec["status"] == policy.PENDING and rec["args"]["body"] == "at 5pm"
        (att,) = rec["args"]["attachments"]
        # the name is kept without the path it came with, and is not the stored path
        assert att["name"] == "floor plan.pdf" and att["added_by"] == "person"
        assert att["size"] == len(b"%PDF plan") and "floor plan" not in att["path"]
        assert [p["name"] for p in rec["preview"]["attachments"]] == ["floor plan.pdf"]
        assert policy.store().find_pending("send_mail", args) is None

        # the same file again changes nothing; another one under its name is refused
        assert client.post(url, json={"attachments": [plan]}, headers=H).status_code == 409
        r = client.post(url, json={"attachments": [{"name": "floor plan.pdf",
                                                    "data_b64": _b64(b"other")}]}, headers=H)
        assert r.status_code == 400 and "floor plan.pdf" in r.json()["detail"]
        # text and a second file in one go
        r = client.post(url, json={"body": "at 6pm", "attachments": [
            {"name": "terms.txt", "data_b64": _b64(b"terms")}]}, headers=H)
        assert r.status_code == 200, r.text
        assert [a["name"] for a in policy.store().get(rid)["args"]["attachments"]] == [
            "floor plan.pdf", "terms.txt"]

        # a request that sends no mail has nothing to attach a file to
        move = policy.store().create("move_message", {"message_id": "m1", "body": "x"}, {})
        assert client.post(f"/approvals/{move}/amend", json={"attachments": [plan]},
                           headers=H).status_code == 400

        assert client.post(f"/approvals/{rid}/approve").status_code == 200
        assert [(f["name"], f["data_b64"]) for f in sent[0]] == [
            ("floor plan.pdf", _b64(b"%PDF plan")), ("terms.txt", _b64(b"terms"))]
        assert client.post(url, json={"attachments": [
            {"name": "late.txt", "data_b64": _b64(b"late")}]}, headers=H).status_code == 409
    finally:
        console_click.set_secret("")


def test_an_added_file_changed_on_disk_stops_the_send(tmp_path, monkeypatch):
    """The copy kept with the request is checked like every attachment:
    different bytes at send time, nothing leaves."""
    from gigamail.core import attachments
    (att,) = attachments.stage("req_abc", [{"name": "terms.txt", "data_b64": _b64(b"terms")}])
    assert attachments.payload([att])[0]["data_b64"] == _b64(b"terms")
    with open(att["path"], "wb") as fh:
        fh.write(b"swapped")
    with pytest.raises(attachments.AttachmentChanged):
        attachments.payload([att])


def test_added_files_have_a_total_limit_and_stale_copies_are_removed(monkeypatch):
    import os

    from gigamail.core import attachments
    monkeypatch.setattr(attachments, "MAX_ADDED_BYTES", 10)
    existing = [{"name": "a.pdf", "sha256": "x", "size": 6}]
    with pytest.raises(ValueError):
        attachments.stage("req_big", [{"name": "b.pdf", "data_b64": _b64(b"12345")}], existing)
    assert not (attachments.staging_root() / "req_big").exists()
    with pytest.raises(ValueError):
        attachments.stage("../outside", [{"name": "b.pdf", "data_b64": _b64(b"1")}])

    (kept,) = attachments.stage("req_live", [{"name": "b.pdf", "data_b64": _b64(b"1")}])
    (gone,) = attachments.stage("req_done", [{"name": "b.pdf", "data_b64": _b64(b"1")}])
    (fresh,) = attachments.stage("req_fresh", [{"name": "b.pdf", "data_b64": _b64(b"1")}])
    old = time.time() - 2 * 3600
    for f in (kept, gone):
        os.utime(os.path.dirname(f["path"]), (old, old))
    assert attachments.discard_stale(lambda rid: rid == "req_live") == 1
    assert os.path.exists(kept["path"]) and os.path.exists(fresh["path"])
    assert not os.path.exists(gone["path"])


VERIFIED_CASES = ("create_rule", "update_identity")


@pytest.mark.parametrize("tool", VERIFIED_CASES)
def test_a_rule_request_always_asks_the_os_prompt_even_with_the_click(client, monkeypatch,
                                                                      tool):
    from gigamail import consent
    from gigamail.http_api import console_click
    asked = []
    answer = {"ok": False}

    def _require(reason):
        asked.append(reason)
        return answer["ok"]

    monkeypatch.setattr(consent, "require_human", _require)
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        H = {console_click.HEADER: secret}
        rid = _request(tool=tool)
        r = client.post(f"/approvals/{rid}/approve", headers=H)
        assert r.status_code == 403 and len(asked) == 1
        assert policy.store().get(rid)["status"] == policy.PENDING
        answer["ok"] = True
        monkeypatch.setattr("gigamail.completion.complete", lambda rid: {})
        r = client.post(f"/approvals/{rid}/approve", headers=H)
        assert r.status_code == 200 and len(asked) == 2
        assert policy.store().get(rid)["status"] == policy.APPROVED
    finally:
        console_click.set_secret("")


@pytest.mark.parametrize("tool", VERIFIED_CASES)
def test_a_rule_request_without_an_os_prompt_on_this_pc_stays_pending(client, monkeypatch,
                                                                      tool):
    from gigamail import consent
    from gigamail.http_api import console_click

    def unavailable(reason):
        raise consent.ConsentUnavailable("no verification backend")
    monkeypatch.setattr(consent, "require_human", unavailable)
    monkeypatch.setattr("gigamail.completion.complete",
                        lambda rid: (_ for _ in ()).throw(AssertionError("nothing runs")))
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        rid = _request(tool=tool)
        r = client.post(f"/approvals/{rid}/approve", headers={console_click.HEADER: secret})
        assert r.status_code == 503
        assert policy.store().get(rid)["status"] == policy.PENDING
    finally:
        console_click.set_secret("")


def test_one_request_carries_what_the_window_needs_to_draw_its_buttons(client):
    rule = client.get(f"/approvals/{_request(tool='create_rule')}").json()
    assert rule["editable"] is False and rule["verified"] is True
    delete = client.get(f"/approvals/{_request(tool='delete_rule')}").json()
    assert delete["editable"] is False and delete["verified"] is False
    identity = client.get(f"/approvals/{_request(tool='update_identity')}").json()
    assert identity["editable"] is False and identity["verified"] is True
    mail = client.get(f"/approvals/{_request()}").json()
    assert mail["editable"] is True and mail["verified"] is False


def test_a_file_search_is_fixed_and_not_verified(client):
    search = client.get(f"/approvals/{_request(tool='search_files')}").json()
    assert search["editable"] is False and search["verified"] is False


def test_a_file_search_cannot_be_saved_amended_or_edited(client):
    from gigamail.http_api import console_click
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        H = {console_click.HEADER: secret}
        rid = _request(tool="search_files")
        before = policy.store().get(rid)
        assert client.post(f"/approvals/{rid}/save", headers=H).status_code == 409
        assert client.post(f"/approvals/{rid}/amend", json={"body": "x"},
                           headers=H).status_code == 409
        assert client.post(f"/approvals/{rid}/edit", json={"note": "x"},
                           headers=H).status_code == 409
        assert policy.store().get(rid) == before
    finally:
        console_click.set_secret("")


def test_an_internet_search_is_fixed_and_not_verified(client):
    search = client.get(f"/approvals/{_request(tool='web_search')}").json()
    assert search["editable"] is False and search["verified"] is False


def test_an_internet_search_cannot_be_saved_amended_or_edited(client):
    from gigamail.http_api import console_click
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        H = {console_click.HEADER: secret}
        rid = _request(tool="web_search")
        before = policy.store().get(rid)
        assert client.post(f"/approvals/{rid}/save", headers=H).status_code == 409
        assert client.post(f"/approvals/{rid}/amend", json={"body": "x"},
                           headers=H).status_code == 409
        assert client.post(f"/approvals/{rid}/edit", json={"note": "x"},
                           headers=H).status_code == 409
        assert policy.store().get(rid) == before
    finally:
        console_click.set_secret("")


def test_an_internet_search_is_approved_by_the_click_without_the_os_prompt(client,
                                                                          monkeypatch):
    from gigamail import consent
    from gigamail.http_api import console_click
    asked = []
    monkeypatch.setattr(consent, "require_human", lambda reason: asked.append(reason) or True)
    monkeypatch.setattr("gigamail.completion.complete", lambda rid: {})
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        rid = _request(tool="web_search")
        r = client.post(f"/approvals/{rid}/approve", headers={console_click.HEADER: secret})
        assert r.status_code == 200 and asked == []
        assert policy.store().get(rid)["status"] == policy.APPROVED
    finally:
        console_click.set_secret("")


def test_a_file_search_is_approved_by_the_click_without_the_os_prompt(client, monkeypatch):
    from gigamail import consent
    from gigamail.http_api import console_click
    asked = []
    monkeypatch.setattr(consent, "require_human", lambda reason: asked.append(reason) or True)
    monkeypatch.setattr("gigamail.completion.complete", lambda rid: {})
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        rid = _request(tool="search_files")
        r = client.post(f"/approvals/{rid}/approve", headers={console_click.HEADER: secret})
        assert r.status_code == 200 and asked == []
        assert policy.store().get(rid)["status"] == policy.APPROVED
    finally:
        console_click.set_secret("")


def test_deleting_a_rule_is_approved_by_the_click_without_the_os_prompt(client, monkeypatch):
    from gigamail import consent
    from gigamail.http_api import console_click
    asked = []
    monkeypatch.setattr(consent, "require_human", lambda reason: asked.append(reason) or True)
    monkeypatch.setattr("gigamail.completion.complete", lambda rid: {})
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        rid = _request(tool="delete_rule")
        r = client.post(f"/approvals/{rid}/approve", headers={console_click.HEADER: secret})
        assert r.status_code == 200 and asked == []
        assert policy.store().get(rid)["status"] == policy.APPROVED
    finally:
        console_click.set_secret("")


@pytest.mark.parametrize("tool", VERIFIED_CASES)
def test_a_rule_request_cannot_be_saved_amended_or_edited(client, tool):
    from gigamail.http_api import console_click
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        H = {console_click.HEADER: secret}
        rid = _request(tool=tool)
        before = policy.store().get(rid)
        assert client.post(f"/approvals/{rid}/save", headers=H).status_code == 409
        assert client.post(f"/approvals/{rid}/amend", json={"body": "x"},
                           headers=H).status_code == 409
        assert client.post(f"/approvals/{rid}/edit", json={"note": "x"},
                           headers=H).status_code == 409
        assert policy.store().get(rid) == before
    finally:
        console_click.set_secret("")
