"""Hand a gigamail:// URL to the console.

The console writes where to reach it (console.json under the data folder:
the bridge's port and token while it runs, and how to start it). Two
callers: the CLI behind a toast button, and the approval gate when the
toast cannot carry buttons at all.
"""
import json
import os
import subprocess
import urllib.request

from gigamail.core.data_paths import app_root


def forward(url: str) -> bool:
    """The console, when it runs, opens the URL in one of its own windows;
    when it is not running but installed, it is started with the URL. False
    when neither is possible. Never raises."""
    try:
        with open(app_root() / "console.json", encoding="utf-8") as f:
            info = json.load(f) or {}
    except Exception:
        return False
    port, token = info.get("port"), info.get("token")
    if port and token:
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{int(port)}/open-url",
                data=json.dumps({"url": url}).encode("utf-8"),
                headers={"Content-Type": "application/json",
                         "X-GigaMail-Bridge": str(token)},
                method="POST")
            with urllib.request.urlopen(req, timeout=3) as r:
                if 200 <= r.status < 300:
                    return True
        except Exception:
            pass
    exe = info.get("exe")
    if exe and os.path.exists(exe):
        try:
            subprocess.Popen(
                [exe, *list(info.get("args") or []), f"--open-url={url}"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                **({"creationflags": 0x00000008} if os.name == "nt" else
                   {"start_new_session": True}))
            return True
        except Exception:
            return False
    return False
