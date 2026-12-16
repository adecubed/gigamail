"""~/.gigamail/bin/gigamail-server: the fixed-path launcher the desktop
backend writes at every start (core/home_launcher)."""

import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from gigamail.core import home_launcher

STUB = b"MZ launcher stub\x00\x01"
ZIPPED = b"\nPK\x03\x04zipped __main__.py"


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setenv("GIGAMAIL_ROOT", str(tmp_path / "root"))
    # On Windows the launcher is made from the Scripts\gigamail-server.exe
    # next to the running Python: a venv has none there (its Python is
    # already inside Scripts), so the tests bring their own.
    source = tmp_path / "source" / "gigamail-server.exe"
    source.parent.mkdir()
    source.write_bytes(STUB + b"#!<launcher_dir>\\..\\python.exe" + ZIPPED)
    monkeypatch.setattr(home_launcher, "_windows_source", lambda python: source)
    return tmp_path


def test_paths_are_fixed_under_home(home):
    assert home_launcher.launcher_path(windows=False) == home / ".gigamail" / "bin" / "gigamail-server"
    assert home_launcher.launcher_path(windows=True) == home / ".gigamail" / "bin" / "gigamail-server.exe"


def test_pip_install_writes_nothing(home, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_INSTALL_KIND", "pip")
    assert "not written" in home_launcher.write_at_start()
    assert not (home / ".gigamail").exists()


def test_desktop_install_writes_then_leaves_it_alone(home, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_INSTALL_KIND", "desktop")
    first = home_launcher.write_at_start()
    path = home_launcher.launcher_path()
    assert "(written)" in first and path.exists()
    assert sys.executable.encode("utf-8") in path.read_bytes()
    assert "(unchanged)" in home_launcher.write_at_start()


def test_a_moved_app_rewrites_the_launcher(home, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_INSTALL_KIND", "desktop")
    path = home_launcher.launcher_path()
    path.parent.mkdir(parents=True)
    path.write_text("#!/bin/sh\nexec /old/place/python3 -m gigamail.server\n", encoding="utf-8")
    assert "(written)" in home_launcher.write_at_start()
    assert b"/old/place" not in path.read_bytes()


def test_windows_exe_points_the_launcher_at_the_full_python_path():
    launcher = STUB + b"#!<launcher_dir>\\..\\python.exe" + ZIPPED
    out = home_launcher.windows_exe(launcher, r"C:\Program Files\GigaMail\resources\python\python.exe")
    assert out == STUB + b'#!"C:\\Program Files\\GigaMail\\resources\\python\\python.exe"' + ZIPPED


def test_windows_exe_refuses_a_file_that_is_not_a_launcher():
    with pytest.raises(ValueError):
        home_launcher.windows_exe(b"MZ no zip here", r"C:\python.exe")


def test_windows_desired_reads_the_scripts_launcher(tmp_path):
    python = tmp_path / "python" / "python.exe"
    (python.parent / "Scripts").mkdir(parents=True)
    (python.parent / "Scripts" / "gigamail-server.exe").write_bytes(STUB + b"#!<launcher_dir>\\..\\python.exe" + ZIPPED)
    path, content = home_launcher.desired(python=str(python), windows=True)
    assert path.name == "gigamail-server.exe"
    assert content == STUB + b'#!"' + str(python).encode() + b'"' + ZIPPED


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
def test_written_launcher_is_executable(home, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_INSTALL_KIND", "desktop")
    home_launcher.write_at_start()
    mode = home_launcher.launcher_path().stat().st_mode
    assert mode & stat.S_IXUSR
