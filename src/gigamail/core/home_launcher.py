"""A launcher for the MCP server at a fixed place in the home folder.

The desktop app's Python lives inside the installed app, at a path that
changes with the system and with where the user put the app. An MCP client
that can only be given one command for every user (the OpenBot app catalog,
for example) needs a path that is the same everywhere:

    ~/.gigamail/bin/gigamail-server        macOS, Linux (a /bin/sh script)
    ~/.gigamail/bin/gigamail-server.exe    Windows

The desktop backend writes it at every start, so after an update or a move
of the app it starts the server of the installation that is there now.

macOS, Linux: the script sets GIGAMAIL_ROOT to the console's data folder,
unless the caller already set one, so server and console see the same
accounts and approvals.

Windows: a client given ~/.gigamail/bin/gigamail-server, with no extension,
finds only an .exe there: libuv and CreateProcess add .com or .exe to a
path, never .cmd. So the launcher is the app's own gigamail-server.exe
(Scripts\\ next to the bundled Python) with its shebang set to that Python's
full path. It sets no GIGAMAIL_ROOT: the server then uses %APPDATA%\\ADE,
which is the console's default folder too.

Nothing else uses this file: Claude, Codex, the console and the CLI keep
starting the server as before. A pip installation does not write it, so a
development venv never takes it over from the desktop app.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

NAME = "gigamail-server"


def bin_dir() -> Path:
    return Path.home() / ".gigamail" / "bin"


def launcher_path(windows: bool | None = None) -> Path:
    windows = (os.name == "nt") if windows is None else windows
    return bin_dir() / (NAME + ".exe" if windows else NAME)


def _sh_quote(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


def posix_script(python: str, root: str) -> str:
    return (
        "#!/bin/sh\n"
        "# Written by the GigaMail desktop app at every start: do not edit.\n"
        "# Starts the MCP server of the GigaMail installed on this computer.\n"
        f"if [ -z \"${{GIGAMAIL_ROOT:-}}\" ]; then GIGAMAIL_ROOT={_sh_quote(root)}; fi\n"
        "export GIGAMAIL_ROOT\n"
        f"exec {_sh_quote(python)} -m gigamail.server \"$@\"\n"
    )


def windows_exe(launcher: bytes, python: str) -> bytes:
    """A distlib launcher with its shebang set to `python`, quoted. Raises
    ValueError when `launcher` is not one (shebang, then the zipped script)."""
    zip_at = launcher.rfind(b"\nPK\x03\x04")
    bang = launcher.rfind(b"#!", 0, zip_at) if zip_at >= 0 else -1
    if bang < 0 or b"\n" in launcher[bang:zip_at]:
        raise ValueError("not a distlib launcher")
    return launcher[:bang] + b'#!"' + python.encode("utf-8") + b'"' + launcher[zip_at:]


def _windows_source(python: str) -> Path:
    return Path(python).parent / "Scripts" / (NAME + ".exe")


def desired(python: str | None = None, root: str | None = None,
            windows: bool | None = None) -> tuple[Path, bytes]:
    windows = (os.name == "nt") if windows is None else windows
    if python is None:
        python = sys.executable
    if windows:
        content = windows_exe(_windows_source(python).read_bytes(), python)
    else:
        if root is None:
            from gigamail.core.data_paths import app_root
            root = str(app_root())
        content = posix_script(python, root).encode("utf-8")
    return launcher_path(windows), content


def write_at_start() -> str:
    """Write the launcher when this is the desktop app's Python. Returns one
    line for the console's terminal. Raises on a file it cannot read or
    write: the caller logs it and goes on."""
    from gigamail.core.update_check import install_kind
    if install_kind() != "desktop":
        return "not written (not the desktop app)"
    path, content = desired()
    try:
        if path.read_bytes() == content:
            return f"{path} (unchanged)"
    except OSError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
        if os.name != "nt":
            os.chmod(tmp, 0o755)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return f"{path} (written)"
