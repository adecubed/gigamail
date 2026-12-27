"""Config comune dei test GigaMail.

CRITICO: i moduli core calcolano i percorsi dati (APPDATA/ADE) al momento
dell'import, quindi l'ambiente va isolato PRIMA di importare qualunque
modulo del progetto. Questo conftest viene importato da pytest prima dei
moduli di test: qui ridirigiamo APPDATA e ADE_ROOT su una cartella
temporanea di sessione, poi attiviamo lo shim sys.path del package.
"""
import os
import sys
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="gigamail-tests-"))
(_TMP / "ADE").mkdir(parents=True, exist_ok=True)
os.environ["APPDATA"] = str(_TMP)
os.environ["ADE_ROOT"] = str(_TMP / "ADE")
# Installed clients may set newer overrides, which take precedence over
# ADE_ROOT/APPDATA. Never let a test session inherit production data paths.
for _name in ("GIGAMAIL_ROOT", "GIGAMAIL_DATA_DIR", "ADE_MAIL_DATA_DIR"):
    os.environ.pop(_name, None)
os.environ.pop("ADE_AGENT_CMD", None)
os.environ.pop("ADE_CONSOLE_TOKEN", None)
# La suite non deve MAI aprire un prompt Windows Hello / Touch ID vero sul
# PC di chi la lancia: il consenso e' negato di default. I test che vogliono
# un "si'" lo chiedono esplicitamente con allow + ADE_MAIL_DRYRUN.
os.environ["GIGAMAIL_CONSENT_BACKEND"] = "deny"
# ...e non deve nemmeno far comparire toast di sistema sul suo desktop.
os.environ["GIGAMAIL_NOTIFY_DESKTOP"] = "0"
# ...and must never write to the Keychain / Secret Service of whoever runs
# it: the keyring tests use a fake backend.
os.environ["GIGAMAIL_OS_KEYRING"] = "0"
# Lingua delle notifiche pinnata: la suite deve dare lo stesso esito sul
# PC italiano di Paolo e sui runner CI in inglese.
os.environ["GIGAMAIL_LANG"] = "it"
# Nessuna estensione accesa di default: la suite prova il core nudo. I test
# che ne vogliono una la accendono con le fixture qui sotto.
os.environ["GIGAMAIL_EXTENSIONS"] = ""
# No lookup of the latest version on PyPI/GitHub from the suite: the tests
# of update_check switch it back on and never touch the network.
os.environ["GIGAMAIL_NO_UPDATE_CHECK"] = "1"
# No daily ping from the suite, nor from the servers it starts: the tests
# of telemetry switch it back on against a server of their own.
os.environ["GIGAMAIL_TELEMETRY"] = "0"

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import pytest  # noqa: E402

import gigamail  # noqa: E402,F401 — attiva lo shim per core/


@pytest.fixture(autouse=True)
def _no_lock_held_for_life():
    """A watcher holds a lock for the life of its process. A test that
    runs one in the test process itself would leave that lock taken for
    every test after it."""
    from gigamail.core import process_lock
    yield
    for handle in process_lock._LIFETIME.values():
        handle.close()
    process_lock._LIFETIME.clear()


@pytest.fixture(autouse=True)
def _estensioni_pulite(monkeypatch):
    from gigamail.core import extensions
    monkeypatch.setenv("GIGAMAIL_EXTENSIONS", "")
    extensions.reset()
    yield
    extensions.reset()


@pytest.fixture()
def appointments_on(monkeypatch):
    """Gli appuntamenti (mail -> calendario) accesi."""
    monkeypatch.setenv("GIGAMAIL_EXTENSIONS", "appointments")


@pytest.fixture()
def estensione(monkeypatch):
    """Accende un'estensione di prova senza installarla: estensione(obj)."""
    from gigamail.core import extensions

    def accendi(ext):
        extensions.register(ext)
        attuali = [n for n in os.environ.get("GIGAMAIL_EXTENSIONS", "").split(",") if n]
        monkeypatch.setenv("GIGAMAIL_EXTENSIONS", ",".join(attuali + [ext.name]))
        return ext
    return accendi


@pytest.fixture()
def tmp_ade_root():
    """Percorso della finta %APPDATA%/ADE usata dai test."""
    return _TMP / "ADE"


@pytest.fixture()
def account_signature(monkeypatch):
    """Per-account signatures kept in memory: account_signature(aid, text)."""
    from gigamail.core import signature
    settings = {}
    monkeypatch.setattr(signature.accounts, "get_setting",
                        lambda key, default="": settings.get(key, default))
    monkeypatch.setattr(signature.accounts, "set_setting",
                        lambda key, value: settings.__setitem__(key, str(value)))

    def put(account_id, text):
        return signature.save(account_id, text)
    put.settings = settings
    return put


@pytest.fixture(autouse=True)
def _no_sent_via_line(request, monkeypatch):
    """Most tests check the exact body that is sent: the "Sent via GigaMail
    Desktop" line, on by default for users, is off here. Tests marked
    `sent_via` keep it, to test the line itself."""
    if request.node.get_closest_marker("sent_via"):
        yield
        return
    from gigamail.core import signature
    monkeypatch.setattr(signature, "sent_via_enabled", lambda account_id: False)
    yield


@pytest.fixture(autouse=True)
def _no_real_hello_prompt(monkeypatch):
    """No test may open the real Windows Hello prompt on the machine that
    runs it: the prompt on GigaMail's own window reports "not started", and
    the tests that fake the usual prompt (consent._run_winrt) keep working."""
    from gigamail import hello_window

    def not_started(reason):
        raise hello_window.HelloWindowError("no real prompt in tests")
    monkeypatch.setattr(hello_window, "ask", not_started)
