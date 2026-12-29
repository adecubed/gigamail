"""The content of an attachment never reaches the audit log. A mail sent
from the console carries its files in the request: each send wrote them
whole into agent_audit.jsonl, some megabytes a time, and left there a copy
of what the user had sent."""

import base64
import json

import pytest

from gigamail import policy

CONTENT = b"%PDF-1.4 floor plan of Via Roma 10" * 50
B64 = base64.b64encode(CONTENT).decode("ascii")


@pytest.fixture()
def log(tmp_path, monkeypatch):
    path = tmp_path / "agent_audit.jsonl"
    monkeypatch.setattr(policy, "_audit_path", lambda: path)
    return path


def _entry(log):
    return json.loads(log.read_text(encoding="utf-8").splitlines()[-1])


@pytest.mark.parametrize("field", ["data_b64", "contentBytes"])
def test_a_sent_attachment_is_logged_by_name_and_size(log, field):
    args = {"to": "mario.rossi@example.com", "subject": "Plan", "body": "text",
            "attachments": [{"name": "plan.pdf", "type": "application/pdf", field: B64}]}
    policy.audit("send_mail", args, "executed")
    assert B64[:60] not in log.read_text(encoding="utf-8")
    assert _entry(log)["args"] == {
        "to": "mario.rossi@example.com", "subject": "Plan",
        "attachments": [{"name": "plan.pdf", "type": "application/pdf",
                         "size": len(CONTENT)}]}
    # What is sent is the caller's own payload: the log works on a copy.
    assert args["attachments"][0][field] == B64


def test_attachments_inside_a_change_are_covered_too(log):
    policy.audit("edit", {"changes": {"attachments": [{"name": "a.pdf", "data_b64": B64}]}}, "ok")
    assert _entry(log)["args"]["changes"]["attachments"] == [
        {"name": "a.pdf", "size": len(CONTENT)}]


def test_attachments_given_as_paths_stay_as_they_are(log):
    args = {"attachments": ["C:/docs/plan.pdf"], "cc": None, "account_id": 1}
    policy.audit("send_mail", args, "approval_requested")
    assert _entry(log)["args"] == args


def test_content_that_is_not_text_does_not_break_the_log(log):
    policy.audit("send_mail", {"attachments": [{"name": "a", "data_b64": None}]}, "failed")
    assert _entry(log)["args"]["attachments"] == [{"name": "a", "size": 0}]
