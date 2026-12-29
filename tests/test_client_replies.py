"""Client replies on followed threads: the alert also reaches the desktop,
and when the client names one free time the confirmation is drafted at
once, for approval.

A client wrote "would Friday the 9th at 17:00 work?". The alert went to
Telegram only, and nothing was drafted: the user had to ask for the reply
by hand, from the phone.
"""
import pytest

from gigamail import agent_bridge, cli, policy
from gigamail import watcher as watcher_mod
from gigamail.core import appointments, desktop_notify, mail_router, telegram_channel
from gigamail.core import rules as rules_mod
from gigamail.watcher import tg_risposte

CHAT = 123456789
REAL_CC = tg_risposte._cc          # the fixture below replaces it

MAIL = {"id": "4100", "subject": "Re: Trilocale in Via Roma 10",
        "from": {"emailAddress": {"address": "anna.verdi@example.com",
                                  "name": "Anna Verdi"}},
        "body_text": "Buongiorno, andrebbe bene venerdi' 9 alle 17?"}

FREE_TIME = {"stato": "proposto", "inizio": "2026-10-09T17:00",
             "fine": "2026-10-09T18:00", "con": "Anna Verdi",
             "scelta_unica": True, "accetta": False}


class FakeTG:
    def __init__(self):
        self.chat_id = CHAT
        self.approve_enabled = True
        self.sent = []
        self._next = 9000

    def send_message(self, text, buttons=None, html=False):
        self._next += 1
        self.sent.append({"text": text, "buttons": buttons, "id": self._next})
        return self._next

    def send(self, text, buttons=None, html=False):
        return bool(self.send_message(text, buttons, html))

    def answer_callback(self, cid, text=""):
        pass

    def clear_buttons(self, message_id):
        return True

    action_buttons = staticmethod(telegram_channel.Telegram.action_buttons)
    is_trusted = telegram_channel.Telegram.is_trusted


@pytest.fixture(autouse=True)
def world(tmp_path, monkeypatch):
    policy.set_store(policy.ApprovalStore(tmp_path / "approvals.db"))
    rules_mod.set_store(rules_mod.RuleStore(tmp_path / "rules.db"))
    monkeypatch.setattr(policy, "user_lang", lambda: "it")
    w = {"tg": FakeTG(), "toasts": [], "prompts": [], "notified": [],
         "draft": "Gentile Sig.ra Verdi, le confermo venerdi' 9 alle 17:00."}
    monkeypatch.setattr(mail_router, "get_message",
                        lambda **kw: dict(MAIL) if str(kw.get("message_id")) == "4100" else {})
    monkeypatch.setattr(agent_bridge, "run",
                        lambda prompt, **kw: w["prompts"].append(prompt) or w["draft"])
    monkeypatch.setattr(tg_risposte, "_cc", lambda aid, **kw: ["office@example.com"])
    monkeypatch.setattr(desktop_notify, "notify",
                        lambda title, body, **kw: w["toasts"].append(
                            {"body": body, "actions": kw.get("actions")}) or True)
    monkeypatch.setattr(policy, "notify_approval_requested",
                        lambda rid, tool, preview, **kw: w["notified"].append(
                            {"rid": rid, "buttons": kw.get("buttons")}) or True)
    monkeypatch.setattr(appointments, "libero", lambda start, end, escludi="": True)
    yield w
    policy.set_store(None)
    rules_mod.set_store(None)


def _requests():
    return [r for r in rules_mod.store().pending_requests()
            if tg_risposte.is_ours(r["rule_id"])]


# ── the alert on the desktop ─────────────────────────────────────────

def test_the_alert_reaches_the_desktop_with_a_reply_button(world):
    key = tg_risposte.register_context(2, MAIL)
    tg_risposte.notify_desktop("Anna Verdi:\n«andrebbe bene venerdi' 9?»", key)
    toast = world["toasts"][-1]
    assert "Anna Verdi" in toast["body"]
    assert toast["actions"] == [("Rispondi", f"gigamail://reply/{key}")]
    assert desktop_notify._toast_tag(toast["actions"]) == f"reply_{key}"


def test_the_reply_button_queues_the_instruction_for_the_watcher(world, monkeypatch):
    key = tg_risposte.register_context(2, MAIL)
    answers = iter(["ok, va bene", ""])
    monkeypatch.setattr("builtins.input", lambda *a: next(answers))
    assert cli.cmd_open_url(type("A", (), {"url": f"gigamail://reply/{key}"})()) == 0
    assert _requests() == []                       # nothing drafted in the CLI
    assert tg_risposte.process_desktop_queue(None, None) == 1
    [req] = _requests()
    rec = policy.store().get(req["request_id"])
    assert rec["args"]["to"] == "anna.verdi@example.com"
    assert rec["args"]["body"] == world["draft"]
    assert "ok, va bene" in world["prompts"][-1]
    assert tg_risposte.process_desktop_queue(None, None) == 0   # taken once


def test_a_reply_asked_from_telegram_carries_the_account_signature(world, account_signature):
    account_signature(2, "Sales office")
    key = tg_risposte.register_context(2, MAIL)
    rid = tg_risposte.rispondi(None, world["tg"], key, "ok, va bene")
    rec = policy.store().get(rid)
    assert rec["args"]["body"] == world["draft"] + "\n\nSales office\n"
    assert rec["preview"]["body"] == rec["args"]["body"]


def test_draft_asks_for_a_reply_with_no_instruction(world):
    # The Draft button of the reply window: the agent writes the reply it
    # finds fitting. An empty instruction used to be refused.
    key = tg_risposte.register_context(2, MAIL)
    assert not tg_risposte.queue_desktop_reply(key, "  ")          # still refused without Draft
    assert tg_risposte.queue_desktop_reply(key, "", auto=True)
    assert tg_risposte.process_desktop_queue(None, None) == 1
    [req] = _requests()
    assert policy.store().get(req["request_id"])["args"]["to"] == "anna.verdi@example.com"
    assert tg_risposte.AUTO_REPLY_STYLE in world["prompts"][-1]
    assert "ISTRUZIONE DELL'UTENTE" not in world["prompts"][-1]


def test_an_instruction_wins_over_draft(world):
    key = tg_risposte.register_context(2, MAIL)
    assert tg_risposte.queue_desktop_reply(key, "ok, va bene", auto=True)
    assert tg_risposte.process_desktop_queue(None, None) == 1
    assert "ok, va bene" in world["prompts"][-1]
    assert tg_risposte.AUTO_REPLY_STYLE not in world["prompts"][-1]


def test_a_reply_is_read_again_from_the_folder_of_the_mail(world, monkeypatch):
    asked = []
    monkeypatch.setattr(mail_router, "get_message",
                        lambda **kw: asked.append(kw.get("folder")) or dict(MAIL))
    key = tg_risposte.register_context(2, MAIL, folder="Clienti")
    assert tg_risposte.rispondi(None, world["tg"], key, "ok")
    assert asked == ["Clienti"]
    assert tg_risposte.contesto(tg_risposte.register_context(2, MAIL))["folder"] == "INBOX"


def test_a_draft_with_no_instruction_can_be_edited(world):
    # Draft, then Edit with a note: the old draft was rejected and no new
    # one was written, because "no instruction" was not remembered.
    key = tg_risposte.register_context(2, MAIL)
    old = tg_risposte.rispondi(None, world["tg"], key, "", auto=True)
    assert old and policy.store().revoke(old, by="cli:test edit") is not None
    assert tg_risposte.queue_desktop_edit(old, "più breve")
    assert tg_risposte.process_desktop_queue(None, None) == 1
    new = [r["request_id"] for r in _requests() if r["request_id"] != old]
    assert len(new) == 1
    assert tg_risposte.AUTO_REPLY_STYLE in world["prompts"][-1]


def test_a_reply_to_an_encrypted_mail_is_asked_encrypted(world, monkeypatch):
    # The answer to a mail that arrived encrypted was prepared in clear.
    monkeypatch.setattr(mail_router, "get_message",
                        lambda **kw: dict(MAIL, encryption={"decrypted": True}))
    key = tg_risposte.register_context(2, MAIL)
    rec = policy.store().get(tg_risposte.rispondi(None, world["tg"], key, "ok"))
    assert rec["args"]["encrypt"] is True and rec["preview"]["encrypted"] is True

    sent = {}
    monkeypatch.setattr(mail_router, "send_message", lambda **kw: sent.update(kw) or {"success": True})
    from gigamail import server
    monkeypatch.setattr(server, "_approved_mail_account", lambda a: 2)
    server._exec_reply_mail(rec["args"])
    assert sent["encrypt"] is True and sent["to"] == "anna.verdi@example.com"


def test_a_reply_to_a_mail_in_clear_is_not_asked_encrypted(world, monkeypatch):
    key = tg_risposte.register_context(2, MAIL)
    rec = policy.store().get(tg_risposte.rispondi(None, world["tg"], key, "ok"))
    assert "encrypt" not in rec["args"]
    sent = {}
    monkeypatch.setattr(mail_router, "send_message", lambda **kw: sent.update(kw) or {"success": True})
    from gigamail import server
    monkeypatch.setattr(server, "_approved_mail_account", lambda a: 2)
    server._exec_reply_mail(rec["args"])
    assert sent["encrypt"] is False


def _rule(folder=None, senders=None, cc=None, account_id=2):
    kind, values = ("folder", [folder]) if folder else ("senders", senders)
    return rules_mod.store().create(
        account_id=account_id, trigger_kind=kind, trigger_values=values, reply_style="",
        doc_paths=[], mode="semi", hello_verified_at=1.0, cc=cc)


def test_only_the_rules_this_mail_belongs_to_put_people_in_copy(world):
    # A reply asked from a new-mail notice took the copies of every rule
    # of the account: paused ones, other folders, other senders.
    rs = rules_mod.store()
    _rule(senders=["anna.verdi@example.com"], cc=["ufficio@example.com"])
    _rule(senders=["luca.neri@example.com"], cc=["altri@example.com"])
    _rule(folder="Fornitori", cc=["acquisti@example.com"])
    paused = _rule(senders=["anna.verdi@example.com"], cc=["vecchio@example.com"])
    rs.pause(paused, "test")
    _rule(senders=["anna.verdi@example.com"], cc=["altra-casella@example.com"], account_id=3)
    assert REAL_CC(2, folder="INBOX", message=MAIL) == ["ufficio@example.com"]
    assert REAL_CC(2, folder="Clienti", message=MAIL) == []


def test_a_draft_for_the_same_number_elsewhere_does_not_block_a_reply(world):
    # A draft waiting for Clienti/42 blocked the reply to INBOX/42, even
    # on another account: the guard went by the number alone.
    from gigamail.core import reply_guard
    rs = rules_mod.store()
    rid = policy.store().create("reply_mail", {"message_id": "42", "body": "x", "account_id": 2,
                                               "folder": "Clienti"}, {}, ttl=600)
    rs.record(tg_risposte.RULE_ID, 2, "42", "anna.verdi@example.com", "awaiting_approval", "", rid,
              folder="Clienti")
    assert reply_guard.existing_reply("42")["request_id"] == rid              # as before, by number
    assert reply_guard.existing_reply("42", account_id=2, folder="Clienti")["request_id"] == rid
    assert reply_guard.existing_reply("42", account_id=2, folder="INBOX") is None
    assert reply_guard.existing_reply("42", account_id=3, folder="Clienti") is None


def test_a_reply_the_agent_asked_for_elsewhere_does_not_block_either(world):
    from gigamail.core import reply_guard
    rid = policy.store().create("reply_mail", {"message_id": "42", "body": "x", "account_id": 2,
                                               "folder": "Clienti"}, {}, ttl=600)
    assert reply_guard.existing_reply("42", account_id=2, folder="Clienti")["request_id"] == rid
    assert reply_guard.existing_reply("42", account_id=2, folder="INBOX") is None
    assert reply_guard.existing_reply("42", account_id=3, folder="Clienti") is None


def test_an_approved_reply_from_the_watcher_goes_out_encrypted(world, monkeypatch):
    # The approval from the notification is executed by the watcher's own
    # sender, not by the MCP server's: it did not carry the flag.
    from gigamail.watcher import approvals
    monkeypatch.setattr(mail_router, "get_message",
                        lambda **kw: dict(MAIL, encryption={"decrypted": True}))
    key = tg_risposte.register_context(2, MAIL)
    rid = tg_risposte.rispondi(None, world["tg"], key, "ok")
    assert policy.store().approve(rid, by="cli:test")
    sent = {}
    monkeypatch.setattr(mail_router, "send_message", lambda **kw: sent.update(kw) or {"success": True})
    approvals._execute_reply(rid, policy.store().get(rid)["args"])
    assert sent["encrypt"] is True and sent["to"] == "anna.verdi@example.com"


def test_two_drafts_for_the_same_number_keep_a_row_each(world, monkeypatch):
    # The second draft took the place of the first in the handled table:
    # editing the first answered "requeued: false".
    from gigamail.watcher import approvals
    monkeypatch.setattr(mail_router, "get_message", lambda **kw: dict(MAIL, id="42"))
    monkeypatch.setattr("gigamail.core.accounts.get_account_by_id",
                        lambda aid: {"id": aid, "type": "imap", "email": "mario.rossi@example.com"})
    mail = dict(MAIL, id="42")
    first = tg_risposte.rispondi(None, world["tg"], tg_risposte.register_context(2, mail, folder="Clienti"), "ok")
    second = tg_risposte.rispondi(None, world["tg"], tg_risposte.register_context(2, mail, folder="INBOX"), "ok")
    third = tg_risposte.rispondi(None, world["tg"], tg_risposte.register_context(3, mail, folder="INBOX"), "ok")
    assert first and second and third and len({first, second, third}) == 3
    rs = rules_mod.store()
    assert {rs.find_by_request(r)["folder"] for r in (first, second)} == {"Clienti", "INBOX"}
    assert rs.find_by_request(third)["account_id"] == 3
    assert policy.store().reject(first, by="cli:test edit")
    assert approvals.requeue_with_note(first, "più breve") is True


def _microsoft(monkeypatch, parent, folders):
    """A Microsoft account whose mail is in the folder with id `parent`;
    `folders` maps what a rule names (an id or one of Graph's names) to
    the id Graph answers."""
    from gigamail.core import mail as ms_mail
    monkeypatch.setattr(mail_router, "_account", lambda aid: {"id": aid, "type": "microsoft"})
    monkeypatch.setattr(ms_mail, "parent_folder_id", lambda mid: parent)
    monkeypatch.setattr(ms_mail, "folder_id", lambda name: folders.get(name, ""))
    return mail_router.folder_matcher(2, MAIL["id"], "INBOX")


def test_a_microsoft_mail_takes_the_copies_of_the_rules_on_its_own_folder(world, monkeypatch):
    # Microsoft mail is read by its id, so its context said "INBOX" for
    # every folder: a mail in "Privata" took the copies of an inbox rule.
    _rule(senders=["anna.verdi@example.com"], cc=["ufficio@example.com"])
    ids = {"inbox": "ID-INBOX", "archive": "ID-ARCHIVE"}
    assert REAL_CC(2, message=MAIL, belongs=_microsoft(monkeypatch, "ID-INBOX", ids)) == ["ufficio@example.com"]
    assert REAL_CC(2, message=MAIL, belongs=_microsoft(monkeypatch, "ID-PRIVATA", ids)) == []


def test_a_microsoft_folder_that_shares_a_name_is_another_folder(world, monkeypatch):
    # "Privata/Inbox" and "Privata/Archive" are not the inbox and the
    # archive: Graph's own names point at one folder each, by id.
    _rule(senders=["anna.verdi@example.com"], cc=["ufficio@example.com"])
    _rule(folder="archive", cc=["archivio@example.com"])
    ids = {"inbox": "ID-INBOX", "archive": "ID-ARCHIVE"}
    assert REAL_CC(2, message=MAIL, belongs=_microsoft(monkeypatch, "ID-PRIVATA-INBOX", ids)) == []
    assert REAL_CC(2, message=MAIL, belongs=_microsoft(monkeypatch, "ID-PRIVATA-ARCHIVE", ids)) == []
    assert REAL_CC(2, message=MAIL, belongs=_microsoft(monkeypatch, "ID-ARCHIVE", ids)) == ["archivio@example.com"]


def test_a_microsoft_rule_on_a_folder_chosen_by_id(world, monkeypatch):
    _rule(folder="AAMkAD-fornitori", cc=["acquisti@example.com"])
    ids = {"inbox": "ID-INBOX", "AAMkAD-fornitori": "AAMkAD-fornitori"}
    assert REAL_CC(2, message=MAIL, belongs=_microsoft(monkeypatch, "AAMkAD-fornitori", ids)) == ["acquisti@example.com"]
    assert REAL_CC(2, message=MAIL, belongs=_microsoft(monkeypatch, "ID-INBOX", ids)) == []


def test_when_microsoft_does_not_answer_nobody_goes_in_copy(world, monkeypatch):
    from gigamail.core import mail as ms_mail
    _rule(senders=["anna.verdi@example.com"], cc=["ufficio@example.com"])
    belongs = _microsoft(monkeypatch, "ID-INBOX", {"inbox": "ID-INBOX"})

    def down(mid):
        raise RuntimeError("502")
    monkeypatch.setattr(ms_mail, "parent_folder_id", down)
    assert belongs("inbox") is None
    assert REAL_CC(2, message=MAIL, belongs=belongs) == []


def test_the_place_of_a_microsoft_mail_is_asked_once(world, monkeypatch):
    from gigamail.core import mail as ms_mail
    asked = []
    belongs = _microsoft(monkeypatch, "ID-INBOX", {"inbox": "ID-INBOX", "archive": "ID-ARCHIVE"})
    monkeypatch.setattr(ms_mail, "parent_folder_id", lambda mid: asked.append(mid) or "ID-INBOX")
    assert belongs("inbox") is True and belongs("archive") is False and belongs("inbox") is True
    assert asked == [MAIL["id"]]


def test_an_imap_folder_is_the_same_by_its_path(world, monkeypatch):
    # A folder called "Posta in arrivo" is not the inbox.
    _rule(senders=["anna.verdi@example.com"], cc=["ufficio@example.com"])
    _rule(folder="Fornitori", cc=["acquisti@example.com"])
    monkeypatch.setattr(mail_router, "_account", lambda aid: {"id": aid, "type": "imap"})
    def at(folder):
        return mail_router.folder_matcher(2, "42", folder)
    assert REAL_CC(2, message=MAIL, belongs=at("INBOX")) == ["ufficio@example.com"]
    assert REAL_CC(2, message=MAIL, belongs=at("Posta in arrivo")) == []
    assert REAL_CC(2, message=MAIL, belongs=at("Privata/Inbox")) == []
    assert REAL_CC(2, message=MAIL, belongs=at("Fornitori")) == ["acquisti@example.com"]


def test_graph_names_a_folder_by_its_id(monkeypatch):
    from gigamail.core import mail as ms_mail

    class Answer:
        def __init__(self, data, status=200):
            self.data, self.status_code = data, status

        def raise_for_status(self):
            return None

        def json(self):
            return self.data

    def get(url, **kw):
        if url.endswith("/mailFolders/archive"):
            return Answer({"id": "ID-ARCHIVE"})
        if "/mailFolders/" in url:
            return Answer({}, 404)
        return Answer({"parentFolderId": "ID-ARCHIVE"})
    monkeypatch.setattr(ms_mail, "_headers", lambda: {})
    monkeypatch.setattr(ms_mail.requests, "get", get)
    assert ms_mail.parent_folder_id("m1") == "ID-ARCHIVE"
    assert ms_mail.folder_id("archive") == "ID-ARCHIVE"
    assert ms_mail.folder_id("no-such-folder") == ""


def test_a_draft_for_the_same_number_of_another_folder_does_not_stop_a_confirmation(world, monkeypatch):
    # A draft for Privata/80 stopped the confirmation for INBOX/80 of the
    # same account.
    monkeypatch.setattr("gigamail.core.accounts.get_account_by_id",
                        lambda aid: {"id": aid, "type": "imap", "email": "mario.rossi@example.com"})
    rs = rules_mod.store()
    rid = policy.store().create("reply_mail", {"to": "anna.verdi@example.com", "message_id": MAIL["id"],
                                               "account_id": 2, "folder": "Privata"}, {"body": "x"})
    rs.record(tg_risposte.handled_id(2, "Privata"), 2, MAIL["id"], "anna.verdi@example.com",
              "awaiting_approval", "", rid, folder="Privata")
    assert tg_risposte.draft_confirmation(None, world["tg"], 2, {}, MAIL, FREE_TIME)


def test_an_unknown_alert_queues_nothing():
    assert not tg_risposte.queue_desktop_reply("deadbeef", "ok")


def test_edit_from_the_desktop_redrafts_a_reply(world):
    key = tg_risposte.register_context(2, MAIL)
    old = tg_risposte.rispondi(None, world["tg"], key, "ok, va bene")
    assert policy.store().revoke(old, by="cli:test edit")
    assert cli._retry_di_regola(old, "piu' breve")
    world["draft"] = "Gentile Sig.ra Verdi, a venerdi'."
    assert tg_risposte.process_desktop_queue(None, world["tg"]) == 1
    new = [r["request_id"] for r in _requests() if r["request_id"] != old]
    assert len(new) == 1
    assert policy.store().get(new[0])["args"]["body"] == "Gentile Sig.ra Verdi, a venerdi'."
    assert "piu' breve" in world["prompts"][-1]


# ── the confirmation drafted at once ─────────────────────────────────

def test_a_free_time_named_by_the_client_gets_a_confirmation_draft(world):
    rid = tg_risposte.draft_confirmation(None, world["tg"], 2, {}, MAIL, FREE_TIME)
    assert rid
    assert policy.store().get(rid)["args"]["body"] == world["draft"]
    assert "Confirm the appointment" in world["prompts"][-1]
    assert "at our office" in world["prompts"][-1]
    assert world["notified"][-1]["rid"] == rid
    assert not any("Scrivo la risposta" in m["text"] for m in world["tg"].sent)
    # the same mail never gets a second draft
    assert tg_risposte.draft_confirmation(None, world["tg"], 2, {}, MAIL, FREE_TIME) is None


def test_without_telegram_the_draft_still_comes(world):
    rid = tg_risposte.draft_confirmation(None, None, 2, {"video": 1}, MAIL, FREE_TIME)
    assert rid
    assert world["notified"][-1]["buttons"] is None
    assert "by video call" in world["prompts"][-1]


@pytest.mark.parametrize("outcome", [
    dict(FREE_TIME, scelta_unica=False),               # several times offered
    dict(FREE_TIME, occupato=True),                    # busy
    dict(FREE_TIME, agenda_illeggibile=True),          # calendar unreadable
    {"stato": "disdetto"},
    {"stato": "nessuno"},
])
def test_no_draft_when_the_time_is_not_one_free_slot(world, outcome):
    assert tg_risposte.draft_confirmation(None, world["tg"], 2, {}, MAIL, outcome) is None
    assert world["prompts"] == []


def test_no_draft_when_the_calendar_says_busy(world, monkeypatch):
    monkeypatch.setattr(appointments, "libero", lambda start, end, escludi="": False)
    assert tg_risposte.draft_confirmation(None, world["tg"], 2, {}, MAIL, FREE_TIME) is None


def test_an_accepted_offered_time_gets_a_confirmation_draft(world):
    accepted = dict(FREE_TIME, stato="confermato", accetta=True)
    assert tg_risposte.draft_confirmation(
        None, world["tg"], 2, {}, MAIL, accepted, touched={"event_id": "ev-1"})
    # a repeated confirmation ("thanks, see you then") is not answered again
    world["prompts"].clear()
    again = dict(MAIL, id="4101")
    assert tg_risposte.draft_confirmation(
        None, world["tg"], 2, {}, again, accepted,
        touched={"event_id": "ev-1", "invariato": True}) is None


# ── wired into the watcher sweep ─────────────────────────────────────

def test_the_sweep_alerts_the_desktop_and_drafts_the_confirmation(world, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_EXTENSIONS", "appointments")
    monkeypatch.setattr(telegram_channel, "channel", lambda: world["tg"])
    monkeypatch.setattr(appointments, "store", lambda: type("S", (), {
        "aperti": lambda self, *a: [{"account_id": 2, "thread_key": "k"}]})())
    monkeypatch.setattr(appointments, "retry_pending_reads", lambda: 0, raising=False)
    monkeypatch.setattr(mail_router, "get_messages", lambda **kw: [dict(MAIL)])

    def fake_sweep(account_id, messages, corpo_di=None, avvisa=None, **kw):
        avvisa({"thread_key": "k"}, messages[0], MAIL["body_text"], FREE_TIME, None)
        return 0
    monkeypatch.setattr(appointments, "sweep", fake_sweep)
    w = watcher_mod.Watcher(interval=60)
    monkeypatch.setattr(w, "heartbeat", lambda: None)
    w.sweep_appointments()
    assert any(t["actions"] and t["actions"][0][1].startswith("gigamail://reply/")
               for t in world["toasts"])
    assert len(_requests()) == 1


# ── the kv helpers the queue relies on ───────────────────────────────

def test_kv_keys_and_delete():
    rs = rules_mod.store()
    rs.kv_set("desktop_reply_1", "a")
    rs.kv_set("desktop_reply_2", "b")
    rs.kv_set("desktopXreply_3", "c")              # "_" is not a wildcard
    assert rs.kv_keys("desktop_reply_") == ["desktop_reply_1", "desktop_reply_2"]
    assert rs.kv_delete("desktop_reply_1")
    assert not rs.kv_delete("desktop_reply_1")
