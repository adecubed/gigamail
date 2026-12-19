"""The ping server: what GigaMail sends it, what it answers, the admin."""
import importlib
import json
import os
import sys
import types
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

HERE = Path(__file__).resolve().parents[1]


@pytest.fixture
def server(tmp_path, monkeypatch):
    # PING_TEST_DATABASE_URL runs the same tests on a Postgres, as on Render
    pg = os.environ.get("PING_TEST_DATABASE_URL", "")
    if pg:
        import psycopg
        with psycopg.connect(pg) as conn:
            conn.execute("DROP TABLE IF EXISTS installs, pings, notices, deliveries, answers")
        monkeypatch.setenv("DATABASE_URL", pg)
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setenv("PING_SQLITE", str(tmp_path / "ping.db"))
    monkeypatch.setenv("ADMIN_TOKEN", "test-token")
    monkeypatch.syspath_prepend(str(HERE))
    for name in ("app", "db"):
        sys.modules.pop(name, None)
    app = importlib.import_module("app")
    app._hits.clear()
    client = TestClient(app.app)
    client.cookies.set(app.COOKIE, app.session_value())
    client.app_module = app
    return client


def anonymous(server):
    """A client without the admin cookie."""
    return TestClient(server.app_module.app)


def ping(client, iid=None, version="0.6.10", os_name="macos"):
    return client.post("/ping", json={"id": iid or str(uuid.uuid4()), "version": version, "os": os_name})


def add_notice(server, payload, active=True, **target):
    r = server.post("/admin/notices", data={
        "payload": json.dumps(payload), "active": "1" if active else "",
        "target_version": target.get("version", ""), "target_os": target.get("os", "")},
        follow_redirects=False)
    assert r.status_code == 303 and "error" not in r.headers["location"], r.headers["location"]
    with server.app_module.db.tx() as cur:
        return cur.execute("SELECT id FROM notices ORDER BY created_at DESC LIMIT 1").fetchone()[0]


def test_a_ping_is_counted_once_a_day(server):
    iid = str(uuid.uuid4())
    assert ping(server, iid).status_code == 204
    assert ping(server, iid).status_code == 204
    ping(server)
    with server.app_module.db.tx() as cur:
        assert cur.execute("SELECT COUNT(*) FROM pings").fetchone()[0] == 2
        assert cur.execute("SELECT COUNT(*) FROM installs").fetchone()[0] == 2


def test_only_the_three_fields_and_only_well_formed(server):
    good = {"id": str(uuid.uuid4()), "version": "0.6.10", "os": "linux"}
    assert server.post("/ping", json=good).status_code == 204
    for bad in ({**good, "id": "not-a-uuid"}, {**good, "version": "0.6.10.1"},
                {**good, "os": "beos"}, {"id": good["id"]}, ["x"]):
        assert server.post("/ping", json=bad).status_code == 400
    assert server.post("/ping", content=b"x" * 5000).status_code == 400
    with server.app_module.db.tx() as cur:
        row = cur.execute("SELECT * FROM pings LIMIT 1").fetchone()
    assert len(row) == 4 and row[1:] == (good["id"], "0.6.10", "linux")   # no address, nothing else


def test_a_notice_goes_to_each_install_once_and_passes_gigamails_own_check(server):
    app = server.app_module
    nid = add_notice(server, app.TEMPLATE_SURVEY)
    iid = str(uuid.uuid4())
    r = ping(server, iid)
    assert r.status_code == 200
    notice = r.json()["notice"]
    assert notice["id"] == nid and notice["kind"] == "survey"
    assert ping(server, iid).status_code == 204          # not twice
    assert ping(server).status_code == 200               # another install gets it

    # the app keeps it as it arrives (the client's own validation)
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
    from gigamail.core import telemetry
    kept = telemetry.clean_notice(notice)
    assert kept and [q["id"] for q in kept["questions"]] == ["approve", "missing"]
    assert telemetry.clean_notice(add_and_get(server, app.TEMPLATE_MESSAGE))["link"] == "https://gigamail.ai"


def add_and_get(server, payload):
    with server.app_module.db.tx() as cur:
        cur.execute("UPDATE notices SET active = 0")
    add_notice(server, payload)
    return ping(server).json()["notice"]


def test_a_notice_can_be_meant_for_one_version_or_system(server):
    add_notice(server, server.app_module.TEMPLATE_MESSAGE, version="0.6.10", os="windows")
    assert ping(server, os_name="macos").status_code == 204
    assert ping(server, version="0.6.9", os_name="windows").status_code == 204
    assert ping(server, os_name="windows").status_code == 200


def test_a_stopped_notice_is_not_sent(server):
    nid = add_notice(server, server.app_module.TEMPLATE_MESSAGE, active=False)
    assert ping(server).status_code == 204
    server.post(f"/admin/notices/{nid}/toggle")
    assert ping(server).status_code == 200


def test_answers_only_from_an_install_that_got_the_survey_and_once(server):
    nid = add_notice(server, server.app_module.TEMPLATE_SURVEY)
    iid = str(uuid.uuid4())
    body = {"id": iid, "notice": nid, "answers": {"approve": "terminal", "missing": "Signatures"}}
    assert server.post("/answers", json=body).status_code == 404     # not delivered yet
    ping(server, iid)
    assert server.post("/answers", json=body).status_code == 204
    assert server.post("/answers", json={**body, "answers": {"approve": "console"}}).status_code == 204
    with server.app_module.db.tx() as cur:
        rows = cur.execute("SELECT answers FROM answers").fetchall()
    assert [json.loads(r[0]) for r in rows] == [{"approve": "terminal", "missing": "Signatures"}]
    for bad in ({**body, "answers": {}}, {**body, "answers": {"x": {"y": 1}}}, {**body, "id": "x"}):
        assert server.post("/answers", json=bad).status_code == 400
    page = server.get(f"/admin/notices/{nid}").text
    assert "From Claude/Codex (terminal)</td><td>1" in page and "Signatures" in page


def test_a_wrong_notice_is_refused_before_it_goes_out(server):
    for payload, why in [({"kind": "banner", "title": "x"}, "kind"),
                         ({"kind": "message", "title": "x", "text": "y", "link": "http://x.com"}, "https"),
                         ({"kind": "survey", "title": "x", "questions": []}, "questions")]:
        r = server.post("/admin/notices", data={"payload": json.dumps(payload)}, follow_redirects=False)
        assert "error" in r.headers["location"] and why in r.headers["location"]
    r = server.post("/admin/notices", data={"payload": "{not json"}, follow_redirects=False)
    assert "error" in r.headers["location"]


def test_the_admin_needs_the_token(server):
    other = anonymous(server)
    for path in ("/admin", "/admin/notices"):
        r = other.get(path, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/admin/login"
    r = other.post("/admin/notices", data={"payload": "{}"}, follow_redirects=False)
    assert r.headers["location"] == "/admin/login"
    assert other.post("/admin/login", data={"token": "wrong"},
                      follow_redirects=False).headers["location"].endswith("error=1")
    ok = other.post("/admin/login", data={"token": "test-token"}, follow_redirects=False)
    assert ok.status_code == 303 and "gm_admin=" in ok.headers["set-cookie"]
    assert "HttpOnly" in ok.headers["set-cookie"] and "Secure" in ok.headers["set-cookie"]


def test_no_admin_token_no_admin(server, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "")
    other = anonymous(server)
    assert other.post("/admin/login", data={"token": ""},
                      follow_redirects=False).headers["location"].endswith("error=1")
    assert server.get("/admin", follow_redirects=False).status_code == 303


def test_the_numbers_page_counts_actives_and_new_installs(server):
    for os_name in ("windows", "macos", "macos"):
        ping(server, os_name=os_name)
    page = server.get("/admin").text
    assert "Active today<b>3</b>" in page and "Installs ever seen<b>3</b>" in page
    assert "<td>macos</td><td>2</td>" in page


def test_what_comes_from_a_notice_is_escaped_in_the_admin(server):
    payload = {"kind": "message", "title": "<script>alert(1)</script>", "text": "x"}
    add_notice(server, payload)
    page = server.get("/admin/notices").text
    assert "<script>alert(1)" not in page and "&lt;script&gt;" in page


def test_too_many_requests_from_one_address(server, monkeypatch):
    app = server.app_module
    # The limit counts per wall-clock minute: with the real clock, a run
    # that crossed the turn of a minute started a new count and never
    # reached the limit (204 instead of 429, seen in CI at hh:mm:00).
    clock = types.SimpleNamespace(**{k: v for k, v in vars(app.time).items()
                                     if not k.startswith("__")})
    clock.time = lambda: 1_800_000_030.0
    monkeypatch.setattr(app, "time", clock)
    codes = [ping(server).status_code for _ in range(app.RATE + 2)]
    assert codes[-1] == 429 and codes[0] == 204
