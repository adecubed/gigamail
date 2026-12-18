"""Today's board (core/tasks): cards from free text, reply cards from rule
drafts that never left, reminders, and the ways in (console API, MCP,
Telegram)."""
import asyncio
import time
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from gigamail import policy
from gigamail.core import tasks

TODAY = date(2026, 11, 30)  # a Monday


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(tasks, "_DB_OVERRIDE", str(tmp_path / "tasks.db"))
    policy.set_store(policy.ApprovalStore(tmp_path / "approvals.db"))
    yield tmp_path / "tasks.db"
    policy.set_store(None)


# ---------------------------------------------------------------- free text

@pytest.mark.parametrize("text, title, day, at, prio", [
    ("chiamare Mario domani alle 10", "chiamare Mario", TODAY + timedelta(days=1), "10:00", 0),
    # a lead word is taken out only as a word of its own: "on" in "Simon" stays
    ("chiamare Simon domani", "chiamare Simon", TODAY + timedelta(days=1), None, 0),
    ("call Gordon tomorrow", "call Gordon", TODAY + timedelta(days=1), None, 0),
    ("call the plumber tomorrow at 3pm", "call the plumber", TODAY + timedelta(days=1), "15:00", 0),
    ("pagare l'affitto venerdì urgente", "pagare l'affitto", TODAY + timedelta(days=4), None, 1),
    ("! send the invoice", "send the invoice", TODAY, None, 1),
    ("comprare il latte", "comprare il latte", TODAY, None, 0),
    ("riunione ore 15:30 oggi", "riunione", TODAY, "15:30", 0),
    ("dentista dopodomani 9.15", "dentista", TODAY + timedelta(days=2), "09:15", 0),
    ("rinnovo dominio entro il 12/1", "rinnovo dominio", date(2027, 1, 12), None, 0),
    ("lunedì preparare il report", "preparare il report", TODAY, None, 0),
    ("by friday finish the slides", "finish the slides", TODAY + timedelta(days=4), None, 0),
])
def test_free_text_gives_title_day_time_and_priority(text, title, day, at, prio):
    out = tasks.parse_text(text, TODAY)
    assert out == {"title": title, "due_date": day.isoformat(), "due_time": at, "priority": prio}


@pytest.mark.parametrize("text", [
    "pagare 12.50 euro al bar",
    "pagare €12.50 al bar",
    "aggiornare alla versione 3.10",
    "comprare 1/2 kg di pane",
    "sconto 10.50% da confermare",
])
def test_a_price_a_version_or_a_quantity_is_not_a_time_or_a_date(text):
    out = tasks.parse_text(text, TODAY)
    assert out == {"title": text, "due_date": TODAY.isoformat(), "due_time": None, "priority": 0}


def test_text_that_is_only_a_date_keeps_its_words_as_title():
    assert tasks.parse_text("domani", TODAY)["title"] == "domani"


def test_impossible_time_and_date_are_left_in_the_title():
    out = tasks.parse_text("meeting 31/2 at 27", TODAY)
    assert out["due_date"] == TODAY.isoformat() and out["due_time"] is None
    assert "31/2" in out["title"]


# ---------------------------------------------------------------- cards

def test_add_list_move_and_close_a_card():
    a = tasks.add_from_text("chiamare Mario alle 10")
    b = tasks.add("comprare il latte")
    ids = [t["id"] for t in tasks.list_tasks()]
    assert ids == [b["id"], a["id"]]  # the newest on top
    tasks.update(a["id"], status="doing")
    done = tasks.update(b["id"], status="done")
    assert done["done_at"] and tasks.get(a["id"])["status"] == "doing"
    reopened = tasks.update(b["id"], status="todo")
    assert reopened["done_at"] is None


def test_cards_closed_before_today_leave_the_board():
    t = tasks.add("old")
    tasks.update(t["id"], status="done")
    assert tasks.list_tasks(include_done_since=time.time() + 10) == []


def test_bad_fields_are_refused():
    with pytest.raises(ValueError):
        tasks.add("  ")
    t = tasks.add("x")
    with pytest.raises(ValueError):
        tasks.update(t["id"], status="archived")
    with pytest.raises(ValueError):
        tasks.update(t["id"], due_time="25:00")
    with pytest.raises(KeyError):
        tasks.update(999, title="y")


def test_control_characters_never_reach_a_title():
    t = tasks.add("line one\nline two\x07")
    assert t["title"] == "line one line two"


def test_a_removed_mail_card_is_not_written_again(store):
    rid = _expired_draft("m-1")
    assert tasks.sync_reply_cards() == 1
    card = tasks.list_tasks()[0]
    assert tasks.delete(card["id"])
    assert tasks.sync_reply_cards() == 0
    assert tasks.list_tasks() == []
    assert rid


# ---------------------------------------------------------------- reply cards

def _draft(message_id, account_id=1, subject="Richiesta preventivo", **extra):
    args = {"account_id": account_id, "message_id": message_id, "body": "Buongiorno..."}
    preview = {"replying_to": {"from": "mario.rossi@example.com", "subject": subject}}
    return policy.store().create("reply_mail", {**args, **extra}, preview)


def _expired_draft(message_id, now=None, **kw):
    """A draft that expired a minute before `now` (default: the real
    clock). A test that moves the clock passes its own `now`: the draft
    must be expired at the time the test pretends it is."""
    tasks.touch()  # the board is in use: GigaMail writes reply cards
    rid = _draft(message_id, **kw)
    now = now or time.time()
    with policy.store()._conn() as conn:
        conn.execute("UPDATE approvals SET created_at=?, expires_at=? WHERE request_id=?",
                     (now - 7200, now - 60, rid))
    return rid


def _executed(rid, outcome="ok", when=None):
    with policy.store()._conn() as conn:
        conn.execute("UPDATE approvals SET status=?, decided_at=?, execution_outcome=?"
                     " WHERE request_id=?", (policy.EXECUTED, when or time.time(), outcome, rid))


def test_a_draft_that_expired_undecided_becomes_a_reply_card():
    _expired_draft("m-1")
    assert tasks.sync_reply_cards() == 1
    card = tasks.list_tasks()[0]
    assert card["kind"] == "reply" and not card["proposed"]
    assert card["title"] == "Richiesta preventivo"
    assert card["mail_from"] == "mario.rossi@example.com"
    assert (card["account_id"], card["message_id"]) == (1, "m-1")
    assert tasks.sync_reply_cards() == 0  # once


def test_a_rejected_draft_becomes_a_proposed_card():
    tasks.touch()
    rid = _draft("m-2")
    policy.store().reject(rid, by="test")
    tasks.sync_reply_cards()
    card = tasks.list_tasks()[0]
    assert card["proposed"]
    assert tasks.today_open() == []  # not reminded until kept
    tasks.confirm(card["id"])
    assert [t["id"] for t in tasks.today_open()] == [card["id"]]


def test_a_draft_still_waiting_or_sent_gives_no_card():
    tasks.touch()
    _draft("waiting")
    sent = _draft("sent")
    with policy.store()._conn() as conn:
        conn.execute("UPDATE approvals SET status=?, decided_at=? WHERE request_id=?",
                     (policy.EXECUTED, time.time(), sent))
    # an older expired draft for the mail that was then answered
    _expired_draft("sent")
    assert tasks.sync_reply_cards() == 0


def test_sending_the_reply_closes_the_card(store):
    _expired_draft("m-3")
    tasks.sync_reply_cards()
    assert tasks.reply_sent(1, ["m-3"]) == 1
    assert tasks.list_tasks()[0]["status"] == "done"
    assert tasks.reply_sent(2, ["m-3"]) == 0  # another account's mail


def test_an_approved_reply_that_went_out_closes_the_card_once(store):
    """The reply left through the approval (an address read from the mail
    body: mail_router could not match it), so the card closes at the next
    sync. After that the card is the user's: reopened, it stays open."""
    _expired_draft("m-7")
    tasks.sync_reply_cards()
    card = tasks.list_tasks()[0]
    with tasks._conn() as conn:  # the card was written a minute ago
        conn.execute("UPDATE tasks SET updated_at=? WHERE id=?", (time.time() - 60, card["id"]))
    _executed(_draft("m-7"), when=time.time() - 30)
    tasks.sync_reply_cards()
    assert tasks.get(card["id"])["status"] == "done"
    tasks.update(card["id"], status="todo")
    tasks.sync_reply_cards()
    assert tasks.get(card["id"])["status"] == "todo"


def test_a_card_added_to_a_mail_already_answered_stays_open(store):
    tasks.touch()
    _executed(_draft("m-8"), when=time.time() - 60)
    card = tasks.add("follow up", kind="reply", account_id=1, message_id="m-8")
    tasks.sync_reply_cards()
    assert tasks.get(card["id"])["status"] == "todo"


@pytest.mark.parametrize("outcome", ["failed", "interrupted"])
def test_an_approved_reply_that_did_not_leave_is_still_to_answer(outcome):
    tasks.touch()
    _executed(_draft("m-9"), outcome=outcome)
    assert tasks.sync_reply_cards() == 1
    card = tasks.list_tasks()[0]
    assert card["kind"] == "reply" and not card["proposed"] and card["status"] == "todo"


def test_a_failed_send_followed_by_a_good_one_gives_no_card():
    tasks.touch()
    _executed(_draft("m-10"), outcome="failed")
    _executed(_draft("m-10"))
    assert tasks.sync_reply_cards() == 0


def test_a_send_still_going_closes_nothing_and_a_failed_one_leaves_the_card(store):
    """An approval is "executed" before the provider is called, with no
    outcome yet: the card must wait for the outcome, or a send that then
    fails leaves a mail never answered marked as done."""
    _expired_draft("m-13")
    tasks.sync_reply_cards()
    card = tasks.list_tasks()[0]
    with tasks._conn() as conn:  # the card was written a minute ago
        conn.execute("UPDATE tasks SET updated_at=? WHERE id=?", (time.time() - 60, card["id"]))
    rid = _draft("m-13")
    _executed(rid, outcome=None, when=time.time() - 30)  # consumed, send in flight
    assert tasks.sync_reply_cards() == 0
    assert tasks.get(card["id"])["status"] == "todo"
    _executed(rid, outcome="failed", when=time.time() - 30)
    tasks.sync_reply_cards()
    assert tasks.get(card["id"])["status"] == "todo"
    _executed(rid, outcome="ok", when=time.time() - 30)
    tasks.sync_reply_cards()
    assert tasks.get(card["id"])["status"] == "done"


def test_a_send_still_going_writes_no_card():
    tasks.touch()
    _executed(_draft("m-14"), outcome=None)
    assert tasks.sync_reply_cards() == 0


def test_one_open_card_per_mail(store):
    a = tasks.add("Contratto", kind="reply", account_id=1, message_id="m-11")
    b = tasks.add("Contratto", kind="reply", account_id=1, message_id="m-11")
    assert a["id"] == b["id"] and len(tasks.list_tasks()) == 1
    tasks.update(a["id"], status="done")
    c = tasks.add("Contratto", kind="reply", account_id=1, message_id="m-11")
    assert c["id"] != a["id"]  # the first is closed: this is a new thing to do


def test_nothing_creates_the_store_until_the_board_is_used(store):
    _expired_draft_without_board = _draft("m-1")
    assert tasks.reply_sent(1, ["m-1"]) == 0
    assert tasks.sync_reply_cards() == 0
    assert tasks.list_tasks() == [] and tasks.get(1) is None and not tasks.delete(1)
    assert tasks.settings()["morning_time"] == "09:00"
    assert tasks.reminder_tick(_at(9, 5))["kind"] is None  # no morning popup either
    assert not store.exists() and _expired_draft_without_board


def test_opening_the_board_keeps_it(store, client):
    assert client.get("/tasks").json()["tasks"] == []
    assert not store.exists()
    client.get("/tasks?opened=1")
    assert store.exists()
    assert tasks.reminder_tick(_at(9, 5))["kind"] == "morning"


def test_mail_router_closes_the_card_after_a_reply(monkeypatch):
    from gigamail.core import mail_router
    _expired_draft("m-4")
    tasks.sync_reply_cards()
    monkeypatch.setattr(mail_router, "_send_backend", lambda **kw: {"success": True})
    monkeypatch.setattr(mail_router, "_account", lambda account_id=None: {"id": 1})
    mail_router.send_message(account_id=1, to="mario.rossi@example.com", subject="Re: x",
                             body="ok", reply_to_id="m-4")
    assert tasks.list_tasks()[0]["status"] == "done"


def test_a_failed_send_leaves_the_card_open(monkeypatch):
    from gigamail.core import mail_router
    _expired_draft("m-5")
    tasks.sync_reply_cards()
    monkeypatch.setattr(mail_router, "_send_backend", lambda **kw: {"success": False})
    monkeypatch.setattr(mail_router, "_account", lambda account_id=None: {"id": 1})
    mail_router.send_message(account_id=1, to="a@example.com", body="ok", reply_to_id="m-5")
    assert tasks.list_tasks()[0]["status"] == "todo"


# ---------------------------------------------------------------- reminders

def _at(h, m=0, day=TODAY):
    return datetime(day.year, day.month, day.day, h, m)


def test_nothing_before_the_morning_time():
    tasks.add("x", due_date=TODAY.isoformat())
    assert tasks.reminder_tick(_at(7, 30))["kind"] is None


def test_the_morning_popup_comes_once_a_day_with_tasks_and_replies():
    tasks.add("chiamare Mario", due_date=TODAY.isoformat())
    tasks.add("domani", due_date=(TODAY + timedelta(days=1)).isoformat())
    late = tasks.add("ieri", due_date=(TODAY - timedelta(days=1)).isoformat())
    _expired_draft("m-6", now=_at(9, 5).timestamp())
    out = tasks.reminder_tick(_at(9, 5))
    assert out["kind"] == "morning"
    assert [t["title"] for t in out["tasks"]] == ["ieri", "chiamare Mario"]  # late first
    assert len(out["replies"]) == 1
    assert out["tasks"][0]["id"] == late["id"]
    assert tasks.reminder_tick(_at(9, 6))["kind"] is None
    # the next day it comes again
    assert tasks.reminder_tick(_at(9, 5, TODAY + timedelta(days=1)))["kind"] == "morning"


def test_a_card_with_a_time_is_announced_shortly_before_once():
    t = tasks.add_from_text("call Mario at 11:00", today=TODAY)
    assert tasks.reminder_tick(_at(9))["kind"] == "morning"  # out of the way
    assert tasks.reminder_tick(_at(10, 30))["kind"] is None
    out = tasks.reminder_tick(_at(10, 50))
    assert out["kind"] == "due" and out["tasks"][0]["id"] == t["id"]
    assert tasks.reminder_tick(_at(10, 52))["kind"] is None
    tasks.update(t["id"], due_time="12:00")  # moved: announced again
    assert tasks.reminder_tick(_at(11, 50))["kind"] == "due"
    # saved again with the same day and time (the editor always sends them):
    # nothing new to announce
    tasks.update(t["id"], notes="bring the contract", due_date=TODAY.isoformat(),
                 due_time="12:00")
    assert tasks.get(t["id"])["notified_at"]
    assert tasks.reminder_tick(_at(11, 52))["kind"] != "due"


def test_periodic_reminder_follows_the_interval_and_stops_in_the_evening():
    tasks.save_settings(interval_minutes=60)
    tasks.add("x", due_date=TODAY.isoformat())
    tasks.reminder_tick(_at(9))
    assert tasks.reminder_tick(_at(9, 30))["kind"] is None
    out = tasks.reminder_tick(_at(10, 1))
    assert out["kind"] == "reminder" and out["open"] == 1
    assert tasks.reminder_tick(_at(10, 30))["kind"] is None
    assert tasks.reminder_tick(_at(19, 30))["kind"] is None


def test_no_reminder_when_everything_is_done_or_switched_off():
    t = tasks.add("x", due_date=TODAY.isoformat())
    tasks.reminder_tick(_at(9))
    tasks.update(t["id"], status="done")
    assert tasks.reminder_tick(_at(12))["kind"] is None
    tasks.save_settings(enabled=False)
    assert tasks.reminder_tick(_at(9, 0, TODAY + timedelta(days=1)))["kind"] is None


def test_settings_are_checked():
    s = tasks.save_settings(morning_time="8:30", interval_minutes=0, telegram=True)
    assert (s["morning_time"], s["interval_minutes"], s["telegram"]) == ("08:30", 0, True)
    with pytest.raises(ValueError):
        tasks.save_settings(initiative="do everything")
    with pytest.raises(ValueError):
        tasks.save_settings(morning_time="9am")


def test_reminder_text_in_both_languages():
    tick = {"kind": "morning", "tasks": [{"title": "chiamare Mario", "due_time": "10:00",
                                          "priority": 1}], "replies": [{}]}
    it = tasks.reminder_text(tick, "it")
    assert "Buongiorno" in it and "10:00 chiamare Mario" in it and "1" in it
    assert "Good morning" in tasks.reminder_text(tick, "en")
    assert tasks.reminder_text({"kind": None}, "it") == ""


def test_telegram_gets_the_reminder_only_when_turned_on(monkeypatch):
    from gigamail.core import telegram_channel
    sent = []

    class TG:
        def send(self, text, **kw):
            sent.append(text)
            return True
    monkeypatch.setattr(telegram_channel, "channel", lambda: TG())
    tick = {"kind": "due", "tasks": [{"title": "x", "due_time": "10:00"}], "telegram": False}
    assert not tasks.send_to_telegram(tick) and sent == []
    assert tasks.send_to_telegram({**tick, "telegram": True}) and "10:00" in sent[0]


# ---------------------------------------------------------------- console API

@pytest.fixture()
def client():
    from gigamail import http_api
    with TestClient(http_api.app) as c:
        yield c


def test_console_writes_a_card_from_free_text(client):
    r = client.post("/tasks", json={"text": "chiamare Mario domani alle 10"})
    assert r.status_code == 200
    card = r.json()
    assert card["title"] == "chiamare Mario" and card["due_time"] == "10:00"
    assert card["kind"] == "todo" and card["source"] == "user"
    listed = client.get("/tasks").json()
    assert [t["id"] for t in listed["tasks"]] == [card["id"]]
    assert listed["settings"]["morning_time"] == "09:00"


def test_add_to_today_from_a_mail_makes_a_reply_card(client):
    card = client.post("/tasks", json={"account_id": 1, "message_id": "m-9",
                                       "mail_subject": "Contratto", "mail_from": "a@example.com"}).json()
    assert card["kind"] == "reply" and card["title"] == "Contratto"


def test_add_to_today_twice_and_without_an_account(client, monkeypatch):
    from gigamail.http_api import tasks as api
    monkeypatch.setattr(api, "_active_id", lambda: 3)
    mail = {"message_id": "m-12", "mail_subject": "Contratto"}
    first = client.post("/tasks", json=mail).json()
    assert first["kind"] == "reply" and first["account_id"] == 3  # the active account
    assert client.post("/tasks", json=mail).json()["id"] == first["id"]
    assert tasks.reply_sent(3, ["m-12"]) == 1


def test_console_moves_edits_keeps_and_removes(client):
    card = client.post("/tasks", json={"text": "x alle 10"}).json()
    r = client.patch(f"/tasks/{card['id']}", json={"status": "doing", "clear_time": True})
    assert r.json()["status"] == "doing" and r.json()["due_time"] is None
    assert client.patch(f"/tasks/{card['id']}", json={"status": "nope"}).status_code == 400
    assert client.post(f"/tasks/{card['id']}/confirm").status_code == 200
    assert client.delete(f"/tasks/{card['id']}").status_code == 200
    assert client.delete(f"/tasks/{card['id']}").status_code == 404
    assert client.post("/tasks", json={"text": "  "}).status_code == 400


def test_console_settings_and_tick(client):
    r = client.post("/tasks/settings", json={"morning_time": "07:00", "interval_minutes": 30})
    assert r.json()["morning_time"] == "07:00"
    assert client.post("/tasks/settings", json={"initiative": "x"}).status_code == 400
    assert "kind" in client.get("/tasks/tick").json()


# ---------------------------------------------------------------- MCP

def _tools():
    from gigamail.server import mcp
    return {t.name: t for t in asyncio.new_event_loop().run_until_complete(mcp.list_tools())}


def test_agent_tools_are_local_and_not_destructive():
    tools = _tools()
    for name in ("add_task", "update_task"):
        ann = tools[name].annotations
        assert ann.read_only_hint is False and ann.destructive_hint is False
        assert ann.open_world_hint is False
    assert tools["list_tasks"].annotations.read_only_hint is True
    assert "delete_task" not in tools


def test_agent_adds_moves_and_lists(store):
    from gigamail import tools_tasks
    assert tools_tasks.list_tasks() == []
    assert not store.exists()  # reading an empty board creates nothing
    card = tools_tasks.add_task("call the plumber tomorrow at 10", priority=1)
    assert card["due_time"] == "10:00" and card["priority"] == 1
    assert tasks.get(card["id"])["source"] == "agent"
    tools_tasks.update_task(card["id"], status="done")
    assert tools_tasks.list_tasks() == []
    assert [t["id"] for t in tools_tasks.list_tasks(include_done=True)] == [card["id"]]


def test_agent_update_changes_only_what_it_passes(store):
    from gigamail import tools_tasks
    card = tools_tasks.add_task("call the plumber tomorrow at 11", priority=1)
    out = tools_tasks.update_task(card["id"], title="call the electrician")
    assert out["title"] == "call the electrician"
    assert out["due_time"] == "11:00" and out["due_date"] == card["due_date"]
    assert out["priority"] == 1 and out["status"] == "todo"
    out = tools_tasks.update_task(card["id"], status="doing")
    assert out["due_time"] == "11:00"
    # an empty time is the explicit request to remove it
    assert tools_tasks.update_task(card["id"], due_time="")["due_time"] is None


# ---------------------------------------------------------------- Telegram

def test_todo_from_telegram(monkeypatch):
    from gigamail.watcher import telegram as tg_watch

    class TG:
        sent = []

        def send(self, text, **kw):
            self.sent.append(text)
            return True

    tg = TG()
    monkeypatch.setattr(policy, "user_lang", lambda: "en")
    tg_watch.add_task(tg, "call Mario tomorrow at 10")
    card = tasks.list_tasks()[0]
    assert card["source"] == "telegram" and card["due_time"] == "10:00"
    assert tg.sent[-1].startswith("✓ Added: call Mario")
    tg_watch.add_task(tg, "  ")
    assert "after /todo" in tg.sent[-1]


def test_todo_command_reaches_the_board_from_the_trusted_chat_only(tmp_path, monkeypatch):
    from gigamail.core import rules as rules_mod
    from gigamail.core import telegram_channel
    from gigamail.watcher import telegram as tg_watch
    rules_mod.set_store(rules_mod.RuleStore(tmp_path / "rules.db"))

    class TG:
        chat_id = 42
        sent = []
        is_trusted = telegram_channel.Telegram.is_trusted

        def send(self, text, **kw):
            self.sent.append(text)
            return True
    try:
        ev = {"kind": "text", "chat_id": 42, "from_id": 42, "text": "/todo pagare l'affitto venerdì"}
        tg_watch.handle_event(None, TG(), ev)
        tg_watch.handle_event(None, TG(), {**ev, "chat_id": 7, "from_id": 7, "text": "/todo intruder"})
        assert [t["title"] for t in tasks.list_tasks()] == ["pagare l'affitto"]
        # a message that only starts with the word is not the command
        tg_watch.handle_event(None, TG(), {**ev, "text": "todo bien, gracias"})
        tg_watch.handle_event(None, TG(), {**ev, "text": "da fare vedere a Mario"})
        assert len(tasks.list_tasks()) == 1
        tg_watch.handle_event(None, TG(), {**ev, "text": "ricordami di chiamare Mario"})
        tg_watch.handle_event(None, TG(), {**ev, "text": "/todo@gigamail_bot comprare il latte"})
        assert {t["title"] for t in tasks.list_tasks()} == {
            "pagare l'affitto", "di chiamare Mario", "comprare il latte"}
    finally:
        rules_mod.set_store(None)


# ---------------------------------------------------------------- console closed

def test_the_watcher_gets_the_reminders_only_while_the_console_is_silent():
    tasks.add_from_text("call Mario at 11:00", today=TODAY)
    tasks.console_seen(_at(9, 4).timestamp())  # the console asked a minute ago
    assert tasks.reminder_tick(_at(9, 5), background=True)["kind"] is None
    assert tasks.reminder_tick(_at(9, 5))["kind"] == "morning"
    # the console was closed at 9:05: from a few minutes later the watcher speaks
    tasks.console_seen(_at(9, 5).timestamp())
    assert tasks.reminder_tick(_at(9, 6), background=True)["kind"] is None
    out = tasks.reminder_tick(_at(10, 50), background=True)
    assert out["kind"] == "due"
    # said once, whoever asks next
    assert tasks.reminder_tick(_at(10, 51), background=True)["kind"] is None
    assert tasks.reminder_tick(_at(10, 52))["kind"] is None


def test_the_watcher_says_nothing_when_background_is_off():
    tasks.add("x", due_date=TODAY.isoformat())
    tasks.save_settings(background=False)
    assert tasks.reminder_tick(_at(9, 5), background=True)["kind"] is None
    assert tasks.reminder_tick(_at(9, 5))["kind"] == "morning"  # the console still does


def test_a_console_opened_after_the_watchers_good_morning_still_shows_its_own(monkeypatch):
    from gigamail.core import telegram_channel
    sent = []

    class TG:
        def send(self, text, **kw):
            sent.append(text)
            return True
    monkeypatch.setattr(telegram_channel, "channel", lambda: TG())
    tasks.add("x", due_date=TODAY.isoformat())
    tasks.save_settings(telegram=True)
    first = tasks.reminder_tick(_at(9, 5), background=True)
    assert first["kind"] == "morning" and tasks.send_to_telegram(first)
    assert tasks.reminder_tick(_at(9, 6), background=True)["kind"] is None  # once a day
    later = tasks.reminder_tick(_at(11, 0))  # the console is opened: its window, with the field
    assert later["kind"] == "morning" and later["announced"] is True
    assert not tasks.send_to_telegram(later) and len(sent) == 1  # Telegram is not told twice
    # the other way round: the console said good morning, then was closed
    day2 = TODAY + timedelta(days=1)
    assert tasks.reminder_tick(_at(9, 5, day2))["announced"] is False
    assert tasks.reminder_tick(_at(9, 30, day2), background=True)["kind"] is None


def test_the_watcher_sends_the_reminder_as_a_notification_and_to_telegram(store, monkeypatch):
    from gigamail.core import desktop_notify, telegram_channel
    from gigamail.watcher import board
    shown, sent = [], []

    class TG:
        def send(self, text, **kw):
            sent.append(text)
            return True
    monkeypatch.setattr(telegram_channel, "channel", lambda: TG())
    monkeypatch.setattr(desktop_notify, "notify", lambda title, body, **kw: shown.append((title, body)))
    assert board.tick() == 0 and not store.exists()  # a board never used: nothing, and no store
    tasks.add("pagare l'affitto", due_date=TODAY.isoformat())
    tasks.save_settings(telegram=True)
    assert board.tick(_at(9, 5)) == 1
    assert len(shown) == 1 and "pagare l'affitto" in shown[0][1] and "/todo" not in shown[0][1]
    assert len(sent) == 1 and "/todo" in sent[0]
    assert board.tick(_at(9, 6)) == 0 and len(shown) == 1


# ---------------------------------------------------------------- follow-ups

def test_a_follow_up_becomes_a_card_due_at_its_time(store):
    when = _at(16, 30).timestamp()
    assert tasks.add_followup("Preventivo", "mario.rossi@example.com", when) is None
    assert not store.exists()  # a board never used: the console keeps the follow-up
    tasks.touch()
    card = tasks.add_followup("Preventivo", "mario.rossi@example.com", when)
    assert card["title"] == "Follow-up: Preventivo → mario.rossi@example.com"
    assert (card["due_date"], card["due_time"]) == (TODAY.isoformat(), "16:30")
    assert card["source"] == "followup" and card["kind"] == "todo"
    assert tasks.reminder_tick(_at(9))["kind"] == "morning"  # out of the way
    assert tasks.reminder_tick(_at(16, 20))["kind"] == "due"
    tasks.save_settings(followups=False)
    assert tasks.add_followup("Preventivo", "mario.rossi@example.com", when) is None


def test_console_hands_a_follow_up_to_the_board(client, store):
    body = {"subject": "Preventivo", "to_addr": "mario.rossi@example.com", "hours": 24}
    assert client.post("/tasks/followup", json=body).json() == {"on_board": False, "task": None}
    assert not store.exists()
    tasks.touch()
    out = client.post("/tasks/followup", json=body).json()
    assert out["on_board"] is True and out["task"]["title"].startswith("Follow-up: Preventivo")
    assert out["task"]["due_date"] == (date.today() + timedelta(days=1)).isoformat()
    assert client.post("/tasks/followup", json={"subject": "x"}).status_code == 400
    s = client.post("/tasks/settings", json={"followups": False, "background": False}).json()
    assert s["followups"] is False and s["background"] is False
    assert client.post("/tasks/followup", json=body).json()["on_board"] is False


def test_the_board_reminder_opens_the_board_when_clicked(store, monkeypatch):
    """With the console closed the reminder is a notification: a click on
    it opens the board, and it does not stay on screen like a request."""
    from gigamail.core import desktop_notify, telegram_channel
    from gigamail.watcher import board
    shown = []
    monkeypatch.setattr(telegram_channel, "channel", lambda: None)
    monkeypatch.setattr(desktop_notify, "notify",
                        lambda title, body, **kw: shown.append(kw))
    tasks.add("call the plumber", due_date=TODAY.isoformat())
    assert board.tick(_at(9, 5)) == 1
    assert [url for _, url in shown[0]["actions"]] == ["gigamail://board"]
    assert shown[0]["sticky"] is False


def test_the_board_toast_goes_away_by_itself_and_replaces_the_older_one():
    from gigamail.core import desktop_notify
    actions = [("Open the board", desktop_notify.BOARD_URL)]
    xml = desktop_notify.build_toast_xml("To do today", "call the plumber", actions, sticky=False)
    assert "launch='gigamail://board'" in xml and "scenario='reminder'" not in xml
    assert "scenario='reminder'" in desktop_notify.build_toast_xml("t", "b", actions)
    assert desktop_notify._toast_tag(actions) == "board"


def test_the_board_link_without_a_console_says_where_the_board_is(monkeypatch, capsys):
    from gigamail import cli
    monkeypatch.setattr(cli, "_forward_to_console", lambda url: False)
    monkeypatch.setattr(cli, "_show_own_console", lambda: None)
    monkeypatch.setattr(cli, "_console_utf8", lambda: None)
    monkeypatch.setattr("builtins.input", lambda *a, **k: "")

    class A:
        url = "gigamail://board"
    assert cli.cmd_open_url(A) == 0
    assert "GigaMail" in capsys.readouterr().out


# ------------------------------------------------- reply cards and their name

def _nameless_draft(message_id, preview, now=None, **extra):
    """An expired draft whose preview does not say which mail it answers."""
    tasks.touch()
    args = {"account_id": 1, "message_id": message_id, "body": "Good morning...", **extra}
    rid = policy.store().create("reply_mail", args, preview)
    now = now or time.time()
    with policy.store()._conn() as conn:
        conn.execute("UPDATE approvals SET created_at=?, expires_at=? WHERE request_id=?",
                     (now - 7200, now - 60, rid))
    return rid


def test_a_reply_written_in_the_console_names_its_card_from_its_own_preview():
    # The reply window asks for a send: its preview has the reply's subject
    # and whom it goes to, and no "replying_to". The card was "(no subject)".
    _nameless_draft("m-7", {"from": "office@example.com", "to": ["mario.rossi@example.com"],
                            "subject": "Re: Invoice 12", "body": "Thanks", "count": 1})
    assert tasks.sync_reply_cards() == 1
    card = tasks.list_tasks()[0]
    assert card["title"] == "Re: Invoice 12"
    assert card["mail_subject"] == "Re: Invoice 12"
    assert card["mail_from"] == "mario.rossi@example.com"


def test_a_sender_given_as_the_provider_gives_it_is_stored_as_an_address():
    _nameless_draft("m-8", {"replying_to": {
        "from": {"emailAddress": {"name": "Mario Rossi", "address": "mario.rossi@example.com"}},
        "subject": ""}})
    tasks.sync_reply_cards()
    card = tasks.list_tasks()[0]
    assert card["mail_from"] == "mario.rossi@example.com"
    assert card["title"] == "mario.rossi@example.com"


def test_a_preview_that_names_nothing_is_named_from_the_archive(tmp_path):
    from email.message import EmailMessage

    from gigamail.core import archivio
    st = archivio.ArchiveStore(tmp_path / "a.db", tmp_path / "mail")
    archivio.set_store(st)
    try:
        m = EmailMessage()
        m["Message-ID"] = "<one@example.com>"
        m["From"] = "Mario Rossi <mario.rossi@example.com>"
        m["To"] = "office@example.com"
        m["Subject"] = "Keys for Via Roma 10"
        m.set_content("Where do I collect them?")
        st.salva(1, m.as_bytes(), folder="INBOX", provider_id="m-9")
        _nameless_draft("m-9", {"body": "At the office."}, folder="INBOX")
        tasks.sync_reply_cards()
    finally:
        archivio.set_store(None)
    card = tasks.list_tasks()[0]
    assert card["title"] == "Keys for Via Roma 10"
    assert card["mail_from"] == "mario.rossi@example.com"


def test_nothing_to_name_it_by_is_still_a_card():
    _nameless_draft("m-10", {"body": "Thanks"})
    assert tasks.sync_reply_cards() == 1
    assert tasks.list_tasks()[0]["title"] == "(no subject)"


def test_a_card_written_without_a_name_gets_one_at_the_next_sync():
    tasks.touch()
    preview = {"to": ["mario.rossi@example.com"], "subject": "Re: Invoice 12", "body": "Thanks"}
    _nameless_draft("m-11", preview)
    with tasks._conn() as conn:   # the card as the older version wrote it
        conn.execute("INSERT INTO tasks (title, kind, source, due_date, proposed, account_id,"
                     " message_id, position, created_at, updated_at)"
                     " VALUES ('(no subject)','reply','gigamail','2026-03-02',1,1,'m-11',0,100,100)")
    assert tasks.sync_reply_cards() == 0, "no second card for the same mail"
    card = tasks.list_tasks()[0]
    assert card["title"] == "Re: Invoice 12" and card["mail_from"] == "mario.rossi@example.com"
    assert card["proposed"] is True
    with tasks._conn() as conn:
        assert conn.execute("SELECT updated_at FROM tasks").fetchone()[0] == 100


def test_a_nameless_card_the_user_renamed_keeps_their_title():
    tasks.touch()
    _nameless_draft("m-12", {"to": ["mario.rossi@example.com"], "subject": "Re: Invoice 12"})
    with tasks._conn() as conn:
        conn.execute("INSERT INTO tasks (title, kind, source, due_date, proposed, account_id,"
                     " message_id, position, created_at, updated_at)"
                     " VALUES ('Call the accountant','reply','gigamail','2026-03-02',0,1,'m-12',0,100,100)")
    tasks.sync_reply_cards()
    assert tasks.list_tasks()[0]["title"] == "Call the accountant"
