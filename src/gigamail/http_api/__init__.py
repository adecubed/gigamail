# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""GigaMail Console API — backend HTTP sottile per la UI umana.

Stessi moduli core del server MCP, ZERO endpoint LLM/voce/bulk: nella
versione GigaMail l'intelligenza arriva dall'agente via MCP; questa API
serve solo la console (posta, calendario, identita, mask, audit).

Sicurezza:
- bind SOLO su 127.0.0.1
- se ADE_CONSOLE_TOKEN e' impostato, ogni richiesta deve presentare
  l'header X-ADE-Token con quel valore (Electron genera il token e lo
  inietta nelle finestre); senza variabile, nessun controllo (dev mode)
- porta: ADE_CONSOLE_PORT (default 8002 per compatibilita con la UI)
"""
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

# Letti all'import: i test fanno importlib.reload(http_api) per far
# rileggere il token dall'ambiente, e il middleware sta qui apposta.
CONSOLE_TOKEN = os.environ.get("ADE_CONSOLE_TOKEN", "")
PORT = int(os.environ.get("ADE_CONSOLE_PORT", "8002"))

app = FastAPI(title="GigaMail Console API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1", "http://localhost", "file://", "null"],
    allow_origin_regex=r"https?://(127\.0\.0\.1|localhost)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
    # the agent bar tells a lost Claude Code login from other errors by it
    expose_headers=["X-GigaMail-Error"],
)


@app.middleware("http")
async def _require_token(request: Request, call_next):
    if CONSOLE_TOKEN and request.method != "OPTIONS":
        if request.headers.get("X-ADE-Token") != CONSOLE_TOKEN:
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": "token mancante o non valido"}, status_code=401)
    return await call_next(request)


def code_stamp() -> str:
    """The sources' fingerprint (core.code_stamp), kept as a name on this
    module for the health route and for tests that replace it here."""
    from gigamail.core import code_stamp as _mod
    return _mod.code_stamp()


# What this process loaded. The console leaves the backend running when
# its window closes; without this, a backend started before an update
# kept serving the old code to the new console.
_LOADED_STAMP = code_stamp()


def _src_dir() -> str:
    """La cartella da cui gira il codice (quella che contiene gigamail/).
    La console la confronta con la sua: senza, una console avviata da
    sorgente riusava il backend dell'app installata, rimasto acceso."""
    import gigamail
    return str(Path(gigamail.__file__).resolve().parent.parent)


_SRC_DIR = _src_dir()


@app.get("/health")
# async: runs on the event loop, not in the thread pool that the mail
# endpoints share. With Graph answering slowly (seen live: 502s), the sync
# version waited behind them, the console's 1s check timed out, the console
# took the port for free and started a second backend that could not bind.
async def health():
    from gigamail import __version__
    return {"status": "ok", "service": "gigamail-console", "version": __version__,
            "pid": os.getpid(), "stale": code_stamp() != _LOADED_STAMP,
            "src": _SRC_DIR}


@app.get("/console/human")
async def console_human(request: Request):
    """Whether this backend knows the click secret of the console asking.
    A console that finds a backend left running by an earlier launch asks
    this and replaces it when the answer is no: an old backend cannot tell
    the new console's clicks apart, and every send would ask Windows Hello."""
    from .console_click import is_console_click
    return {"known": is_console_click(request.headers)}


# The server this process runs, once main() has made it: /console/stop
# asks it to finish.
_server = None


@app.post("/console/stop")
async def console_stop(request: Request):
    """The console is closing: this backend goes with it. Kept running, it
    held some 130 MB for nothing: every console start replaces it anyway,
    and what has to go on with the console closed is the watcher's job.

    Not killed: asked to finish. The server takes no new request, lets the
    ones in flight end (a send, an approval being completed), and the
    process exits when they and their threads are done. Only the console
    that started this backend can ask."""
    from .console_click import is_console_click
    if not is_console_click(request.headers):
        raise HTTPException(403, "only from the console")
    if _server is None:
        return {"stopping": False}
    errors.log().info("backend stopping: the console closed")
    # The guard starts nothing new from now; main() waits for what it is
    # doing before the process exits.
    rules.ask_watch_guard_to_stop()
    _server.should_exit = True
    return {"stopping": True}


# Un router per dominio: stessi path di prima, nessun prefisso.
from . import (  # noqa: E402 — dopo app, per l'ordine di lettura
    accounts,
    addresses,
    agent,
    approvals,
    calendar,
    files,
    google,
    mail,
    mask,
    notify,
    rules,
    spam,
    tasks,
    telemetry,
    zoom,
)

for _r in (accounts, addresses, mail, calendar, google, mask, agent, approvals, rules, notify, zoom, spam,
           files, tasks, telemetry):
    app.include_router(_r.router)

# A failed request says why, and is written to the log (errors.py).
from . import errors  # noqa: E402

errors.install(app)

# Nomi che restano raggiungibili dalla facciata (compatibilita').
from .accounts import IMAP_PROVIDERS, ImapAccountRequest  # noqa: E402,F401
from .common import _active_id, _who  # noqa: E402,F401


def main() -> None:
    import uvicorn

    from . import console_click
    # The console that starts this backend passes its click secret in the
    # environment and on stdin. The environment copy is dropped right away.
    da_env = console_click.read_from_env()
    da_stdin = console_click.read_from_stdin()
    console_click.set_secret(da_stdin or da_env)
    # One line in the console's terminal: when Approve or Send still ask
    # Windows Hello, this says why.
    try:
        hello = console_click.send_requires_hello()
    except Exception:
        hello = True
    print(f"[console] click secret: {'received' if console_click.has_secret() else 'NOT received'}"
          f" (env={'yes' if da_env else 'no'}, stdin={'yes' if da_stdin else 'no'});"
          f" Hello also for console clicks: {'on' if hello else 'off'}", flush=True)
    # The watcher is a separate process: after an update or a crash it is
    # gone, or running old code, while its rules are still active. A guard
    # brings it back, now and every minute, not a button someone has to
    # remember.
    from gigamail import __version__
    errors.log().info("backend started: gigamail %s, pid %s, port %s", __version__, os.getpid(), PORT)
    print(f"[console] log file: {errors.log_path()}", flush=True)
    from gigamail import completion
    completion.warm_up()
    # The anonymous daily ping, in a thread of its own (core/telemetry).
    from gigamail.core import telemetry as _telemetry
    # The console that started this backend shows a waiting notice itself:
    # no desktop notification until it had the time to open.
    _telemetry.start(notify_delay=120)
    from .rules import start_watch_guard
    start_watch_guard()
    # A user with Codex or the ChatGPT desktop app gets the server entry that
    # makes the GigaMail plugin work, whether the plugin is there already or
    # is installed later, without looking for the Connect button.
    try:
        from gigamail.core import codex_config
        print(f"[console] Codex: {codex_config.connect_at_start()}", flush=True)
    except Exception as e:
        print(f"[console] Codex: entry not written: {type(e).__name__}: {e}", flush=True)
    # ~/.gigamail/bin/gigamail-server: one command for MCP clients that cannot
    # be told where this installation is (core/home_launcher). Written when
    # the user asks (POST /agent/openbot/connect): here it is only kept
    # current. Never fatal.
    try:
        from gigamail.core import home_launcher
        print(f"[console] home launcher: {home_launcher.write_at_start()}", flush=True)
    except Exception as e:
        errors.log().warning("home launcher not written: %s: %s", type(e).__name__, e)
        print(f"[console] home launcher: not written: {type(e).__name__}: {e}", flush=True)
    global _server
    _server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning"))
    _server.run()
    # The requests in flight have ended. The guard's thread is a daemon one
    # and its sweep sends mail: wait for it, or the process would exit in
    # the middle of a send.
    from .rules import stop_watch_guard
    if not stop_watch_guard():
        errors.log().warning("backend exiting with the approvals sweep still running")
    errors.log().info("backend stopped")
