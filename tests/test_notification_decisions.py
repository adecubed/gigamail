"""Approve and Reject on a notification decide without a window: Approve
asks only for Windows Hello, Reject closes the request, and a notification
says how it went. Read and Edit still open the request's window."""
import pytest

from gigamail import cli, consent, policy


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    from gigamail.core import accounts
    account = {"id": 1, "email": "owner@example.com"}
    monkeypatch.setattr(accounts, "get_active_account", lambda: account)
    monkeypatch.setattr(accounts, "get_account_by_id", lambda aid: account)
    policy.set_store(policy.ApprovalStore(tmp_path / "approvals.db"))
    monkeypatch.setattr(cli, "_hide_own_console", lambda: None)
    yield
    policy.set_store(None)


@pytest.fixture
def seen(monkeypatch):
    """What the run did: notifications shown, links handed to the console."""
    out = {"notified": [], "forwarded": []}
    monkeypatch.setattr(cli, "_notify_outcome", lambda text: out["notified"].append(text))
    monkeypatch.setattr(cli, "_forward_to_console",
                        lambda url: out["forwarded"].append(url) or True)
    return out


def _request(tool="send_mail", args=None):
    args = args or {"to": "mario.rossi@example.com", "subject": "Prova", "body": "Ciao"}
    return policy.store().create(tool, args, {"to": args.get("to"), "subject": "Prova",
                                              "body": "Ciao"})


class _Url:
    def __init__(self, url):
        self.url = url


def test_approve_asks_hello_and_sends_without_the_console(monkeypatch, seen):
    rid = _request()
    asked = []
    monkeypatch.setattr(consent, "require_human", lambda reason: asked.append(reason) or True)
    from gigamail import completion
    monkeypatch.setattr(completion, "complete",
                        lambda r: {"status": policy.EXECUTED, "outcome": "ok"})
    assert cli.cmd_open_url(_Url(f"gigamail://approve/{rid}")) == 0
    assert asked and "Prova" in asked[0]
    assert seen["forwarded"] == [], "Approve must not open the console"
    assert policy.store().get(rid)["status"] in (policy.APPROVED, policy.EXECUTED)
    assert len(seen["notified"]) == 1


def test_a_failed_hello_sends_nothing_and_says_so(monkeypatch, seen):
    rid = _request()
    monkeypatch.setattr(consent, "require_human", lambda reason: False)
    from gigamail import completion
    monkeypatch.setattr(completion, "complete",
                        lambda r: pytest.fail("nothing may run without Hello"))
    assert cli.cmd_open_url(_Url(f"gigamail://approve/{rid}")) == 1
    assert policy.store().get(rid)["status"] == policy.PENDING
    assert seen["forwarded"] == []
    assert len(seen["notified"]) == 1


def test_reject_closes_the_request_without_a_window(monkeypatch, seen):
    rid = _request()
    monkeypatch.setattr(consent, "require_human",
                        lambda reason: pytest.fail("rejecting needs no Hello"))
    assert cli.cmd_open_url(_Url(f"gigamail://reject/{rid}")) == 0
    assert policy.store().get(rid)["status"] == policy.REJECTED
    assert seen["forwarded"] == []
    assert len(seen["notified"]) == 1


@pytest.mark.parametrize("action", ["show", "edit"])
def test_read_and_edit_still_open_the_requests_window(monkeypatch, seen, action):
    rid = _request()
    monkeypatch.setattr(consent, "require_human",
                        lambda reason: pytest.fail("reading asks nothing"))
    assert cli.cmd_open_url(_Url(f"gigamail://{action}/{rid}")) == 0
    assert seen["forwarded"] == [f"gigamail://{action}/{rid}"]


def test_a_request_to_read_whole_opens_the_window_even_on_approve(monkeypatch, seen):
    rid = _request()
    monkeypatch.setattr(policy, "pc_only", lambda rec: True)
    monkeypatch.setattr(consent, "require_human",
                        lambda reason: pytest.fail("read it first, in the window"))
    assert cli.cmd_open_url(_Url(f"gigamail://approve/{rid}")) == 0
    assert seen["forwarded"] == [f"gigamail://approve/{rid}"]


def test_an_unknown_request_goes_to_the_window_that_explains(monkeypatch, seen):
    assert cli.cmd_open_url(_Url("gigamail://approve/req_ab12")) == 0
    assert seen["forwarded"] == ["gigamail://approve/req_ab12"]


def test_without_hello_the_window_takes_over(monkeypatch, seen):
    rid = _request()

    def unavailable(reason):
        raise consent.ConsentUnavailable("no Hello here")
    monkeypatch.setattr(consent, "require_human", unavailable)
    assert cli.cmd_open_url(_Url(f"gigamail://approve/{rid}")) == 0
    assert seen["forwarded"] == [f"gigamail://approve/{rid}"]
    assert policy.store().get(rid)["status"] == policy.PENDING


def test_only_a_console_of_this_command_is_hidden():
    assert cli._console_is_ours([r"C:\GigaMail\resources\python\python.exe"])
    assert cli._console_is_ours([r"C:\repo\.venv\Scripts\python.exe",
                                 r"C:\Python310\python.exe"])
    assert not cli._console_is_ours([r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
                                     r"C:\Python310\python.exe"]), "a terminal the user typed in"
    assert not cli._console_is_ours([r"C:\Windows\System32\cmd.exe", "python.exe"])
    assert not cli._console_is_ours([])
    assert not cli._console_is_ours(["?", "python.exe"]), "unknown process: leave it"


def test_the_async_operation_iid_matches_windows():
    from gigamail import hello_window
    # IAsyncOperation<UserConsentVerificationResult>, as Windows defines it.
    assert str(hello_window.async_operation_iid()) == "fd596ffd-2318-558f-9dbe-d21df43764a5"


def test_hello_falls_back_when_the_own_window_cannot_start(monkeypatch):
    from gigamail import hello_window

    def cannot(reason):
        raise hello_window.HelloWindowError("no interop")
    monkeypatch.setattr(hello_window, "ask", cannot)
    used = []
    monkeypatch.setattr(consent, "_run_winrt", lambda op: used.append(op) or 0)
    monkeypatch.setattr(consent, "_bring_hello_to_front", lambda *a, **k: None)
    pytest.importorskip("winrt.windows.security.credentials.ui")
    assert consent._win_ask("GigaMail: test") is True
    assert used, "the usual prompt is asked when the own window could not start"
