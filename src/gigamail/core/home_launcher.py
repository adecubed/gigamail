"""A launcher for the MCP server at a fixed place in the home folder.

The desktop app's Python lives inside the installed app, at a path that
changes with the system and with where the user put the app. An MCP client
that can only be given one command for every user (the OpenBot app catalog,
for example) needs a path that is the same everywhere:

    ~/.gigamail/bin/gigamail-server        macOS, Linux (a /bin/sh script)
    ~/.gigamail/bin/gigamail-server.exe    Windows

It is written when the user asks for it: Connect, under OpenBot in the
console's settings. Nobody else gets a new program in the home folder,
which is where a security product looks hardest at one. Once it is there,
the desktop backend rewrites it at every start, so after an update or a
move of the app it starts the server of the installation that is there now.

On every system the launcher sets GIGAMAIL_ROOT to the console's data
folder, unless the caller already set one, so server and console see the
same accounts and approvals.

macOS, Linux: a /bin/sh script.

Windows: a client given ~/.gigamail/bin/gigamail-server, with no extension,
finds only an .exe there: libuv and CreateProcess add .com or .exe to a
path, never .cmd. So the launcher is the app's own gigamail-server.exe
(Scripts\\ next to the bundled Python) with its shebang set to that Python's
full path and, in front of its __main__.py, the lines that set
GIGAMAIL_ROOT.

Nothing else uses this file: Claude, Codex, the console and the CLI keep
starting the server as before. A pip installation does not write it, so a
development venv never takes it over from the desktop app.
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
import zipfile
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


def _root_preamble(root: str) -> str:
    """What the /bin/sh script does on the other systems, for __main__.py."""
    return (
        "import os\n"
        "if not os.environ.get('GIGAMAIL_ROOT', '').strip():\n"
        f"    os.environ['GIGAMAIL_ROOT'] = {root!r}\n"
    )


def windows_exe(launcher: bytes, python: str, root: str) -> bytes:
    """A distlib launcher with its shebang set to `python`, quoted, and a
    __main__.py that first sets GIGAMAIL_ROOT to `root` when the caller set
    none. Raises ValueError when `launcher` is not one (shebang, then the
    zipped script). The same input gives the same bytes."""
    zip_at = launcher.rfind(b"\nPK\x03\x04")
    bang = launcher.rfind(b"#!", 0, zip_at) if zip_at >= 0 else -1
    if bang < 0 or b"\n" in launcher[bang:zip_at]:
        raise ValueError("not a distlib launcher")
    try:
        with zipfile.ZipFile(io.BytesIO(launcher[zip_at + 1:])) as archive:
            main = archive.read("__main__.py").decode("utf-8")
    except (zipfile.BadZipFile, KeyError, UnicodeDecodeError) as e:
        raise ValueError("not a distlib launcher") from e
    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, "w") as archive:
        # A ZipInfo made by name has a fixed date: no clock in the bytes.
        archive.writestr(zipfile.ZipInfo("__main__.py"), _root_preamble(root) + main)
    return launcher[:bang] + b'#!"' + python.encode("utf-8") + b'"\n' + zipped.getvalue()


def _windows_source(python: str) -> Path:
    return Path(python).parent / "Scripts" / (NAME + ".exe")


def desired(python: str | None = None, root: str | None = None,
            windows: bool | None = None) -> tuple[Path, bytes]:
    windows = (os.name == "nt") if windows is None else windows
    if python is None:
        python = sys.executable
    if root is None:
        from gigamail.core.data_paths import app_root
        root = str(app_root())
    if windows:
        content = windows_exe(_windows_source(python).read_bytes(), python, root)
    else:
        content = posix_script(python, root).encode("utf-8")
    return launcher_path(windows), content


def _is_desktop() -> bool:
    from gigamail.core.update_check import install_kind
    return install_kind() == "desktop"


def _write(path: Path, content: bytes) -> None:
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


def status() -> dict:
    """For the OpenBot line in the console. `available`: this is the desktop
    app, the only installation that writes a launcher. `connected`: the
    launcher is there and starts this installation on this data folder.
    `command`: what the user gives to the client."""
    path = launcher_path()
    out = {"available": _is_desktop(), "command": f"~/.gigamail/bin/{NAME}",
           "path": str(path), "present": path.exists(), "connected": False, "error": ""}
    if out["available"] and out["present"]:
        try:
            out["connected"] = path.read_bytes() == desired()[1]
        except (OSError, ValueError) as e:
            out["error"] = f"{type(e).__name__}: {e}"
    return out


def connect() -> dict:
    """Write the launcher: the user asked for it in the console. Raises
    RuntimeError outside the desktop app, OSError or ValueError on a file it
    cannot read or write."""
    if not _is_desktop():
        raise RuntimeError("only the desktop app writes the launcher")
    _write(*desired())
    return status()


def write_at_start() -> str:
    """Keep a launcher the user once asked for pointing at this installation
    and its data folder. Never the first to write it. Returns one line for
    the console's terminal. Raises on a file it cannot read or write: the
    caller logs it and goes on."""
    if not _is_desktop():
        return "not written (not the desktop app)"
    if not launcher_path().exists():
        return "not written (nobody asked for it: Connect, under OpenBot in the settings)"
    path, content = desired()
    try:
        if path.read_bytes() == content:
            return f"{path} (unchanged)"
    except OSError:
        pass
    _write(path, content)
    return f"{path} (written)"
