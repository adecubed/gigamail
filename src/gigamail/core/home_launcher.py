"""A launcher for the MCP server at a fixed place in the home folder.

The desktop app's Python lives inside the installed app, at a path that
changes with the system and with where the user put the app. An MCP client
that can only be given one command for every user (the OpenBot app catalog,
for example) needs a path that is the same everywhere:

    ~/.gigamail/bin/gigamail-server        macOS, Linux (a /bin/sh script)
    ~/.gigamail/bin/gigamail-server.cmd    Windows

The desktop backend writes it at every start, so after an update or a move
of the app it starts the server of the installation that is there now. It
sets GIGAMAIL_ROOT to the console's data folder, unless the caller already
set one, so server and console see the same accounts and approvals.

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
    return bin_dir() / (NAME + ".cmd" if windows else NAME)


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


def windows_script(python: str, root: str) -> str:
    def esc(v: str) -> str:
        return v.replace("%", "%%")
    return (
        "@echo off\r\n"
        "rem Written by the GigaMail desktop app at every start: do not edit.\r\n"
        "rem Starts the MCP server of the GigaMail installed on this computer.\r\n"
        f"if not defined GIGAMAIL_ROOT set \"GIGAMAIL_ROOT={esc(root)}\"\r\n"
        f"\"{esc(python)}\" -m gigamail.server %*\r\n"
    )


def desired(python: str | None = None, root: str | None = None,
            windows: bool | None = None) -> tuple[Path, str]:
    windows = (os.name == "nt") if windows is None else windows
    if python is None:
        python = sys.executable
    if root is None:
        from gigamail.core.data_paths import app_root
        root = str(app_root())
    text = windows_script(python, root) if windows else posix_script(python, root)
    return launcher_path(windows), text


def write_at_start() -> str:
    """Write the launcher when this is the desktop app's Python. Returns one
    line for the console's terminal. Raises on a file it cannot write: the
    caller logs it and goes on."""
    from gigamail.core.update_check import install_kind
    if install_kind() != "desktop":
        return "not written (not the desktop app)"
    path, text = desired()
    if path.exists():
        try:
            if path.read_text(encoding="utf-8") == text:
                return f"{path} (unchanged)"
        except (OSError, UnicodeDecodeError):
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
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
