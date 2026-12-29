"""The Windows notifications carry the GigaMail logo. Only the name was
registered, so Windows drew its generic icon next to it."""
import sys
import types
from pathlib import Path

import pytest

from gigamail.core import desktop_notify


@pytest.fixture()
def registry(monkeypatch, tmp_path):
    """The values written, on a pretend registry: the tests never touch the
    one of whoever runs them."""
    written = {}
    monkeypatch.setitem(sys.modules, "winreg", types.SimpleNamespace(
        HKEY_CURRENT_USER="HKCU", REG_SZ=1,
        CreateKey=lambda root, path: path,
        SetValueEx=lambda key, name, _r, _t, value: written.update({(key, name): value}),
        CloseKey=lambda key: None))
    shortcut = tmp_path / "GigaMail.lnk"
    shortcut.write_text("")      # already there: nothing is started
    monkeypatch.setattr(desktop_notify, "_win_shortcut_path", lambda: str(shortcut))
    return written


KEY = r"Software\Classes\AppUserModelId\GigaMail"


def test_the_name_is_registered_with_the_logo(registry):
    desktop_notify._win_register_aumid()
    assert registry[(KEY, "DisplayName")] == "GigaMail"
    icon = Path(registry[(KEY, "IconUri")])
    assert icon.is_absolute()
    assert icon.read_bytes().startswith(b"\x89PNG")


def test_the_logo_is_inside_the_package():
    """The wheel and the app carry src/gigamail whole, and nothing of docs/."""
    package = Path(desktop_notify.__file__).resolve().parent.parent
    assert package in desktop_notify._LOGO.parents


def test_without_the_file_the_name_is_registered_all_the_same(registry, monkeypatch, tmp_path):
    monkeypatch.setattr(desktop_notify, "_LOGO", tmp_path / "missing.png")
    desktop_notify._win_register_aumid()
    assert registry == {(KEY, "DisplayName"): "GigaMail"}
