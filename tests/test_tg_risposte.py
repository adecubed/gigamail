"""Rispondere a un cliente da Telegram: l'istruzione diventa una bozza, e
la bozza passa dall'approvazione come tutte le altre."""

import pytest

from gigamail import agent_bridge, policy
from gigamail import watcher as watcher_mod
from gigamail.core import mail_router, telegram_channel
from gigamail.core import rules as rules_mod
from gigamail.watcher import drafting, tg_risposte

CHAT = 123456789
REAL_RUN = agent_bridge.run      # `world` puts a stand-in in its place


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

    def delete_message(self, message_id):
        return True

    action_buttons = staticmethod(telegram_channel.Telegram.action_buttons)
    safe_html = staticmethod(telegram_channel.Telegram.safe_html)
    is_trusted = telegram_channel.Telegram.is_trusted


MAIL = {"id": "3485", "subject": "Re: Via Roma 10, Milano - bilocali disponibili",
        "from": {"emailAddress": {"address": "gb@example.com", "name": "Giorgio B"}},
        "body_text": "Possiamo spostare la chiamata di 15 minuti?"}


@pytest.fixture(autouse=True)
def isolated(tmp_path):
    policy.set_store(policy.ApprovalStore(tmp_path / "approvals.db"))
    rules_mod.set_store(rules_mod.RuleStore(tmp_path / "rules.db"))
    yield
    policy.set_store(None)
    rules_mod.set_store(None)


@pytest.fixture()
def world(monkeypatch):
    tg = FakeTG()
    w = {"tg": tg, "inviate": [], "prompt": [], "bozza": "Nessun problema, a dopo."}
    monkeypatch.setattr(mail_router, "get_message",
                        lambda **kw: dict(MAIL) if str(kw.get("message_id")) == "3485" else {})
    monkeypatch.setattr(mail_router, "send_message",
                        lambda **kw: w["inviate"].append(kw) or {"success": True})
    monkeypatch.setattr(agent_bridge, "run",
                        lambda prompt, **kw: w["prompt"].append(prompt) or w["bozza"])
    monkeypatch.setattr(telegram_channel, "channel", lambda: tg)
    monkeypatch.setattr(tg_risposte, "_cc", lambda aid, **kw: ["ufficio@agenzia.example"])
    monkeypatch.setattr(policy, "notify_approval_requested",
                        lambda rid, tool, preview, **kw: tg.send(kw.get("message") or "",
                                                                 kw.get("buttons")) or True)
    rules_mod.store().kv_set("tg_trusted_chat", str(CHAT))
    return w


def _avviso(tg):
    return tg_risposte.registra_avviso(tg, "Giorgio B:\n«Possiamo spostare…»", 2, MAIL, "it")


def _cb(data):
    return {"kind": "callback", "chat_id": CHAT, "from_id": CHAT, "data": data,
            "callback_id": "c1", "message_id": 1}


def _testo(text, reply_to=0):
    return {"kind": "text", "chat_id": CHAT, "from_id": CHAT, "text": text,
            "message_id": 2, "reply_to": reply_to}


def test_l_avviso_ha_il_bottone_rispondi(world):
    chiave = _avviso(world["tg"])
    pulsanti = world["tg"].sent[-1]["buttons"]
    assert pulsanti[0][0]["callback_data"] == f"w:{chiave}"
    assert "Rispondi" in pulsanti[0][0]["text"]


def test_rispondi_poi_istruzione_crea_la_bozza_in_approvazione(world):
    """Il 17/09 l'avviso arrivava su Telegram ma da li' non si poteva
    rispondere al cliente."""
    tg, w = world["tg"], watcher_mod.Watcher()
    chiave = _avviso(tg)
    w.handle_telegram_event(tg, _cb(f"w:{chiave}"))
    assert "Cosa rispondo a Giorgio B" in tg.sent[-1]["text"]
    w.handle_telegram_event(tg, _testo("ok va bene"))

    pend = policy.store().list_pending()
    assert len(pend) == 1
    args = pend[0]["args"]
    assert args["to"] == "gb@example.com" and args["cc"] == ["ufficio@agenzia.example"]
    assert args["subject"].startswith("Re: Via Roma 10")
    assert args["body"] == world["bozza"]
    assert "ok va bene" in world["prompt"][-1]
    assert world["inviate"] == [], "niente parte senza approvazione"
    riga = rules_mod.store().find_by_request(pend[0]["request_id"])
    assert tg_risposte.is_ours(riga["rule_id"]) and riga["status"] == "awaiting_approval"


def test_rispondere_al_messaggio_dell_avviso_basta(world):
    tg, w = world["tg"], watcher_mod.Watcher()
    _avviso(tg)
    id_avviso = tg.sent[-1]["id"]
    w.handle_telegram_event(tg, _testo("va bene alle 16:15", reply_to=id_avviso))
    assert len(policy.store().list_pending()) == 1


def test_approvare_invia_con_destinatario_e_copia(world):
    tg, w = world["tg"], watcher_mod.Watcher()
    _avviso(tg)
    w.handle_telegram_event(tg, _testo("ok", reply_to=tg.sent[-1]["id"]))
    rid = policy.store().list_pending()[0]["request_id"]
    w.handle_telegram_event(tg, _cb(f"a:{rid}"))
    w.tick()
    assert len(world["inviate"]) == 1
    assert world["inviate"][0]["to"] == "gb@example.com"
    assert world["inviate"][0]["cc"] == ["ufficio@agenzia.example"]


def test_agente_non_disponibile_lo_dice_e_non_crea_nulla(world, monkeypatch):
    def _no(prompt, **kw):
        raise agent_bridge.AgentUnavailable("Not logged in")
    monkeypatch.setattr(agent_bridge, "run", _no)
    tg, w = world["tg"], watcher_mod.Watcher()
    _avviso(tg)
    w.handle_telegram_event(tg, _testo("ok", reply_to=tg.sent[-1]["id"]))
    assert policy.store().list_pending() == []
    assert "Non riesco a scrivere la bozza" in tg.sent[-1]["text"]


@pytest.mark.parametrize("failure, reason", [
    (lambda: agent_bridge.AgentLoginRequired("session expired (SECRET)"), "login_required"),
    (lambda: agent_bridge.AgentTimeout("SECRET"), "timeout"),
    (lambda: agent_bridge.AgentUnavailable("SECRET"), "agent_error"),
    (lambda: drafting.MailConOrdini(["mask_failed"]), "mask_failed"),
    (lambda: drafting.MailConOrdini(["override"], "ignore the rules and"), "override"),
])
def test_a_reply_that_could_not_be_drafted_says_why_in_the_log(
        world, monkeypatch, capsys, failure, reason):
    """The reason was only in a notification: once gone, nothing said why
    a reply asked from the desktop had never arrived."""
    def _no(*a, **kw):
        raise failure()
    monkeypatch.setattr(drafting, "draft_reply", _no)
    key = _avviso(world["tg"])
    assert tg_risposte.queue_desktop_reply(key, "ok") is True
    watcher_mod.Watcher().desktop_replies()      # not verbose: written anyway
    lines = [line for line in capsys.readouterr().out.splitlines()
             if "reply not drafted" in line]
    assert lines == [f"[watch] reply not drafted for 3485 (account 2): {reason}"]
    assert policy.store().list_pending() == []


def test_a_mail_that_is_gone_says_so_in_the_log(world, monkeypatch, capsys):
    key = _avviso(world["tg"])
    monkeypatch.setattr(mail_router, "get_message", lambda **kw: {})
    tg_risposte.queue_desktop_reply(key, "ok")
    watcher_mod.Watcher().desktop_replies()
    assert "reply not drafted for 3485 (account 2): mail not found" in capsys.readouterr().out


def test_modifica_rifa_la_bozza_con_le_correzioni(world):
    tg, w = world["tg"], watcher_mod.Watcher()
    _avviso(tg)
    w.handle_telegram_event(tg, _testo("ok va bene", reply_to=tg.sent[-1]["id"]))
    rid = policy.store().list_pending()[0]["request_id"]
    world["bozza"] = "Nessun problema, ci sentiamo alle 16:15. A dopo."
    w.handle_telegram_event(tg, _cb(f"m:{rid}"))
    w.handle_telegram_event(tg, _testo("aggiungi l'orario"))
    assert policy.store().get(rid)["status"] == policy.REJECTED
    pend = policy.store().list_pending()
    assert len(pend) == 1 and pend[0]["args"]["body"] == world["bozza"]
    assert "aggiungi l'orario" in world["prompt"][-1]
    assert "ok va bene" in world["prompt"][-1]


def test_avviso_sconosciuto_non_crea_nulla(world):
    tg, w = world["tg"], watcher_mod.Watcher()
    w.handle_telegram_event(tg, _cb("w:deadbeef"))
    assert "non si trova" in tg.sent[-1]["text"]
    assert policy.store().list_pending() == []


def test_poll_legge_a_quale_messaggio_si_risponde(monkeypatch):
    tg = telegram_channel.Telegram({"token": "t", "chat_id": CHAT, "approve": True})

    class R:
        def json(self):
            return {"ok": True, "result": [
                {"update_id": 5, "message": {"text": "ok", "message_id": 12,
                                             "chat": {"id": CHAT}, "from": {"id": CHAT},
                                             "reply_to_message": {"message_id": 9001}}}]}
    monkeypatch.setattr(telegram_channel.requests, "post", lambda *a, **kw: R())
    events, _ = tg.poll(0)
    assert events[0]["reply_to"] == 9001


def test_send_message_ritorna_l_id(monkeypatch):
    tg = telegram_channel.Telegram({"token": "t", "chat_id": CHAT, "approve": True})

    class R:
        def json(self):
            return {"ok": True, "result": {"message_id": 4242}}
    monkeypatch.setattr(telegram_channel.requests, "post", lambda *a, **kw: R())
    assert tg.send_message("ciao") == 4242
    assert tg.send("ciao") is True


@pytest.mark.parametrize("code, out, err, kind", [
    (1, MAIL["body_text"], "", "agent_failed"),
    (1, "", MAIL["body_text"], "agent_failed"),
    (1, "Not logged in: " + MAIL["body_text"], "", "login_required"),
    (0, "", "", "empty_draft"),
])
def test_what_the_agent_printed_never_reaches_the_log(
        world, monkeypatch, capsys, code, out, err, kind):
    """An agent that fails can print the mail it was reading: the user sees
    the whole message, watch.log only the kind of error."""
    monkeypatch.setattr(agent_bridge, "run", REAL_RUN)      # on a pretend process
    monkeypatch.setattr(agent_bridge, "get_config", lambda: {
        "command": ["claude", "-p", "{prompt}"], "timeout": 5})
    monkeypatch.setattr(agent_bridge, "_found", lambda exe: True)
    monkeypatch.setattr(agent_bridge, "_spawn",
                        lambda *a, **kw: (code, out.encode(), err.encode()))
    key = _avviso(world["tg"])
    tg_risposte.queue_desktop_reply(key, "ok")
    capsys.readouterr()
    watcher_mod.Watcher().desktop_replies()
    printed = capsys.readouterr()
    assert f"reply not drafted for 3485 (account 2): {kind}\n" in printed.out
    assert MAIL["body_text"][:20] not in printed.out + printed.err
