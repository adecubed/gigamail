"""A correction written in the agent bar is about the mail the agent
prepared a moment before: the prompt carries the mails of the conversation
that still wait for approval."""
import time
from types import SimpleNamespace

import pytest

from gigamail import policy
from gigamail.core import attachment_mask
from gigamail.http_api import agent

IBAN = "IT60X0542811101000000123456"


@pytest.fixture()
def approvals(tmp_path, monkeypatch):
    store = policy.ApprovalStore(tmp_path / "approvals.db")
    policy.set_store(store)
    settings = {}
    monkeypatch.setattr(attachment_mask.accounts, "get_setting",
                        lambda key, default="": settings.get(key, default))
    monkeypatch.setattr(attachment_mask.accounts, "set_setting",
                        lambda key, value: settings.__setitem__(key, str(value)))
    monkeypatch.setattr(attachment_mask.ade_masker, "get_user_masks", lambda aid: [])
    yield SimpleNamespace(store=store)
    policy.set_store(None)


def _mail(store, **over):
    args = {"account_id": 1, "to": "mario.rossi@example.com", "subject": "Visit on Thursday",
            "body": "Good morning,\nI confirm the visit on Thursday at 16:00 in Via Roma 10.",
            "cc": None, "bcc": None}
    args.update(over)
    return store.create("send_mail", args, {"to": args["to"], "subject": args["subject"],
                                            "body": args["body"]})


def _prompt(waiting, question="make it 17:00"):
    return agent._prompt_comando(agent.AgentCommandRequest(question=question, waiting=waiting), 1)


def test_the_prompt_always_teaches_how_to_correct_a_waiting_mail(approvals):
    text = _prompt([])
    assert "A correction to a mail that is waiting" in text
    assert "Waiting for the user's approval, prepared by you" not in text


def test_a_waiting_mail_reaches_the_agent_with_its_arguments_and_whole_text(approvals):
    rid = _mail(approvals.store)
    text = _prompt([rid])
    assert "Waiting for the user's approval, prepared by you" in text
    assert f"- Request {rid}, tool send_mail, arguments:" in text
    assert '"to": "mario.rossi@example.com"' in text
    assert '"subject": "Visit on Thursday"' in text
    assert "  | Good morning," in text
    assert "  | I confirm the visit on Thursday at 16:00 in Via Roma 10." in text
    # before the conversation and the request, which come last
    assert text.index("Waiting for the user's approval, prepared") < text.index("User request: make it 17:00")


def test_a_reply_carries_the_message_it_answers(approvals):
    rid = approvals.store.create(
        "reply_mail", {"account_id": 2, "message_id": "msg-1", "folder": "INBOX", "body": "Thank you."},
        {"to": "mario.rossi@example.com", "body": "Thank you."})
    text = _prompt([rid])
    assert '"message_id": "msg-1"' in text and '"account_id": 2' in text
    assert "  | Thank you." in text


def test_only_requests_still_waiting_are_listed(approvals):
    decided = _mail(approvals.store, subject="Decided")
    approvals.store.reject(decided, by="test")
    expired = _mail(approvals.store, subject="Expired")
    with approvals.store._conn() as conn:
        conn.execute("UPDATE approvals SET expires_at=? WHERE request_id=?", (time.time() - 5, expired))
    text = _prompt([decided, expired, "req_unknown", "", "not an id; drop table"])
    assert "Waiting for the user's approval, prepared by you" not in text
    assert "Decided" not in text and "Expired" not in text


def test_a_rule_or_an_identity_change_is_not_listed(approvals):
    rid = approvals.store.create("update_identity", {"body": "Tone: formal"}, {"body": "Tone: formal"})
    assert "Tone: formal" not in _prompt([rid])


def test_at_most_three_mails_each_once_and_a_long_text_is_cut(approvals):
    ids = [_mail(approvals.store, subject=f"Mail {i}") for i in range(5)]
    text = _prompt(ids + ids)
    assert [f"Mail {i}" in text for i in range(5)] == [True, True, True, False, False]
    assert text.count("- Request ") == 3

    long_one = _mail(approvals.store, body="x" * (agent.WAITING_BODY_MAX + 50))
    text = _prompt([long_one])
    assert "x" * (agent.WAITING_BODY_MAX + 1) not in text
    assert "  | [...]" in text


def test_on_an_account_that_masks_the_text_goes_masked(approvals):
    attachment_mask.set_enabled(1, True)
    rid = _mail(approvals.store, body=f"Please pay to IBAN: {IBAN} by Friday.")
    text = _prompt([rid])
    assert IBAN not in text
    assert "by Friday." in text


def test_a_masking_that_fails_leaves_the_text_out(approvals, monkeypatch):
    attachment_mask.set_enabled(1, True)

    def broken(account_id, text):
        raise RuntimeError("masker down")

    monkeypatch.setattr(attachment_mask, "apply", broken)
    rid = _mail(approvals.store, body=f"Please pay to IBAN: {IBAN} by Friday.")
    text = _prompt([rid])
    assert IBAN not in text and "by Friday." not in text
    assert f"- Request {rid}, tool send_mail" in text
    assert "the masking failed" in text


def test_values_restored_for_the_human_go_back_as_placeholders(approvals, monkeypatch):
    from gigamail.core import mask_vault
    seen = {}

    def remask(obj, revealed):
        seen["revealed"] = revealed
        return {**obj, "body": obj["body"].replace(IBAN, "[IBAN_1a2b3c4d]")}

    monkeypatch.setattr(mask_vault, "remask", remask)
    args = {"account_id": 1, "to": "mario.rossi@example.com", "subject": "Payment",
            "body": f"Pay to {IBAN}."}
    rid = approvals.store.create("send_mail", args, {
        "body": args["body"], "reveals": [{"placeholder": "[IBAN_1a2b3c4d]", "label": "IBAN"}]})
    text = _prompt([rid])
    assert seen["revealed"] == [{"placeholder": "[IBAN_1a2b3c4d]", "label": "IBAN"}]
    assert IBAN not in text and "  | Pay to [IBAN_1a2b3c4d]." in text
