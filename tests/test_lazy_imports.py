"""numpy and msal are loaded at their first use, not at start.

Both are needed by few installs and for few moments (numpy only by
semantic search, msal only by a Microsoft sign-in or token refresh), and
both were loaded by every process at import: the console backend, the
watcher and the MCP server paid for them in start time and in memory.
"""
import struct
import subprocess
import sys
from unittest.mock import Mock

import pytest

from gigamail.core import auth, mail_memory


def _loaded_after_importing(module: str) -> set:
    """Which of numpy and msal a fresh interpreter has loaded once it has
    imported `module`: a fresh one, because this process has them already."""
    code = (
        "import sys, importlib\n"
        f"importlib.import_module({module!r})\n"
        "print(' '.join(n for n in ('numpy', 'msal') if n in sys.modules))\n"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    return set(out.stdout.split())


@pytest.mark.parametrize("module", [
    "gigamail.http_api",        # the console backend
    "gigamail.watcher.runner",  # the watcher
    "gigamail.server",          # the MCP server
])
def test_a_process_starts_without_numpy_and_msal(module):
    assert _loaded_after_importing(module) == set()


def test_vectors_still_work_and_load_numpy_when_first_needed():
    vec = mail_memory._blob_to_vec(struct.pack("3f", 1.0, 2.0, 3.0), 3)
    assert [float(x) for x in vec] == [1.0, 2.0, 3.0]
    assert mail_memory._cosine_similarity(vec, vec) == pytest.approx(1.0)


def test_without_numpy_vectors_are_skipped_not_raised(monkeypatch):
    """numpy is optional: an install without it has no semantic search,
    and the two helpers answer "no vector" and "no similarity"."""
    monkeypatch.setattr(mail_memory, "_numpy_lib", mail_memory._NUMPY_UNSET)
    monkeypatch.setitem(sys.modules, "numpy", None)   # import numpy -> ImportError
    assert mail_memory._numpy() is None
    assert mail_memory._blob_to_vec(struct.pack("2f", 1.0, 2.0), 2) is None
    assert mail_memory._cosine_similarity([1.0], [1.0]) == 0.0


def test_auth_msal_is_still_there_for_whoever_asks():
    """`auth.msal` was a module attribute and tests replace it: it still
    resolves, to the real library, loading it on the way."""
    assert auth.msal.__name__ == "msal"
    assert auth._msal() is auth.msal


def test_a_replaced_msal_is_the_one_used(monkeypatch):
    class Cache:
        def deserialize(self, text):
            self.text = text

    class App:
        def __init__(self, client_id, authority=None, token_cache=None):
            self.token_cache = token_cache

    class Fake:
        SerializableTokenCache = Cache
        PublicClientApplication = App

    monkeypatch.setattr(auth, "msal", Fake)
    app, cache = auth._build_app("saved")
    assert isinstance(app, App) and isinstance(cache, Cache)
    assert cache.text == "saved" and app.token_cache is cache


def test_an_unknown_attribute_is_still_an_error():
    with pytest.raises(AttributeError):
        auth.no_such_thing  # noqa: B018


def test_asking_whether_someone_is_signed_in_does_not_load_msal(monkeypatch, tmp_path):
    """The console asks /auth/status every 30 seconds, also on an install
    with IMAP accounts only: with no token file the answer is no, and
    msal stays unloaded."""
    loader = Mock()
    monkeypatch.setattr(auth, "TOKEN_PATH", str(tmp_path / "no_token_cache.json"))
    monkeypatch.setattr(auth, "_msal", loader)
    assert auth.is_logged_in() is False

    from gigamail.http_api import accounts as accounts_api
    assert accounts_api.auth_status() == {"logged_in": False}
    # Not an exception raised by the loader: is_logged_in() swallows them.
    loader.assert_not_called()
