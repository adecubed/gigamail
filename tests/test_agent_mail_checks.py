"""The agent of the console's bar and the mail its request is about: the
rule that covers it, its documents, the extensions' constraints, and the
warnings shown on the card of the mail the agent prepared."""
from types import SimpleNamespace

import pytest

from gigamail import policy
from gigamail.core import extensions, knowledge_index
from gigamail.core import rules as rules_mod
from gigamail.http_api import agent

MAIL = {"id": "m1", "subject": "Quote for a kitchen",
        "from": "Mario Rossi <mario.rossi@example.com>",
        "body_text": "Good morning, is the kitchen of 12 m² still available?"}


@pytest.fixture()
def world(tmp_path, monkeypatch):
    rules = rules_mod.RuleStore(tmp_path / "rules.db")
    approvals = policy.ApprovalStore(tmp_path / "approvals.db")
    rules_mod.set_store(rules)
    policy.set_store(approvals)
    w = SimpleNamespace(rules=rules, approvals=approvals, identity={}, mails={"m1": MAIL},
                        active=[], tmp=tmp_path)
    monkeypatch.setattr(agent.core_accounts, "get_identity", lambda aid: dict(w.identity))
    monkeypatch.setattr(agent.mail_router, "get_message",
                        lambda aid, message_id=None, folder="": w.mails.get(message_id))
    monkeypatch.setattr(extensions, "active", lambda: list(w.active))
    monkeypatch.setattr(policy, "user_lang", lambda: "en")
    from gigamail.core import conversation
    monkeypatch.setattr(conversation, "of", lambda *a, **k: {"messages": []})
    yield w
    rules_mod.set_store(None)
    policy.set_store(None)


def _rule(w, **over):
    args = dict(account_id=1, trigger_kind="senders", trigger_values=["mario.rossi@example.com"],
                reply_style="Give the price from the list.", doc_paths=[], mode="semi",
                created_by="test", hello_verified_at=1.0)
    args.update(over)
    return w.rules.create(**args)


def _req(**over):
    return agent.AgentCommandRequest(**{"question": "answer this mail", "mail_id": "m1", **over})


def _prompt(w, **over):
    req = _req(**over)
    return agent._prompt_comando(req, 1, agent._mail_context(1, req.mail_id, req.folder))


def _mail_request(w, body, tool="send_mail", **args):
    full = {"account_id": 1, "to": "mario.rossi@example.com", "subject": "Re: Quote", "body": body}
    full.update(args)
    rid = w.approvals.create(tool, full, {"to": full["to"], "body": body})
    return w.approvals.get(rid)


# ── the prompt ───────────────────────────────────────────────────────

def test_the_rule_that_covers_the_mail_comes_with_its_documents(world):
    doc = world.tmp / "price_list.txt"
    doc.write_text("Model A, 12 m², price 9.500 euro", encoding="utf-8")
    rid = _rule(world, doc_paths=[str(doc)])
    text = _prompt(world)
    assert f"- The mail in context falls under reply rule {rid}" in text
    assert "Documents of that rule, the user's own files" in text
    assert "  | Model A, 12 m², price 9.500 euro" in text
    assert "price_list.txt" in text


def test_a_mail_no_rule_covers_gets_no_documents(world):
    doc = world.tmp / "price_list.txt"
    doc.write_text("price 9.500 euro", encoding="utf-8")
    _rule(world, trigger_values=["someone.else@example.com"], doc_paths=[str(doc)])
    _rule(world, account_id=2, doc_paths=[str(doc)])
    paused = _rule(world, doc_paths=[str(doc)])
    world.rules.pause(paused, "test")
    text = _prompt(world)
    assert "falls under reply rule" not in text and "9.500" not in text


def test_a_folder_rule_covers_the_mail_of_its_folder_only(world):
    rid = _rule(world, trigger_kind="folder", trigger_values=["Leads"])
    assert f"falls under reply rule {rid}" in _prompt(world, folder="leads")
    assert "falls under reply rule" not in _prompt(world, folder="INBOX")
    assert "falls under reply rule" not in _prompt(world)


def test_no_mail_in_context_adds_nothing(world):
    _rule(world)
    text = agent._prompt_comando(_req(mail_id=None), 1, agent._mail_context(1, None, None))
    assert "The mail in context" not in text
    assert agent._mail_context(1, "gone", None) is None, "a mail that cannot be read"


def test_the_extensions_switched_on_give_their_constraint_for_the_mail(world):
    seen = []

    class Trade(extensions.Extension):
        name = "trade"

        def draft_constraint(self, subject, body):
            seen.append((subject, body))
            return "ASKED FOR: the large size."

    world.active = [Trade()]
    text = _prompt(world)
    assert seen == [("Quote for a kitchen", MAIL["body_text"])]
    assert "What the user's extensions ask of an answer to the mail in context (binding):" in text
    assert "  ASKED FOR: the large size." in text


def test_an_extension_that_does_not_load_leaves_the_prompt_standing(world, monkeypatch):
    def broken():
        raise extensions.ExtensionError("not installed")

    monkeypatch.setattr(extensions, "active", broken)
    assert "User request: answer this mail" in _prompt(world)


# ── the warnings on the card ─────────────────────────────────────────

def _warnings(w, rec, **over):
    req = _req(**over)
    return agent._card_warnings(rec, req, 1, agent._mail_context(1, req.mail_id, req.folder))


def test_a_figure_with_no_source_is_named_on_the_card(world):
    rec = _mail_request(world, "The kitchen of 12 m² costs € 9.500.")
    lines = _warnings(world, rec)
    assert len(lines) == 1
    assert lines[0].startswith("Figures I cannot find") and "€ 9.500" in lines[0]
    assert "12 m²" not in lines[0], "the size is in the mail being answered"


def test_a_figure_from_any_of_the_sources_is_not_a_warning(world):
    rec = _mail_request(world, "The kitchen of 12 m² costs € 9.500.")
    world.identity = {"key_info": "Model A is sold at 9.500 euro"}
    assert _warnings(world, rec) == []
    world.identity = {}
    assert _warnings(world, rec, question="offer it at 9,500") == []
    assert _warnings(world, rec, history=[{"role": "user", "text": "the price is 9500"}]) == []

    doc = world.tmp / "list.txt"
    doc.write_text("A;12;9500", encoding="utf-8")
    _rule(world, doc_paths=[str(doc)])
    assert _warnings(world, rec) == []


def test_a_figure_in_the_users_documents_is_not_a_warning(world):
    folder = world.tmp / "knowledge"
    folder.mkdir()
    (folder / "terms.txt").write_text("Model A: 9.500 euro, deposit 10%.", encoding="utf-8")
    world.identity = {"file_paths": [str(folder)]}
    assert "9.500 euro" in knowledge_index.indexed_text([str(folder)])
    assert knowledge_index.indexed_text([]) == ""
    rec = _mail_request(world, "It costs € 9.500, with a deposit of 10%.")
    assert _warnings(world, rec, mail_id=None) == []


def test_a_reply_is_checked_against_the_mail_it_answers(world):
    world.mails["m2"] = {"id": "m2", "subject": "Offer", "from": "mario.rossi@example.com",
                         "body_text": "I can pay 1.200 euro a month."}
    rec = _mail_request(world, "I accept 1.200 € a month.", tool="reply_mail", message_id="m2")
    assert _warnings(world, rec) == [], "its own mail, not the one open in the console"
    rec = _mail_request(world, "I accept 1.300 € a month.", tool="reply_mail", message_id="m2")
    assert "1.300 €" in _warnings(world, rec)[0]


def test_an_extension_check_that_fails_gives_its_own_line(world):
    class Trade(extensions.Extension):
        name = "trade"

        def check_draft(self, subject, body, draft):
            if "small" not in draft:
                return extensions.DraftCheck(ok=True)
            return extensions.DraftCheck(ok=False, detail="asked large, proposed small",
                                         warning={"it": "Chiede il grande.", "en": "They ask for the large one."})

    class Silent(extensions.Extension):
        name = "silent"

        def check_draft(self, subject, body, draft):
            return extensions.DraftCheck(ok=False, detail="no reason given") if "small" in draft else None

    world.active = [Trade(), Silent()]
    assert _warnings(world, _mail_request(world, "I propose the large one.")) == []
    assert _warnings(world, _mail_request(world, "I propose the small one.")) == [
        "They ask for the large one.",
        "A check of the silent extension did not pass: no reason given"]


def test_an_extension_that_does_not_load_is_said_on_the_card(world, monkeypatch):
    def broken():
        raise extensions.ExtensionError("not installed")

    monkeypatch.setattr(extensions, "active", broken)
    lines = _warnings(world, _mail_request(world, "Thank you."))
    assert lines == ["An extension that is switched on did not load: "
                     "this mail was not checked by it."]


def test_a_rule_or_an_identity_change_is_not_checked(world):
    rid = world.approvals.create("update_identity", {"body": "I charge 500 EUR"}, {})
    assert _warnings(world, world.approvals.get(rid)) == []


def test_the_card_of_a_new_request_carries_its_warnings(world):
    before = agent._id_in_sospeso()
    rec = _mail_request(world, "It costs € 9.500.")
    cards = agent._richieste_nuove(before, lambda r: agent._card_warnings(r, _req(), 1, None))
    assert cards[0]["request_id"] == rec["request_id"]
    assert "€ 9.500" in cards[0]["warnings"][0]
    assert agent._richieste_nuove(before)[0]["warnings"] == []
