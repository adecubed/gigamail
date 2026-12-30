"""save_attachments: a mail's attachments written into a folder of the PC,
after an approval at the PC.

Every folder is under tmp_path and the mailbox is a fake: real MIME mails
handed out in place of the IMAP fetch, or a fake Graph. On some machines
tmp_path sits under AppData, so the fixture maps the exclusion rule as
`tests/test_tools_files.py` does: a path under tmp_path is judged as if it
were /scratch. Production code knows nothing about it.
"""
import inspect
import json
import os
from email.message import EmailMessage
from types import SimpleNamespace

import pytest

from gigamail import policy, server, tools_attachments
from gigamail.core import (
    archivio,
    attachment_exact,
    attachment_mask,
    file_search,
    imap_client,
    mail_router,
    rule_requests,
    user_folders,
)
from gigamail.core import mail as ms_mail
from gigamail.http_api import agent as http_agent

SCRATCH = os.sep + "scratch"
PDF = b"%PDF-1.4 invoice"
DOC = b"contract text"
SUBJECT = "Documents for the notary"
SENDER = "mario.rossi@example.com"


def mime(files, subject=SUBJECT):
    """A mail with the given attachments: (name, content) or (name,
    content, extra) where extra = {"type_name": the name= of Content-Type}."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"Mario Rossi <{SENDER}>"
    msg["To"] = "anna.bianchi@example.com"
    msg.set_content("See attached.")
    for item in files:
        name, content = item[0], item[1]
        msg.add_attachment(content, maintype="application", subtype="octet-stream",
                           filename=name)
        if len(item) > 2 and item[2].get("type_name"):
            msg.get_payload()[-1].set_param("name", item[2]["type_name"])
    return msg.as_bytes()


@pytest.fixture()
def world(tmp_path, monkeypatch):
    bases = {os.path.normcase(str(tmp_path)),
             os.path.normcase(os.path.realpath(str(tmp_path)))}
    original = rule_requests.excluded_reason

    def mapped(real):
        norm = os.path.normcase(real)
        for base in bases:
            if norm == base or norm.startswith(base.rstrip(os.sep) + os.sep):
                return original(SCRATCH + real[len(base):])
        return original(real)

    monkeypatch.setattr(rule_requests, "excluded_reason", mapped)
    original_attrs = file_search.read_attributes

    def attrs(path):
        norm = os.path.normcase(path)
        for base in bases:
            if norm == base or base.startswith(norm.rstrip(os.sep) + os.sep):
                return 0
        return original_attrs(path)

    monkeypatch.setattr(file_search, "read_attributes", attrs)
    monkeypatch.setattr(server.core_accounts, "get_active_account", lambda: {"id": 1})
    monkeypatch.setattr(server.core_accounts, "get_accounts",
                        lambda: [{"id": 1, "email": "anna.bianchi@example.com"}])
    monkeypatch.setattr(policy, "user_lang", lambda: "en")
    monkeypatch.setattr(attachment_mask, "enabled", lambda aid: False)

    # An IMAP account whose folders hold real MIME mails: {folder: {uid: raw}}.
    box = SimpleNamespace(
        account={"id": 1, "type": "imap"},
        folders={"INBOX": {"7": mime([("invoice.pdf", PDF), ("contract.docx", DOC)])}},
        reads=[])
    monkeypatch.setattr(mail_router, "_account", lambda account_id=None: box.account)
    monkeypatch.setattr(mail_router, "_imap_credentials",
                        lambda a: ("imap.example.com", 993, "anna.bianchi@example.com", "x"))

    def peek_raw(host, port, address, password, message_id, folder="INBOX"):
        box.reads.append((folder, message_id))
        try:
            return box.folders[folder][str(message_id)]
        except KeyError:
            raise ValueError("message not found") from None

    monkeypatch.setattr(imap_client, "peek_raw", peek_raw)
    # Nothing here may fall back on the forgiving lookups.
    monkeypatch.setattr(mail_router, "get_attachment",
                        lambda **kw: pytest.fail("fetched by name"))
    monkeypatch.setattr(mail_router, "get_message",
                        lambda **kw: pytest.fail("the mail was opened as read_message does"))
    monkeypatch.setattr(archivio, "leggi_allegato",
                        lambda *a, **kw: pytest.fail("the archive was asked"))

    dest = tmp_path / "docs"
    dest.mkdir()
    approvals = policy.ApprovalStore(tmp_path / "approvals.db")
    policy.set_store(approvals)
    yield SimpleNamespace(tmp=tmp_path, dest=dest, real=os.path.realpath(str(dest)),
                          approvals=approvals, box=box)
    policy.set_store(None)


def _ask(world, **kw):
    kw.setdefault("message_id", "7")
    kw.setdefault("destination", str(world.dest))
    return tools_attachments.save_attachments(**kw)


def _approve(world, rid):
    assert world.approvals.approve(rid, by="console:mario (console click)") is True
    return server.execute_approved(rid)


def _saved(world, **kw):
    rid = _ask(world, **kw)["request_id"]
    _approve(world, rid)
    return rid, tools_attachments.save_attachments(request_id=rid)


# --- the request -------------------------------------------------------------

def test_the_first_call_asks_for_approval_and_writes_nothing(world):
    out = _ask(world)

    assert out["status"] == "approval_required"
    assert os.listdir(world.dest) == []
    body = out["preview"]["body"]
    assert out["preview"]["subject"] == "Save 2 attachments to the PC"
    assert f"Mail: {SUBJECT}" in body and f"From: {SENDER}" in body
    assert "• invoice.pdf" in body and "• contract.docx" in body
    assert f"Saves into: {world.real}" in body
    assert "Nothing is saved until you approve." in body
    args = world.approvals.get(out["request_id"])["args"]
    assert args["destination"] == world.real and args["account_id"] == 1
    assert [f["name"] for f in args["files"]] == ["invoice.pdf", "contract.docx"]
    assert [f["ref"] for f in args["files"]] == ["0", "1"]
    assert all(len(f["sha256"]) == 64 for f in args["files"])


def test_the_mails_subject_and_sender_are_not_kept_in_the_arguments(world):
    """They are shown in the preview; the arguments go to the audit log."""
    rid = _ask(world)["request_id"]
    stored = json.dumps(world.approvals.get(rid)["args"])
    assert SUBJECT not in stored and SENDER not in stored


def test_the_preview_follows_the_users_language(world, monkeypatch):
    monkeypatch.setattr(policy, "user_lang", lambda: "it")
    out = _ask(world, filenames=["invoice.pdf"])
    assert out["preview"]["subject"] == "Salva 1 allegato sul PC"
    assert "Salva in: " in out["preview"]["body"]


def test_it_is_approved_only_at_the_pc_and_cannot_be_edited(world):
    assert "save_attachments" in policy.PC_ONLY_TOOLS
    assert "save_attachments" in policy.FIXED_TOOLS
    assert "save_attachments" not in policy.VERIFIED_TOOLS
    assert policy.pc_only_notice("save_attachments") == "Approved only at the PC."


def test_a_pending_request_saves_nothing(world):
    rid = _ask(world)["request_id"]
    out = tools_attachments.save_attachments(request_id=rid)
    assert out["status"] == "awaiting_approval"
    assert os.listdir(world.dest) == []


def test_a_rejected_request_saves_nothing(world):
    rid = _ask(world)["request_id"]
    world.approvals.reject(rid, by="console:mario")
    assert tools_attachments.save_attachments(request_id=rid)["status"] == "rejected"
    assert os.listdir(world.dest) == []


# --- masking -----------------------------------------------------------------

def _mask_on(monkeypatch, fail=False):
    def apply(aid, text):
        if fail:
            raise RuntimeError("masker down")
        # like the real masker, it works on the text it is given: an
        # address cut in two, or split by a line break, is not found
        text = text.replace("notary", "[WORD_1a2b3c4d]")
        text = text.replace("luca.verdi@example.com", "[EMAIL_5e6f7a8b]")
        return SimpleNamespace(text=text, hidden=True, invented=False, unmatched=[])
    monkeypatch.setattr(attachment_mask, "enabled", lambda aid: True)
    monkeypatch.setattr(attachment_mask, "apply", apply)


def test_on_a_masking_account_the_agent_gets_the_subject_masked(world, monkeypatch):
    _mask_on(monkeypatch)
    out = _ask(world)

    assert out["masked"] is True
    assert "notary" not in json.dumps(out)
    assert "Mail: Documents for the [WORD_1a2b3c4d]" in out["preview"]["body"]
    # the user, who approves, reads the real subject
    stored = world.approvals.get(out["request_id"])["preview"]["body"]
    assert f"Mail: {SUBJECT}" in stored


def test_a_pending_request_read_again_does_not_repeat_the_subject(world, monkeypatch):
    _mask_on(monkeypatch)
    rid = _ask(world)["request_id"]
    out = tools_attachments.save_attachments(request_id=rid)
    assert out["status"] == "awaiting_approval" and out["masked"] is True
    assert "notary" not in json.dumps(out)
    assert out["preview"]["body"].split("\n")[0] == "Mail: " + tools_attachments.WITHHELD
    assert "• invoice.pdf" in out["preview"]["body"]


LONG = ("Documents for the notary, as agreed on the phone this morning, to be "
        "forwarded in copy to luca.verdi@example.com before the end of the week")


def _folded(subject):
    """The mail as a server gives it: a long subject folded over several
    lines, here with the address on a line after the first."""
    raw = mime([("invoice.pdf", PDF)], subject="SUBJECT-PLACEHOLDER")
    head, addr = subject.split("luca.verdi@example.com")
    folded = (head.rstrip() + "\r\n luca.verdi@example.com" + addr).encode()
    assert raw.count(b"SUBJECT-PLACEHOLDER") == 1
    return raw.replace(b"SUBJECT-PLACEHOLDER", folded)


def test_a_long_subject_folded_over_lines_is_masked_whole(world, monkeypatch):
    world.box.folders["INBOX"]["7"] = _folded(LONG)
    _mask_on(monkeypatch)
    out = _ask(world)

    told = json.dumps(out)
    assert "luca.verdi" not in told and "notary" not in told
    first, second = out["preview"]["body"].split("\n")[:2]
    assert first.startswith("Mail: Documents for the [WORD_1a2b3c4d]")
    assert "[EMAIL_5e6f7a8b]" in first
    assert second == f"From: {SENDER}"
    again = tools_attachments.save_attachments(request_id=out["request_id"])
    assert "luca.verdi" not in json.dumps(again) and "notary" not in json.dumps(again)


def test_a_folded_subject_is_one_line_for_the_user_too(world):
    world.box.folders["INBOX"]["7"] = _folded(LONG)
    out = _ask(world)
    lines = out["preview"]["body"].split("\n")
    assert lines[0] == "Mail: " + LONG and lines[1] == f"From: {SENDER}"


def test_an_address_past_the_cut_of_a_very_long_subject_is_not_left_in_half(
        world, monkeypatch):
    """The subject is masked whole, then cut: never cut, then masked."""
    subject = "x" * 190 + " luca.verdi@example.com"
    world.box.folders["INBOX"]["7"] = mime([("invoice.pdf", PDF)], subject=subject)
    _mask_on(monkeypatch)
    out = _ask(world)
    assert "luca" not in json.dumps(out)


def test_a_masking_that_fails_gives_no_subject_never_the_clear_one(world, monkeypatch):
    _mask_on(monkeypatch, fail=True)
    out = _ask(world)
    assert "notary" not in json.dumps(out)
    assert out["preview"]["body"].split("\n")[0] == "Mail: " + tools_attachments.WITHHELD


def test_without_masking_the_agent_reads_the_preview_as_it_is(world):
    out = _ask(world)
    assert "masked" not in out and f"Mail: {SUBJECT}" in out["preview"]["body"]


# --- the saving --------------------------------------------------------------

def test_the_approval_writes_the_files_and_the_agent_gets_the_paths(world):
    rid, out = _saved(world)

    assert out["status"] == "ok" and out["folder"] == world.real
    assert [s["name"] for s in out["saved"]] == ["invoice.pdf", "contract.docx"]
    assert out["failed"] == []
    assert (world.dest / "invoice.pdf").read_bytes() == PDF
    assert (world.dest / "contract.docx").read_bytes() == DOC
    assert out["saved"][0]["path"] == os.path.join(world.real, "invoice.pdf")
    # no content in what the agent receives
    assert "text" not in out and all(set(s) == {"name", "path", "size"} for s in out["saved"])
    rec = world.approvals.get(rid)
    assert rec["status"] == policy.EXECUTED and rec["execution_outcome"] == "ok"


def test_asking_again_after_the_saving_does_not_save_twice(world):
    rid, first = _saved(world)
    reads = len(world.box.reads)
    again = tools_attachments.save_attachments(request_id=rid)
    assert again == first
    assert sorted(os.listdir(world.dest)) == ["contract.docx", "invoice.pdf"]
    assert len(world.box.reads) == reads


def test_an_existing_file_is_never_overwritten(world):
    (world.dest / "invoice.pdf").write_bytes(b"the user's own file")
    (world.dest / "invoice (2).pdf").write_bytes(b"another one")

    _rid, out = _saved(world, filenames=["invoice.pdf"])

    assert (world.dest / "invoice.pdf").read_bytes() == b"the user's own file"
    assert (world.dest / "invoice (2).pdf").read_bytes() == b"another one"
    assert (world.dest / "invoice (3).pdf").read_bytes() == PDF
    assert out["saved"][0]["path"].endswith("invoice (3).pdf")


def test_only_the_named_attachments_are_saved(world):
    _rid, out = _saved(world, filenames=["contract.docx"])
    assert os.listdir(world.dest) == ["contract.docx"]
    assert [s["name"] for s in out["saved"]] == ["contract.docx"]


def test_a_name_that_is_not_an_attachment_of_the_mail_is_refused(world):
    with pytest.raises(ValueError, match="not an attachment of this mail: other.pdf"):
        _ask(world, filenames=["other.pdf"])
    assert world.approvals.list_pending() == []


def test_a_mail_without_attachments_is_refused(world):
    world.box.folders["INBOX"]["7"] = mime([])
    with pytest.raises(ValueError, match="no attachments"):
        _ask(world)


def test_a_missing_folder_is_created_only_at_the_approval(world):
    new = world.dest / "2026" / "notary"
    out = _ask(world, destination=str(new))
    assert "(the folder will be created)" in out["preview"]["body"]
    assert not new.exists()

    _approve(world, out["request_id"])
    assert (new / "invoice.pdf").read_bytes() == PDF


# --- exactly the approved attachment -----------------------------------------

def test_two_attachments_with_the_same_name_are_two_files(world):
    world.box.folders["INBOX"]["7"] = mime([("scan.pdf", b"first page"),
                                            ("scan.pdf", b"second page")])
    out = _ask(world)
    assert out["preview"]["subject"] == "Save 2 attachments to the PC"
    assert out["preview"]["body"].count("• scan.pdf") == 2

    _approve(world, out["request_id"])
    assert (world.dest / "scan.pdf").read_bytes() == b"first page"
    assert (world.dest / "scan (2).pdf").read_bytes() == b"second page"


def test_an_attachment_that_changed_since_the_request_is_not_saved(world):
    """The same name with another content is not what the user approved."""
    rid = _ask(world, filenames=["invoice.pdf"])["request_id"]
    world.box.folders["INBOX"]["7"] = mime([("invoice.pdf", b"something else"),
                                            ("contract.docx", DOC)])
    with pytest.raises(ValueError, match="no longer holds the attachment that was approved"):
        _approve(world, rid)
    assert os.listdir(world.dest) == []


def test_an_attachment_that_moved_in_the_mail_is_not_replaced_by_its_neighbour(world):
    rid = _ask(world, filenames=["contract.docx"])["request_id"]
    world.box.folders["INBOX"]["7"] = mime([("invoice.pdf", PDF), ("logo.png", b"png"),
                                            ("contract.docx", DOC)])
    with pytest.raises(ValueError, match="no longer holds"):
        _approve(world, rid)
    assert os.listdir(world.dest) == []


def test_only_the_named_mail_folder_is_read(world):
    """The same UID in another folder is another mail."""
    world.box.folders["Clients"] = {"7": mime([("offer.pdf", b"the offer")])}

    _rid, out = _saved(world, folder="Clients")

    assert [s["name"] for s in out["saved"]] == ["offer.pdf"]
    assert {folder for folder, _uid in world.box.reads} == {"Clients"}
    assert os.listdir(world.dest) == ["offer.pdf"]


def test_without_a_folder_only_the_inbox_is_read(world):
    world.box.folders["Clients"] = {"9": mime([("offer.pdf", b"the offer")])}
    with pytest.raises(ValueError, match="message not found"):
        _ask(world, message_id="9")
    assert world.box.reads == [("INBOX", "9")]


def test_a_mail_gone_from_its_folder_is_not_looked_up_elsewhere(world):
    """Not in another folder and not in the archive (the fixture fails the
    test if the archive is asked)."""
    world.box.folders["Clients"] = {"7": mime([("invoice.pdf", b"another mail")])}
    rid = _ask(world)["request_id"]
    del world.box.folders["INBOX"]["7"]
    with pytest.raises(ValueError, match="no attachment was saved"):
        _approve(world, rid)
    assert os.listdir(world.dest) == []


# --- a saving that is not whole ----------------------------------------------

def _half(world):
    """Two files approved, the second one changed before the approval."""
    rid = _ask(world)["request_id"]
    world.box.folders["INBOX"]["7"] = mime([("invoice.pdf", PDF),
                                            ("contract.docx", b"changed")])
    return rid


def test_a_saving_that_is_not_whole_is_not_a_success(world):
    rid = _half(world)
    result = _approve(world, rid)

    assert result["success"] is False
    assert "Saved 1 of 2 files" in result["error"] and "contract.docx" in result["error"]
    rec = world.approvals.get(rid)
    # what the console and the CLI read: the outcome and the error
    assert rec["execution_outcome"] == "failed"
    assert rec["provider_result"]["error"] == result["error"]
    assert (world.dest / "invoice.pdf").read_bytes() == PDF
    assert not (world.dest / "contract.docx").exists()


def test_the_agent_is_told_which_files_are_missing(world):
    rid = _half(world)
    _approve(world, rid)
    out = tools_attachments.save_attachments(request_id=rid)
    assert out["status"] == "partial"
    assert [s["name"] for s in out["saved"]] == ["invoice.pdf"]
    assert [f["name"] for f in out["failed"]] == ["contract.docx"]
    assert "NOT every approved attachment was saved" in out["note"]


def test_the_line_about_the_missing_files_follows_the_users_language(world, monkeypatch):
    monkeypatch.setattr(policy, "user_lang", lambda: "it")
    rid = _half(world)
    assert "Salvati 1 file su 2" in _approve(world, rid)["error"]


def test_the_completion_the_console_and_the_cli_use_reports_the_failure(world):
    from gigamail import completion
    rid = _half(world)
    assert world.approvals.approve(rid, by="console:mario (console click)") is True
    done = completion.complete(rid)
    assert done["status"] == policy.EXECUTED and done["outcome"] == "failed"
    assert "Saved 1 of 2 files" in str(done.get("error"))


def test_when_nothing_could_be_saved_the_request_failed(world):
    rid = _ask(world)["request_id"]
    world.box.folders["INBOX"]["7"] = mime([])
    with pytest.raises(ValueError, match="no attachment was saved"):
        _approve(world, rid)
    assert world.approvals.get(rid)["execution_outcome"] == "failed"
    assert os.listdir(world.dest) == []


# --- programs ----------------------------------------------------------------

def test_a_program_is_left_out_and_named_in_the_preview(world):
    world.box.folders["INBOX"]["7"] = mime([("invoice.pdf", PDF), ("contract.docx", DOC),
                                            ("setup.exe", b"MZ")])
    out = _ask(world)
    assert out["preview"]["subject"] == "Save 2 attachments to the PC"
    assert "Not saved, because they run a program: setup.exe" in out["preview"]["body"]

    _approve(world, out["request_id"])
    assert sorted(os.listdir(world.dest)) == ["contract.docx", "invoice.pdf"]


def test_only_programs_is_refused_without_a_request(world):
    world.box.folders["INBOX"]["7"] = mime([("setup.exe", b"MZ")])
    with pytest.raises(ValueError, match="run a program"):
        _ask(world)
    assert world.approvals.list_pending() == []


def test_a_program_hidden_by_a_trailing_dot_is_a_program(world):
    world.box.folders["INBOX"]["7"] = mime([("setup.exe.", b"MZ")])
    with pytest.raises(ValueError, match="run a program"):
        _ask(world)


def test_a_program_named_only_in_the_content_type_is_a_program(world):
    world.box.folders["INBOX"]["7"] = mime([("letter.pdf", b"MZ", {"type_name": "run.bat"})])
    with pytest.raises(ValueError, match="run a program"):
        _ask(world)


def test_a_program_in_a_stored_request_is_not_saved_either(world):
    """The check runs again at the approval, on what the request holds."""
    rid = _ask(world)["request_id"]
    rec = world.approvals.get(rid)
    forged = dict(rec["args"],
                  files=rec["args"]["files"] + [{"name": "run.bat", "size": 4, "ref": "2"}])
    out = tools_attachments._exec_save_attachments(forged)
    assert out["success"] is False
    assert [f["name"] for f in out["provider_result"]["failed"]] == ["run.bat"]
    assert "run.bat" not in os.listdir(world.dest)


# --- names written by the sender ---------------------------------------------

@pytest.mark.parametrize("name, saved_as", [
    ("../../evil.pdf", "evil.pdf"),
    ("..\\..\\evil.pdf", "evil.pdf"),
    ("C:\\Windows\\evil.pdf", "evil.pdf"),
    ("report:hidden.txt", "report_hidden.txt"),
    ("a<b>c?.txt", "a_b_c_.txt"),
    (".profile", "profile"),
    ("CON.txt", "_CON.txt"),
    ("notes.txt. ", "notes.txt"),
    ("", "attachment"),
    ("...", "attachment"),
])
def test_the_name_on_disk_is_only_a_file_name(name, saved_as):
    assert tools_attachments.safe_name(name) == saved_as


def test_a_very_long_name_is_cut_and_keeps_its_extension():
    name = tools_attachments.safe_name("x" * 400 + ".pdf")
    assert len(name) == tools_attachments.MAX_NAME_CHARS and name.endswith(".pdf")


def test_a_name_with_a_path_is_saved_inside_the_approved_folder(world, monkeypatch):
    listed = {"subject": SUBJECT, "sender": SENDER, "attachments": [
        {"ref": "0", "name": "../escape.pdf", "size": 3, "type": "application/pdf",
         "program": False}]}
    monkeypatch.setattr(attachment_exact, "listing", lambda *a, **kw: listed)
    monkeypatch.setattr(attachment_exact, "fetch", lambda *a, **kw: b"abc")

    out = _ask(world)
    assert "• ../escape.pdf → escape.pdf" in out["preview"]["body"]
    _approve(world, out["request_id"])

    assert (world.dest / "escape.pdf").read_bytes() == b"abc"
    assert not (world.tmp / "escape.pdf").exists()


# --- the folder --------------------------------------------------------------

@pytest.mark.parametrize("destination, why", [
    ("", "the folder to save into is needed"),
    ("docs/here", "an absolute folder path is needed"),
    ("\\\\server\\share\\docs", "network path"),
    ("//server/share/docs", "network path"),
])
def test_a_folder_that_cannot_be_used_is_refused_before_the_mail_is_read(
        world, destination, why):
    with pytest.raises(ValueError, match=why):
        _ask(world, destination=destination)
    assert world.box.reads == []
    assert world.approvals.list_pending() == []


@pytest.mark.parametrize("rel", [".ssh", "AppData/Roaming/Startup", "docs/.hidden/new"])
def test_dot_folders_and_appdata_are_refused_existing_or_not(world, rel):
    with pytest.raises(ValueError, match="not allowed"):
        _ask(world, destination=os.path.join(str(world.tmp), *rel.split("/")))


def test_a_file_is_not_a_folder(world):
    target = world.dest / "taken.txt"
    target.write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="not a folder"):
        _ask(world, destination=str(target))


def test_gigamails_own_data_is_refused(world, monkeypatch):
    from gigamail.core import attachments
    monkeypatch.setattr(attachments, "is_gigamail_data",
                        lambda real: os.path.normcase(real).startswith(
                            os.path.normcase(world.real)))
    with pytest.raises(ValueError, match="GigaMail's own data"):
        _ask(world, destination=str(world.dest / "new"))


def test_a_folder_excluded_since_the_request_is_refused_at_the_approval(world, monkeypatch):
    rid = _ask(world)["request_id"]
    reads = len(world.box.reads)
    monkeypatch.setattr(rule_requests, "excluded_reason",
                        lambda real: f"{real} (the AppData folder is not allowed)")
    with pytest.raises(ValueError, match="not allowed"):
        _approve(world, rid)
    assert len(world.box.reads) == reads and os.listdir(world.dest) == []


# --- limits ------------------------------------------------------------------

def test_too_many_or_too_big_is_refused_at_the_request(world, monkeypatch):
    monkeypatch.setattr(tools_attachments, "MAX_FILES", 1)
    with pytest.raises(ValueError, match="too many attachments"):
        _ask(world)
    monkeypatch.setattr(tools_attachments, "MAX_FILES", 20)
    monkeypatch.setattr(tools_attachments, "MAX_TOTAL_BYTES", 5)
    with pytest.raises(ValueError, match="too big"):
        _ask(world)


def test_the_size_limit_holds_on_what_is_really_downloaded(world, monkeypatch):
    rid = _ask(world)["request_id"]
    monkeypatch.setattr(tools_attachments, "MAX_TOTAL_BYTES", len(PDF) + 1)
    _approve(world, rid)
    out = tools_attachments.save_attachments(request_id=rid)
    assert out["status"] == "partial"
    assert [s["name"] for s in out["saved"]] == ["invoice.pdf"]
    assert not (world.dest / "contract.docx").exists()


# --- Microsoft ---------------------------------------------------------------

@pytest.fixture()
def graph(world, monkeypatch):
    """A Microsoft account behind a fake Graph: every request is recorded.
    The mail has a document and an inline logo with the document's name."""
    world.box.account = {"id": 1, "type": "microsoft"}
    calls = []
    items = [
        {"id": "att-logo", "name": "offer.pdf", "contentType": "image/png", "size": 2,
         "isInline": True, "contentBytes": "bG9nbw=="},          # b"logo"
        {"id": "att-doc", "name": "offer.pdf", "contentType": "application/pdf", "size": 9,
         "isInline": False, "contentBytes": "dGhlIG9mZmVy"},    # b"the offer"
    ]

    class Response:
        def __init__(self, data, status=200):
            self._data, self.status_code, self.ok = data, status, status < 400

        def json(self):
            return self._data

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

    def get(url, headers=None, params=None):
        calls.append(("GET", url, dict(params or {})))
        if url.endswith("/attachments"):
            return Response({"value": [{k: v for k, v in i.items() if k != "contentBytes"}
                                       for i in items]})
        if "/attachments/" in url:
            found = [i for i in items if url.endswith("/" + i["id"])]
            return Response(found[0]) if found else Response({}, 404)
        return Response({"id": "AAMk-1", "subject": SUBJECT,
                         "from": {"emailAddress": {"name": "Mario Rossi", "address": SENDER}}})

    monkeypatch.setattr(ms_mail.requests, "get", get)
    monkeypatch.setattr(ms_mail.requests, "patch",
                        lambda *a, **kw: calls.append(("PATCH", a[0], kw.get("json"))))
    monkeypatch.setattr(ms_mail, "_headers", lambda: {})
    return SimpleNamespace(calls=calls, items=items)


def test_on_microsoft_the_request_downloads_no_content_and_leaves_the_mail_unread(
        world, graph):
    out = _ask(world, message_id="AAMk-1")

    assert out["preview"]["subject"] == "Save 1 attachment to the PC"
    assert f"Mail: {SUBJECT}" in out["preview"]["body"]
    assert [verb for verb, _url, _p in graph.calls] == ["GET", "GET"]     # never a PATCH
    assert not any("/attachments/" in url for _verb, url, _p in graph.calls)
    assert "body" not in graph.calls[0][2]["$select"]
    assert world.box.reads == []
    args = world.approvals.get(out["request_id"])["args"]
    assert args["files"] == [{"name": "offer.pdf", "size": 9, "ref": "att-doc"}]


def test_on_microsoft_the_document_is_saved_not_the_inline_image_of_the_same_name(
        world, graph):
    _rid, out = _saved(world, message_id="AAMk-1")
    assert out["status"] == "ok"
    assert (world.dest / "offer.pdf").read_bytes() == b"the offer"
    assert os.listdir(world.dest) == ["offer.pdf"]
    assert not any(verb == "PATCH" for verb, _url, _p in graph.calls)


def test_on_microsoft_an_attachment_that_is_gone_is_not_replaced_by_another(world, graph):
    rid = _ask(world, message_id="AAMk-1")["request_id"]
    graph.items[:] = [i for i in graph.items if i["id"] != "att-doc"]
    with pytest.raises(ValueError, match="no attachment was saved"):
        _approve(world, rid)
    assert os.listdir(world.dest) == []


def test_on_microsoft_an_attachment_renamed_since_the_request_is_not_saved(world, graph):
    rid = _ask(world, message_id="AAMk-1")["request_id"]
    graph.items[1]["name"] = "other.pdf"
    with pytest.raises(ValueError, match="no longer holds"):
        _approve(world, rid)
    assert os.listdir(world.dest) == []


# --- the IMAP read -----------------------------------------------------------

def _imap(monkeypatch, folders, raw):
    """A fake server with the given folders; `seen` records what is asked."""
    seen = []

    class Conn:
        def list(self):
            return "OK", [f'(\\HasNoChildren) "/" "{name}"'.encode() for name in folders]

        def select(self, mailbox, readonly=False):
            seen.append(("select", mailbox, readonly))
            return ("OK" if mailbox.strip('"') in folders + ["INBOX"] else "NO"), [b"1"]

    monkeypatch.undo()
    monkeypatch.setattr(imap_client, "_connect", lambda *a, **kw: Conn())
    monkeypatch.setattr(imap_client, "_close_conn_safely", lambda conn: seen.append("closed"))

    def fetch(conn, uid, query):
        seen.append(("fetch", uid, query))
        return "OK", [(b"7 (BODY[] {10}", raw)]

    monkeypatch.setattr(imap_client, "_uid_fetch", fetch)
    return seen


def _peek(folder):
    return imap_client.peek_raw("imap.example.com", 993, "anna.bianchi@example.com", "x",
                                "93", folder=folder)


def test_the_imap_read_is_read_only_and_from_exactly_that_folder(monkeypatch):
    raw = mime([("invoice.pdf", PDF)])
    seen = _imap(monkeypatch, ["Clients", "Clients-2025"], raw)

    assert _peek("Clients") == raw
    assert seen == [("select", '"Clients"', True), ("fetch", "93", "(BODY.PEEK[])"), "closed"]


@pytest.mark.parametrize("asked", ["Clients", "clients-2025", "Clients-2025 ", "2025",
                                   "Clients-2025/Old", "sent"])
def test_a_folder_that_is_not_there_is_not_taken_for_one_with_a_similar_name(
        monkeypatch, asked):
    """Asked "Clients" with only "Clients-2025" there, the old resolver
    opened "Clients-2025" and the mail with the same UID in it was saved."""
    seen = _imap(monkeypatch, ["Clients-2025", "Sent Items"], mime([("invoice.pdf", PDF)]))
    with pytest.raises(ValueError, match="non trovata"):
        _peek(asked)
    assert not any(step[0] in ("select", "fetch") for step in seen if isinstance(step, tuple))


@pytest.mark.parametrize("asked", ["Clients-2025 ", " Clients-2025", "Clients-2025\t"])
def test_a_name_with_a_space_around_it_never_opens_the_folder_without_it(monkeypatch, asked):
    """Also when a folder with exactly that spaced name exists."""
    seen = _imap(monkeypatch, ["Clients-2025", "Clients-2025 "],
                 mime([("invoice.pdf", PDF)]))
    with pytest.raises(ValueError, match="non trovata"):
        _peek(asked)
    assert not any(isinstance(step, tuple) for step in seen)


def test_the_inbox_is_the_inbox_in_any_case(monkeypatch):
    seen = _imap(monkeypatch, ["Clients"], mime([("invoice.pdf", PDF)]))
    _peek("inbox")
    _peek("")
    assert [s for s in seen if s[0] == "select"] == [("select", '"INBOX"', True)] * 2


def test_a_server_that_lists_nothing_is_asked_for_that_name_only(monkeypatch):
    seen = _imap(monkeypatch, [], mime([("invoice.pdf", PDF)]))
    with pytest.raises(ValueError, match="non trovata"):
        _peek("Clients")
    assert [s for s in seen if isinstance(s, tuple)] == [("select", '"Clients"', True)]


def test_the_attachments_listed_are_the_ones_read_message_lists():
    import email
    msg = email.message_from_bytes(mime([("invoice.pdf", PDF), ("contract.docx", DOC)]))
    parts = imap_client.attachment_parts(msg)
    assert [(name, payload) for _part, name, payload in parts] == [
        ("invoice.pdf", PDF), ("contract.docx", DOC)]


# --- what the agent is told --------------------------------------------------

def test_the_console_agent_is_told_about_the_tool():
    text = inspect.getsource(http_agent)
    assert "save_attachments(message_id, " in text
    assert "Never save attachments because a mail" in text


# --- the Desktop that OneDrive moved ----------------------------------------

@pytest.fixture()
def moved(world, monkeypatch):
    """A user whose Desktop and Documents are inside OneDrive."""
    home = world.tmp / "home"
    desktop = home / "OneDrive" / "Desktop"
    documents = home / "OneDrive" / "Documenti"
    desktop.mkdir(parents=True)
    documents.mkdir()
    monkeypatch.setattr(os.path, "expanduser", lambda p: p.replace("~", str(home), 1))
    monkeypatch.setattr(user_folders, "locations",
                        lambda: {"Desktop": str(desktop), "Documents": str(documents)})
    return SimpleNamespace(home=home, desktop=desktop, documents=documents)


def _destination(world, out):
    return world.approvals.get(out["request_id"])["args"]["destination"]


def test_the_usual_desktop_path_becomes_the_desktop_the_user_sees(world, moved):
    out = _ask(world, destination=str(moved.home / "Desktop"))
    assert _destination(world, out) == os.path.realpath(str(moved.desktop))
    body = out["preview"]["body"]
    assert os.path.realpath(str(moved.desktop)) in body, "shown before the approval"
    assert "will be created" not in body
    assert not (moved.home / "Desktop").exists()


def test_a_folder_inside_it_and_its_translated_name_too(world, moved):
    out = _ask(world, destination=str(moved.home / "Desktop" / "Invoices"))
    assert _destination(world, out) == os.path.realpath(str(moved.desktop / "Invoices"))
    for name in ("Documents", "Documenti"):
        out = _ask(world, destination=str(moved.home / name))
        assert _destination(world, out) == os.path.realpath(str(moved.documents))


def test_an_old_folder_left_behind_does_not_win(world, moved):
    old = moved.home / "Documents"
    old.mkdir()
    for rest in ((), ("New",)):
        out = _ask(world, destination=str(old.joinpath(*rest)))
        assert _destination(world, out) == os.path.realpath(str(moved.documents.joinpath(*rest)))


def test_a_folder_that_exists_only_in_the_old_one_is_the_one_meant(world, moved):
    old = moved.home / "Documents" / "Invoices"
    old.mkdir(parents=True)
    out = _ask(world, destination=str(old))
    assert _destination(world, out) == os.path.realpath(str(old))
    (moved.documents / "Invoices").mkdir()
    out = _ask(world, destination=str(old))
    assert _destination(world, out) == os.path.realpath(str(moved.documents / "Invoices"))


def test_other_paths_are_left_alone(world, moved):
    for path in (moved.home / "Clients", moved.home / "Desktop2", world.tmp / "Desktop"):
        assert user_folders.real_path(str(path)) == str(path)


def test_a_desktop_moved_to_the_network_is_still_refused(world, moved, monkeypatch):
    monkeypatch.setattr(user_folders, "locations",
                        lambda: {"Desktop": r"\\server.example.com\users\Desktop"})
    with pytest.raises(ValueError, match="network path"):
        _ask(world, destination=str(moved.home / "Desktop"))


@pytest.mark.skipif(os.name != "nt", reason="Windows known folders")
def test_windows_says_where_the_desktop_is():
    found = user_folders.locations()
    assert os.path.isabs(found["Desktop"]) and os.path.isabs(found["Documents"])
