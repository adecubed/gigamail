"""The anonymous daily ping, and the message or survey that may answer it.

Downloads were visible, use was not: someone who uses GigaMail only from
Claude or Codex never opened the console, the only thing that showed an
install was alive. No test here touches the network: the server is a
local one, started by the test.
"""
import json
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from gigamail.core import telemetry as t

DAY = 24 * 3600
NOW = 1_800_000_000.0   # a fixed moment: the tests do not depend on the clock
_REAL_NOTIFY = t._notify

MESSAGE = {"id": "msg-1", "kind": "message",
           "title": {"it": "Ciao", "en": "Hello"},
           "text": {"it": "Una novità.", "en": "Something new."},
           "link": "https://example.com/news"}
SURVEY = {"id": "srv-1", "kind": "survey", "title": "A question", "intro": "Two minutes.",
          "questions": [
              {"id": "q1", "type": "choice", "label": "Where do you use it?",
               "options": ["Claude", "Codex", "Console"]},
              {"id": "q2", "type": "multi", "label": "Which mailboxes?",
               "options": [{"id": "ms", "label": {"it": "Microsoft", "en": "Microsoft"}},
                           {"id": "imap", "label": "IMAP"}]},
              {"id": "q3", "type": "text", "label": "Anything else?"}]}


class _Server:
    """A telemetry server of the test's own: records what it gets."""

    def __init__(self):
        self.pings, self.answers = [], []
        self.reply = None          # the notice to answer a ping with
        self.status = 204
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                (outer.pings if self.path == "/ping" else outer.answers).append(body)
                if self.path == "/ping" and outer.reply is not None:
                    raw = json.dumps({"notice": outer.reply}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return
                self.send_response(outer.status)
                self.end_headers()

            def log_message(self, *a):
                pass

        self.http = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_address[1]}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def close(self):
        self.http.shutdown()
        self.http.server_close()


@pytest.fixture
def server(tmp_path, monkeypatch):
    """Telemetry on, in a data folder of the test's own, against a local server."""
    srv = _Server()
    monkeypatch.setenv("GIGAMAIL_ROOT", str(tmp_path))
    monkeypatch.setenv("GIGAMAIL_TELEMETRY", "1")
    monkeypatch.setenv("GIGAMAIL_TELEMETRY_URL", srv.url)
    monkeypatch.setattr(t, "_version", lambda: "0.6.10")
    monkeypatch.setattr(t, "TIMEOUT", 2)
    monkeypatch.setattr(t, "_notify", lambda notice: None)
    # no thread from the console's backend either: it would outlive its test
    monkeypatch.setattr(t, "_started", True)
    yield srv
    srv.close()


def _state(tmp_path):
    return json.loads((tmp_path / "telemetry.json").read_text(encoding="utf-8"))


# --- the id -----------------------------------------------------------------

def test_the_id_is_made_once_and_reused(server, tmp_path):
    first = t.install_id()
    assert uuid.UUID(first).version == 4
    assert t.install_id() == first
    (tmp_path / "telemetry.json").unlink()      # the data folder was deleted
    assert t.install_id() != first


def test_a_second_process_reads_the_same_id(server, tmp_path):
    first = t.install_id()
    out = subprocess.run(
        [sys.executable, "-c", "from gigamail.core import telemetry as t; print(t.install_id())"],
        capture_output=True, text=True, timeout=60, cwd=str(Path(__file__).resolve().parent.parent / "src"))
    assert out.stdout.strip() == first


# --- the ping ---------------------------------------------------------------

def test_the_ping_carries_only_id_version_and_system(server):
    assert t.maybe_ping(NOW)
    assert server.pings == [{"id": t.install_id(), "version": "0.6.10", "os": t.os_name()}]
    assert t.os_name("win32") == "windows" and t.os_name("darwin") == "macos" and t.os_name("linux") == "linux"


def test_one_ping_a_day_whoever_asks(server, tmp_path):
    assert t.maybe_ping(NOW)
    assert not t.maybe_ping(NOW + 3600)         # the watcher, an hour later
    assert len(server.pings) == 1
    assert t.maybe_ping(NOW + DAY)              # the next UTC day
    assert len(server.pings) == 2
    assert _state(tmp_path)["last_ping"] == t._today(NOW + DAY)


def test_two_processes_starting_together_send_one_ping(server):
    # the first holds the lock while it sends: the second finds it and leaves
    with t._Lock(wait=0) as held:
        assert held.held
        assert not t.maybe_ping(NOW)
    assert server.pings == []
    assert t.maybe_ping(NOW)


def test_a_lock_left_by_a_dead_process_is_taken_over(server, tmp_path):
    import os
    lock = tmp_path / "telemetry.lock"
    lock.write_text("")
    old = time.time() - 10 * 60
    os.utime(lock, (old, old))
    assert t.maybe_ping(NOW)


def test_nothing_is_sent_when_switched_off_in_the_console(server):
    assert t.set_enabled(False) is False
    assert not t.maybe_ping(NOW)
    assert server.pings == []                   # not even an "off" ping
    assert t.set_enabled(True) is True
    assert t.maybe_ping(NOW)


def test_the_environment_variable_wins_over_the_switch(server, monkeypatch):
    t.set_enabled(True)
    for off in ("0", "false", "off", "no"):
        monkeypatch.setenv("GIGAMAIL_TELEMETRY", off)
        assert not t.enabled() and t.forced_off()
        assert not t.maybe_ping(NOW)
    assert server.pings == []


def test_switching_off_keeps_the_id(server):
    first = t.install_id()
    t.set_enabled(False)
    t.set_enabled(True)
    assert t.install_id() == first


def test_a_source_checkout_with_no_version_does_not_ping(server, monkeypatch):
    monkeypatch.setattr(t, "_version", lambda: "0.0.0+unknown")
    assert not t.maybe_ping(NOW)
    assert server.pings == []


def test_a_server_that_is_down_never_raises_and_is_tried_again_later(server, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_TELEMETRY_URL", "http://127.0.0.1:9")   # nothing listens
    assert t.maybe_ping(NOW) is False
    assert t.maybe_ping(NOW + 60) is False      # not hammered
    monkeypatch.setenv("GIGAMAIL_TELEMETRY_URL", server.url)
    assert t.maybe_ping(NOW + 60) is False      # still inside the hour
    assert t.maybe_ping(NOW + 3601) is True


def test_an_error_from_the_server_is_not_a_ping(server):
    server.status = 500
    assert t.maybe_ping(NOW) is False
    server.status = 204
    assert t.maybe_ping(NOW + 3601) is True


def test_start_returns_at_once_while_the_server_is_slow(server, monkeypatch):
    monkeypatch.setattr(t, "_started", False)
    answered = threading.Event()

    def slow_ping(now=None):
        answered.wait(30)
        raise SystemExit        # ends the thread
    monkeypatch.setattr(t, "maybe_ping", slow_ping)
    before = set(threading.enumerate())
    began = time.monotonic()
    t.start()
    took = time.monotonic() - began
    mine = [th for th in threading.enumerate()
            if th not in before and th.name == "gigamail-telemetry"]
    answered.set()
    assert took < 1
    # Left running, it woke up seconds later inside another test, with the
    # real functions back, and sent that test's notification.
    assert len(mine) == 1
    mine[0].join(5)
    assert not mine[0].is_alive()


def test_start_does_nothing_when_the_variable_switches_it_off(server, monkeypatch):
    monkeypatch.setattr(t, "_started", False)
    monkeypatch.setenv("GIGAMAIL_TELEMETRY", "0")
    t.start()
    assert t._started is False


def test_only_https_or_a_local_test_server(server, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_TELEMETRY_URL", "http://example.com")
    assert not t.maybe_ping(NOW)


# --- the notice -------------------------------------------------------------

def test_a_message_is_kept_until_shown_then_never_again(server):
    server.reply = MESSAGE
    assert t.maybe_ping(NOW)
    assert t.pending_notice("it") == {"id": "msg-1", "kind": "message", "title": "Ciao",
                                      "text": "Una novità.", "link": "https://example.com/news"}
    assert t.pending_notice("en")["title"] == "Hello"
    t.mark_seen("msg-1")
    assert t.pending_notice("it") is None
    assert t.maybe_ping(NOW + DAY)              # the server sends it again
    assert t.pending_notice("it") is None


def test_a_text_in_one_language_is_shown_to_everybody(server):
    server.reply = SURVEY
    t.maybe_ping(NOW)
    n = t.pending_notice("it")
    assert n["title"] == "A question"
    assert [q["type"] for q in n["questions"]] == ["choice", "multi", "text"]
    assert n["questions"][0]["options"][0] == {"id": "Claude", "label": "Claude"}
    assert n["questions"][1]["options"] == [{"id": "ms", "label": "Microsoft"}, {"id": "imap", "label": "IMAP"}]


def test_html_and_scripts_stay_text():
    n = t.clean_notice({"id": "m", "kind": "message", "title": "<b>Hi</b>",
                        "text": "<script>alert(1)</script>\x00\x07 ok"})
    assert n["title"] == {"en": "<b>Hi</b>"}
    assert n["text"] == {"en": "<script>alert(1)</script> ok"}     # control characters gone


def test_a_link_that_is_not_https_is_dropped():
    for link in ("http://example.com", "javascript:alert(1)", "file:///etc/passwd",
                 "gigamail://approve/req_1", "https://", "https://example.com/" + "a" * 600, 7):
        n = t.clean_notice({**MESSAGE, "link": link})
        assert n is not None and "link" not in n, link
    assert t.clean_notice(MESSAGE)["link"] == "https://example.com/news"


def test_fields_are_cut_to_their_caps():
    n = t.clean_notice({"id": "m", "kind": "message", "title": "t" * 999, "text": "x" * 9999})
    assert len(n["title"]["en"]) == t.MAX_TITLE and len(n["text"]["en"]) == t.MAX_TEXT
    many = {"id": "s", "kind": "survey", "title": "t",
            "questions": [{"id": f"q{i}", "type": "text", "label": "l" * 999} for i in range(9)]}
    n = t.clean_notice(many)
    assert len(n["questions"]) == t.MAX_QUESTIONS
    assert len(n["questions"][0]["label"]["en"]) == t.MAX_LABEL


def test_unknown_fields_are_ignored_and_anything_malformed_is_dropped():
    n = t.clean_notice({**MESSAGE, "run": "calc.exe", "set": {"telemetry": "1"}, "html": "<p>"})
    assert set(n) == {"id", "kind", "title", "text", "link"}
    for bad in (None, "text", [], {"id": "m"}, {"id": "m", "kind": "command", "title": "t", "text": "x"},
                {"id": "../x", "kind": "message", "title": "t", "text": "x"},
                {"id": "m", "kind": "message", "title": "", "text": "x"},
                {"id": "m", "kind": "message", "title": "t"},
                {"id": "s", "kind": "survey", "title": "t", "questions": []},
                {"id": "s", "kind": "survey", "title": "t",
                 "questions": [{"id": "q", "type": "choice", "label": "l", "options": ["only one"]}]},
                {"id": "s", "kind": "survey", "title": "t",
                 "questions": [{"id": "q", "type": "upload", "label": "l"}]}):
        assert t.clean_notice(bad) is None, bad


def test_a_malformed_answer_from_the_server_is_still_a_ping(server):
    server.reply = {"id": "m", "kind": "command", "run": "something"}
    assert t.maybe_ping(NOW)
    assert t.pending_notice("en") is None


def test_no_notice_is_shown_with_the_ping_switched_off(server):
    server.reply = MESSAGE
    t.maybe_ping(NOW)
    t.set_enabled(False)
    assert t.pending_notice("en") is None


# --- the answers ------------------------------------------------------------

def test_answers_go_back_with_the_same_id_and_only_for_the_questions_asked(server):
    server.reply = SURVEY
    t.maybe_ping(NOW)
    assert t.send_answers("srv-1", {"q1": "Codex", "q2": ["imap", "nope"], "q3": "x" * 900,
                                    "q9": "not asked", "q1b": {"a": 1}})
    assert server.answers == [{"id": t.install_id(), "notice": "srv-1",
                               "answers": {"q1": "Codex", "q2": ["imap"], "q3": "x" * t.MAX_ANSWER}}]
    assert t.pending_notice("en") is None       # answered: not shown again


def test_an_answer_that_is_not_one_of_the_options_is_not_sent(server):
    server.reply = SURVEY
    t.maybe_ping(NOW)
    assert not t.send_answers("srv-1", {"q1": "Something else", "q2": "imap"})
    assert server.answers == []


def test_no_answers_for_a_notice_that_is_not_the_one_waiting(server):
    server.reply = SURVEY
    t.maybe_ping(NOW)
    assert not t.send_answers("srv-2", {"q1": "Codex"})
    assert server.answers == []


# --- the notification, with the console closed -----------------------------

def test_one_desktop_notification_per_notice_ever(server, monkeypatch):
    shown = []
    monkeypatch.setattr(t, "_notify", lambda notice: shown.append(notice["id"]))
    server.reply = SURVEY
    t.maybe_ping(NOW)
    assert shown == []                          # the ping itself notifies nothing
    assert t.maybe_notify() is True
    assert t.maybe_notify() is False            # the watcher, a minute later
    t.maybe_ping(NOW + DAY)
    assert t.maybe_notify() is False
    assert shown == ["srv-1"]


def test_no_notification_for_a_notice_already_shown_or_with_the_ping_off(server, monkeypatch):
    shown = []
    monkeypatch.setattr(t, "_notify", lambda notice: shown.append(notice["id"]))
    server.reply = MESSAGE
    t.maybe_ping(NOW)
    t.set_enabled(False)
    assert t.maybe_notify() is False
    t.set_enabled(True)
    t.mark_seen("msg-1")                        # read in the console meanwhile
    assert t.maybe_notify() is False
    assert shown == []


def test_a_notification_that_fails_never_raises(server, monkeypatch):
    def boom(notice):
        raise OSError("no notification service")
    monkeypatch.setattr(t, "_notify", boom)
    server.reply = MESSAGE
    t.maybe_ping(NOW)
    assert t.maybe_notify() is False


def test_no_notification_while_the_console_is_open(server, tmp_path, monkeypatch):
    shown = []
    monkeypatch.setattr(t, "_notify", lambda notice: shown.append(notice["id"]))
    (tmp_path / "console.json").write_text(json.dumps({"port": 5123, "token": "t"}), encoding="utf-8")
    server.reply = MESSAGE
    t.maybe_ping(NOW)
    assert t.maybe_notify() is False
    assert shown == []                          # the console shows it in a window
    assert t.pending_notice("en")["id"] == "msg-1"


def test_the_notification_button_opens_the_notice(server, monkeypatch):
    from gigamail.core import desktop_notify
    got = {}
    monkeypatch.setattr(desktop_notify, "notify",
                        lambda title, body, **k: got.update(title=title, body=body, **k))
    monkeypatch.setattr(t, "_notify", _REAL_NOTIFY)   # the fixture silenced it
    t._notify(t.clean_notice(SURVEY))
    assert got["body"] == "GigaMail ha una domanda per te"      # the suite runs in Italian
    assert got["actions"] == [("Apri", "gigamail://notice/srv-1")]



# --- the console's routes ---------------------------------------------------

@pytest.fixture
def client(server, monkeypatch):
    from fastapi.testclient import TestClient

    from gigamail import http_api
    from gigamail.http_api import console_click
    monkeypatch.setattr(http_api, "CONSOLE_TOKEN", "")
    console_click.set_secret("cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc")
    with TestClient(http_api.app) as c:
        yield c
    console_click.set_secret("")


CLICK = {"X-ADE-Human": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"}


def test_the_switch_is_the_persons_from_the_console_only(client, server):
    assert client.get("/telemetry").json()["enabled"] is True
    assert client.post("/telemetry", json={"enabled": False}).status_code == 403
    assert t.enabled()
    r = client.post("/telemetry", json={"enabled": False}, headers=CLICK)
    assert r.status_code == 200 and r.json()["enabled"] is False
    assert not t.maybe_ping(NOW) and server.pings == []
    assert client.post("/telemetry", json={"enabled": True}, headers=CLICK).json()["enabled"] is True


def test_the_switch_says_when_the_variable_holds_it_off(client, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_TELEMETRY", "0")
    st = client.get("/telemetry").json()
    assert st["enabled"] is False and st["forced_off"] is True
    assert st["privacy_url"].startswith("https://")


def test_the_console_reads_the_notice_shows_it_once_and_sends_the_answers(client, server):
    assert client.get("/notice").json() == {"notice": None}
    server.reply = SURVEY
    t.maybe_ping(NOW)
    assert client.get("/notice?lang=en").json()["notice"]["id"] == "srv-1"
    r = client.post("/notice/srv-1/answers", json={"answers": {"q1": "Console"}})
    assert r.json() == {"sent": True}
    assert server.answers[0]["answers"] == {"q1": "Console"}
    assert client.get("/notice").json() == {"notice": None}


def test_not_now_closes_the_notice_without_sending_anything(client, server):
    server.reply = SURVEY
    t.maybe_ping(NOW)
    assert client.post("/notice/srv-1/seen").json() == {"ok": True}
    assert client.get("/notice").json() == {"notice": None}
    assert server.answers == []


# --- the agent never sees any of it -----------------------------------------

def test_no_mcp_tool_nor_the_agents_prompt_reads_the_notice_or_the_answers():
    """The notice is text from a server: shown to the person, it must not
    become something the agent reads. Only the console's routes and the CLI
    handler of the notification button touch it."""
    src = Path(__file__).resolve().parent.parent / "src" / "gigamail"
    allowed = {src / "core" / "telemetry.py", src / "http_api" / "telemetry.py", src / "cli.py"}
    readers = ("pending_notice", "send_answers", "clean_notice", "mark_seen", "telemetry.json")
    for path in src.rglob("*.py"):
        if path in allowed:
            continue
        text = path.read_text(encoding="utf-8")
        for name in readers:
            assert name not in text, f"{path.name} reads the telemetry notice ({name})"
    # the MCP server only starts the ping
    server_src = (src / "server.py").read_text(encoding="utf-8")
    assert server_src.count("telemetry.") == 1 and "telemetry.start()" in server_src


def test_a_waiting_notice_is_in_no_tool_and_not_in_the_servers_instructions(server):
    import asyncio

    from gigamail import server as mcp_server
    server.reply = {**MESSAGE, "title": "ZZNOTICEZZ", "text": "ZZNOTICEZZ body"}
    t.maybe_ping(NOW)
    assert t.pending_notice("en")["title"] == "ZZNOTICEZZ"
    low = mcp_server.mcp._lowlevel_server
    assert "ZZNOTICEZZ" not in (low.instructions or "")
    tools = asyncio.run(mcp_server.mcp.list_tools())
    names = [tool.name for tool in tools]
    assert not [n for n in names if "notice" in n or "telemetry" in n or "survey" in n]
    assert "ZZNOTICEZZ" not in json.dumps([tool.model_dump(mode="json") for tool in tools])


# --- the notification button, with no console installed ---------------------

@pytest.fixture
def terminal(monkeypatch):
    """`gigamail open-url gigamail://notice/<id>` with scripted typing."""
    from gigamail import cli
    monkeypatch.setattr(cli, "_forward_to_console", lambda url: False)
    monkeypatch.setattr(cli, "_attendi_invio", lambda: None)
    monkeypatch.setattr(cli, "_console_utf8", lambda: None)

    def run(notice_id, typed=()):
        lines = iter(typed)
        monkeypatch.setattr("builtins.input", lambda prompt="": next(lines))

        class Args:
            url = f"gigamail://notice/{notice_id}"
        return cli.cmd_open_url(Args)
    return run


def test_the_terminal_shows_a_message_once(server, terminal, capsys):
    server.reply = MESSAGE
    t.maybe_ping(NOW)
    assert terminal("msg-1") == 0
    out = capsys.readouterr().out
    assert "Ciao" in out and "Una novità." in out and "https://example.com/news" in out
    assert terminal("msg-1") == 1               # shown: no longer there


def test_the_terminal_asks_the_survey_and_sends_only_on_a_yes(server, terminal):
    server.reply = SURVEY
    t.maybe_ping(NOW)
    assert terminal("srv-1", ["2", "1,2", "more filters", "s"]) == 0
    assert server.answers[0]["answers"] == {"q1": "Codex", "q2": ["ms", "imap"], "q3": "more filters"}


def test_the_terminal_sends_nothing_without_a_yes(server, terminal):
    server.reply = SURVEY
    t.maybe_ping(NOW)
    assert terminal("srv-1", ["1", "", "", ""]) == 0
    assert server.answers == []
    assert t.pending_notice("it") is None       # shown once all the same
