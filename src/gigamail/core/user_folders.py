"""Where the user's Desktop, Documents and the like really are.

OneDrive's backup moves them on Windows (C:\\Users\\x\\Desktop becomes
C:\\Users\\x\\OneDrive\\Desktop). An agent told "on the desktop" writes the
usual path, which is then missing, or a leftover the user never sees.
"""
import os
import uuid
from typing import Dict, Optional

from . import attachments

# The usual name under the user's folder, and the known folder's id.
_FOLDERS = {
    "Desktop": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641",
    "Documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7",
    "Downloads": "374DE290-123F-4565-9164-39C4925E467B",
    "Pictures": "33E28130-4E1E-4676-835A-98395C3BC3BB",
    "Music": "4BD8D571-6D19-48D3-BE97-422220080E43",
    "Videos": "18989B1D-99B5-455B-841C-AB7C74E4DDFC",
}


def _known_folder(folder_id: str) -> Optional[str]:
    """Where Windows says this folder is; None when it does not say."""
    import ctypes
    out = ctypes.c_wchar_p()
    guid = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(folder_id).bytes_le)
    ask = ctypes.windll.shell32.SHGetKnownFolderPath
    ask.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p,
                    ctypes.POINTER(ctypes.c_wchar_p)]
    ask.restype = ctypes.c_long
    free = ctypes.windll.ole32.CoTaskMemFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = None
    try:
        return out.value if ask(guid, 0, None, ctypes.byref(out)) == 0 else None
    finally:
        free(out)


def locations() -> Dict[str, str]:
    """{usual name: real path}; empty where the folders are not moved."""
    if os.name != "nt":
        return {}
    found = {}
    for name, folder_id in _FOLDERS.items():
        try:
            path = _known_folder(folder_id)
        except (OSError, AttributeError):
            path = None
        if path:
            found[name] = path
    return found


def real_path(path: str) -> str:
    """`path`, or the same place inside the folder the user really sees when
    it starts from a usual one that Windows moved: <home>\\Desktop\\x becomes
    <home>\\OneDrive\\Desktop\\x, also when the old folder was left behind.
    A folder x that exists only in the old one is the one that was meant.
    The folder is recognised by its usual name or by its own (Documenti)."""
    if attachments.is_network_path(path) or not os.path.isabs(path):
        return path
    home = os.path.normpath(os.path.expanduser("~"))
    norm = os.path.normpath(path)
    prefix = os.path.normcase(home).rstrip(os.sep) + os.sep
    if not os.path.normcase(norm).startswith(prefix):
        return path
    first, _, rest = norm[len(prefix):].partition(os.sep)
    for name, real in locations().items():
        if first.lower() in (name.lower(), os.path.basename(os.path.normpath(real)).lower()):
            moved = os.path.join(real, rest) if rest else real
            if (rest and not attachments.is_network_path(moved)
                    and os.path.isdir(norm) and not os.path.exists(moved)):
                return path
            return moved
    return path
