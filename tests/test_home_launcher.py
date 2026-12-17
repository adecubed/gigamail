"""~/.gigamail/bin/gigamail-server: the fixed-path launcher the desktop
backend writes at every start (core/home_launcher)."""

import io
import os
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from gigamail.core import home_launcher

STUB = b"MZ launcher stub\x00\x01"
SHEBANG = b"#!<launcher_dir>\\..\\python.exe"
MAIN = "import sys\nfrom gigamail.server import main\nsys.exit(main())\n"


def _zipped(main: str = MAIN) -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("__main__.py", main)
    return data.getvalue()


def _source_launcher() -> bytes:
    return STUB + SHEBANG + b"\n" + _zipped()


def _parts(launcher: bytes) -> tuple[bytes, bytes, str]:
    """(stub, shebang line, __main__.py) of a launcher."""
    zip_at = launcher.rfind(b"\nPK\x03\x04")
    bang = launcher.rfind(b"#!", 0, zip_at)
    with zipfile.ZipFile(io.BytesIO(launcher[zip_at + 1:])) as archive:
        main = archive.read("__main__.py").decode("utf-8")
    return launcher[:bang], launcher[bang:zip_at], main


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setenv("GIGAMAIL_ROOT", str(tmp_path / "root"))
    # On Windows the launcher is made from the Scripts\gigamail-server.exe
    # next to the running Python: a venv has none there (its Python is
    # already inside Scripts), so the tests bring their own.
    source = tmp_path / "source" / "gigamail-server.exe"
    source.parent.mkdir()
    source.write_bytes(_source_launcher())
    monkeypatch.setattr(home_launcher, "_windows_source", lambda python: source)
    return tmp_path


@pytest.fixture
def desktop(home, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_INSTALL_KIND", "desktop")
    return home


def test_paths_are_fixed_under_home(home):
    assert home_launcher.launcher_path(windows=False) == home / ".gigamail" / "bin" / "gigamail-server"
    assert home_launcher.launcher_path(windows=True) == home / ".gigamail" / "bin" / "gigamail-server.exe"


def test_pip_install_writes_nothing(home, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_INSTALL_KIND", "pip")
    assert "not written" in home_launcher.write_at_start()
    assert not (home / ".gigamail").exists()


def test_nothing_is_written_until_the_user_asks(desktop):
    """A start of the app never puts the launcher there by itself."""
    assert "nobody asked" in home_launcher.write_at_start()
    assert not (desktop / ".gigamail").exists()
    st = home_launcher.status()
    assert st["available"] and not st["present"] and not st["connected"]
    assert st["command"] == "~/.gigamail/bin/gigamail-server"


def test_connect_writes_and_the_start_then_keeps_it(desktop):
    st = home_launcher.connect()
    path = home_launcher.launcher_path()
    assert st["connected"] and st["present"] and st["path"] == str(path)
    assert sys.executable.encode("utf-8") in path.read_bytes()
    assert "(unchanged)" in home_launcher.write_at_start()


def test_connect_is_for_the_desktop_app_only(home, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_INSTALL_KIND", "pip")
    assert home_launcher.status()["available"] is False
    with pytest.raises(RuntimeError):
        home_launcher.connect()
    assert not (home / ".gigamail").exists()


def test_a_moved_app_rewrites_the_launcher_at_start(desktop):
    path = home_launcher.launcher_path()
    path.parent.mkdir(parents=True)
    path.write_text("#!/bin/sh\nexec /old/place/python3 -m gigamail.server\n", encoding="utf-8")
    assert home_launcher.status()["connected"] is False
    assert "(written)" in home_launcher.write_at_start()
    assert b"/old/place" not in path.read_bytes()
    assert home_launcher.status()["connected"] is True


def test_the_route_writes_only_on_a_console_click(desktop):
    from fastapi.testclient import TestClient

    from gigamail import http_api
    from gigamail.http_api import console_click
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        with TestClient(http_api.app) as c:
            assert c.get("/agent/openbot").json()["connected"] is False
            assert c.post("/agent/openbot/connect").status_code == 403
            assert not home_launcher.launcher_path().exists()
            r = c.post("/agent/openbot/connect", headers={console_click.HEADER: secret})
            assert r.status_code == 200 and r.json()["connected"] is True
    finally:
        console_click.set_secret("")


def test_the_route_refuses_outside_the_desktop_app(home, monkeypatch):
    from fastapi.testclient import TestClient

    from gigamail import http_api
    from gigamail.http_api import console_click
    monkeypatch.setenv("GIGAMAIL_INSTALL_KIND", "pip")
    secret = "s" * 40
    console_click.set_secret(secret)
    try:
        with TestClient(http_api.app) as c:
            assert c.post("/agent/openbot/connect", headers={console_click.HEADER: secret}).status_code == 409
    finally:
        console_click.set_secret("")


def test_windows_exe_points_the_launcher_at_the_full_python_path():
    out = home_launcher.windows_exe(
        _source_launcher(), r"C:\Program Files\GigaMail\resources\python\python.exe", r"C:\data")
    stub, shebang, _ = _parts(out)
    assert stub == STUB
    assert shebang == b'#!"C:\\Program Files\\GigaMail\\resources\\python\\python.exe"'


def test_windows_exe_sets_the_data_folder_unless_the_caller_set_one(monkeypatch):
    """Same rule as the /bin/sh script: the console's data folder, unless
    GIGAMAIL_ROOT is already there. Runs the launcher's own __main__.py."""
    out = home_launcher.windows_exe(_source_launcher(), r"C:\python.exe", r"C:\Users\Mario's\data é")
    _, _, main = _parts(out)
    assert main.endswith(MAIN)
    preamble = main[: -len(MAIN)]

    # The preamble writes os.environ itself: set the variable first, so
    # monkeypatch knows to put it back as it was when the test ends.
    monkeypatch.setenv("GIGAMAIL_ROOT", "placeholder")
    monkeypatch.delenv("GIGAMAIL_ROOT")
    exec(preamble, {})
    assert os.environ["GIGAMAIL_ROOT"] == r"C:\Users\Mario's\data é"

    monkeypatch.setenv("GIGAMAIL_ROOT", r"D:\chosen")
    exec(preamble, {})
    assert os.environ["GIGAMAIL_ROOT"] == r"D:\chosen"

    monkeypatch.setenv("GIGAMAIL_ROOT", "  ")
    exec(preamble, {})
    assert os.environ["GIGAMAIL_ROOT"] == r"C:\Users\Mario's\data é"


def test_windows_exe_is_the_same_bytes_every_time():
    """write_at_start rewrites the file only when its content changes."""
    first = home_launcher.windows_exe(_source_launcher(), r"C:\python.exe", r"C:\data")
    assert first == home_launcher.windows_exe(_source_launcher(), r"C:\python.exe", r"C:\data")
    assert first != home_launcher.windows_exe(_source_launcher(), r"C:\python.exe", r"C:\other")


def test_windows_exe_refuses_a_file_that_is_not_a_launcher():
    with pytest.raises(ValueError):
        home_launcher.windows_exe(b"MZ no zip here", r"C:\python.exe", r"C:\data")
    with pytest.raises(ValueError):
        home_launcher.windows_exe(STUB + SHEBANG + b"\nPK\x03\x04not a zip", r"C:\python.exe", r"C:\data")


def test_windows_desired_reads_the_scripts_launcher(tmp_path):
    python = tmp_path / "python" / "python.exe"
    (python.parent / "Scripts").mkdir(parents=True)
    (python.parent / "Scripts" / "gigamail-server.exe").write_bytes(_source_launcher())
    path, content = home_launcher.desired(python=str(python), root=r"C:\data", windows=True)
    assert path.name == "gigamail-server.exe"
    stub, shebang, main = _parts(content)
    assert (stub, shebang) == (STUB, b'#!"' + str(python).encode() + b'"')
    assert repr(r"C:\data") in main


@pytest.mark.skipif(os.name != "nt", reason="write_at_start makes the .exe only on Windows")
def test_a_changed_data_folder_rewrites_the_windows_launcher(desktop, monkeypatch):
    home = desktop
    home_launcher.connect()
    assert "(unchanged)" in home_launcher.write_at_start()
    monkeypatch.setenv("GIGAMAIL_ROOT", str(home / "moved"))
    assert "(written)" in home_launcher.write_at_start()
    assert repr(str(home / "moved")) in _parts(home_launcher.launcher_path().read_bytes())[2]


@pytest.mark.skipif(os.name == "nt", reason="runs the /bin/sh script")
def test_posix_script_runs_the_server_with_root_and_args(home, tmp_path):
    fake = tmp_path / "fake python's"
    fake.write_text('#!/bin/sh\necho "ROOT=$GIGAMAIL_ROOT"\necho "ARGS=$*"\n', encoding="utf-8")
    fake.chmod(0o755)
    script = tmp_path / "launcher"
    script.write_text(home_launcher.posix_script(str(fake), "/data/with space"), encoding="utf-8")
    script.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k != "GIGAMAIL_ROOT"}
    out = subprocess.run([str(script), "--x"], capture_output=True, text=True, env=env, check=True).stdout
    assert "ROOT=/data/with space" in out
    assert "ARGS=-m gigamail.server --x" in out
    env["GIGAMAIL_ROOT"] = "/chosen"
    out = subprocess.run([str(script)], capture_output=True, text=True, env=env, check=True).stdout
    assert "ROOT=/chosen" in out


@pytest.mark.skipif(os.name == "nt", reason="POSIX file mode")
def test_written_launcher_is_executable(desktop):
    home_launcher.connect()
    mode = home_launcher.launcher_path().stat().st_mode
    assert mode & stat.S_IXUSR
