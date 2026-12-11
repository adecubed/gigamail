# GigaMail — ping server
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""The server behind https://ping.gigamail.ai.

GigaMail sends, once a day per install, {"id", "version", "os"}
(src/gigamail/core/telemetry.py). This server counts them and may answer
with a message or a short survey, shown to that install once; survey
answers come back to /answers with the same id. Nothing else is stored:
no IP address is kept next to an id (the rate limit holds addresses in
memory for a minute only).

The admin pages (/admin, behind ADMIN_TOKEN) show daily actives, new
installs, versions and systems, and let the maintainer write notices and
read the answers.
"""
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import threading
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Optional

from db import Database
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

UUID4_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
NOTICE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
OSES = ("windows", "macos", "linux")
MAX_BODY = 4 * 1024
MAX_ANSWERS = 8 * 1024
RATE = 30                   # requests per IP per minute
COOKIE = "gm_admin"

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
db = Database()


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


# --- rate limit (memory only, a minute at most) ----------------------------

_hits: Dict[str, list] = {}
_hits_lock = threading.Lock()


def limited(request: Request) -> bool:
    ip = (request.headers.get("x-forwarded-for", "").split(",")[0].strip()
          or (request.client.host if request.client else ""))
    minute = int(time.time() // 60)
    with _hits_lock:
        for key in [k for k, v in _hits.items() if v[0] != minute]:
            del _hits[key]
        entry = _hits.setdefault(ip, [minute, 0])
        entry[1] += 1
        return entry[1] > RATE


async def read_json(request: Request, cap: int) -> Optional[Any]:
    body = await request.body()
    if len(body) > cap:
        return None
    try:
        return json.loads(body.decode("utf-8"))
    except Exception:
        return None


# --- what GigaMail calls -----------------------------------------------------

@app.get("/health")
def health():
    return {"ok": True}


@app.post("/ping")
async def ping(request: Request):
    if limited(request):
        return Response(status_code=429)
    data = await read_json(request, MAX_BODY)
    if not isinstance(data, dict):
        return Response(status_code=400)
    iid, version, osname = data.get("id"), data.get("version"), data.get("os")
    if not (isinstance(iid, str) and UUID4_RE.match(iid)
            and isinstance(version, str) and VERSION_RE.match(version)
            and osname in OSES):
        return Response(status_code=400)
    day, stamp = today(), now_iso()
    with db.tx() as cur:
        cur.execute("INSERT INTO installs (id, first_seen, last_seen, version, os)"
                    " VALUES (?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET"
                    " last_seen = excluded.last_seen, version = excluded.version, os = excluded.os",
                    (iid, stamp, stamp, version, osname))
        cur.execute("INSERT INTO pings (day, id, version, os) VALUES (?, ?, ?, ?)"
                    " ON CONFLICT (day, id) DO NOTHING", (day, iid, version, osname))
        notice = cur.execute(
            "SELECT id, payload FROM notices WHERE active = 1"
            " AND (target_version IS NULL OR target_version = ?)"
            " AND (target_os IS NULL OR target_os = ?)"
            " AND id NOT IN (SELECT notice_id FROM deliveries WHERE install_id = ?)"
            " ORDER BY created_at LIMIT 1", (version, osname, iid)).fetchone()
        if not notice:
            return Response(status_code=204)
        cur.execute("INSERT INTO deliveries (notice_id, install_id, delivered_at) VALUES (?, ?, ?)"
                    " ON CONFLICT (notice_id, install_id) DO NOTHING", (notice[0], iid, stamp))
    payload = json.loads(notice[1])
    payload["id"] = notice[0]
    return JSONResponse({"notice": payload})


def clean_answers(answers: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(answers, dict) or not answers or len(answers) > 10:
        return None
    out: Dict[str, Any] = {}
    for key, value in answers.items():
        if not isinstance(key, str) or not NOTICE_ID_RE.match(key):
            return None
        if isinstance(value, str):
            out[key] = value[:500]
        elif isinstance(value, list) and all(isinstance(v, str) for v in value):
            out[key] = [v[:120] for v in value[:10]]
        else:
            return None
    return out


@app.post("/answers")
async def answers(request: Request):
    if limited(request):
        return Response(status_code=429)
    data = await read_json(request, MAX_ANSWERS)
    if not isinstance(data, dict):
        return Response(status_code=400)
    iid, nid = data.get("id"), data.get("notice")
    cleaned = clean_answers(data.get("answers"))
    if not (isinstance(iid, str) and UUID4_RE.match(iid)
            and isinstance(nid, str) and NOTICE_ID_RE.match(nid) and cleaned):
        return Response(status_code=400)
    with db.tx() as cur:
        delivered = cur.execute(
            "SELECT 1 FROM deliveries d JOIN notices n ON n.id = d.notice_id"
            " WHERE d.notice_id = ? AND d.install_id = ? AND n.kind = 'survey'",
            (nid, iid)).fetchone()
        if not delivered:
            return Response(status_code=404)
        if cur.execute("SELECT 1 FROM answers WHERE notice_id = ? AND install_id = ?",
                       (nid, iid)).fetchone():
            return Response(status_code=204)      # one answer per install
        cur.execute("INSERT INTO answers (notice_id, install_id, answers, created_at)"
                    " VALUES (?, ?, ?, ?) ON CONFLICT (notice_id, install_id) DO NOTHING",
                    (nid, iid, json.dumps(cleaned), now_iso()))
    return Response(status_code=204)


# --- notices ----------------------------------------------------------------

def check_notice(payload: Any) -> str:
    """"" when the notice can be sent, else what is wrong (GigaMail
    cleans it again on arrival; this catches mistakes before they go out)."""
    if not isinstance(payload, dict):
        return "not a JSON object"
    kind = payload.get("kind")
    if kind not in ("message", "survey"):
        return 'kind must be "message" or "survey"'
    if not payload.get("title"):
        return "title is missing"
    if kind == "message":
        if not payload.get("text"):
            return "text is missing"
        link = payload.get("link")
        if link and not (isinstance(link, str) and link.startswith("https://")):
            return "link must start with https://"
        return ""
    questions = payload.get("questions")
    if not isinstance(questions, list) or not 1 <= len(questions) <= 5:
        return "a survey has 1 to 5 questions"
    for q in questions:
        if not isinstance(q, dict) or not NOTICE_ID_RE.match(str(q.get("id", ""))):
            return "each question needs an id (letters, digits, - or _)"
        if q.get("type") not in ("choice", "multi", "text"):
            return 'question type must be "choice", "multi" or "text"'
        if not q.get("label"):
            return f'question {q.get("id")}: label is missing'
        if q["type"] != "text" and (not isinstance(q.get("options"), list) or len(q["options"]) < 2):
            return f'question {q.get("id")}: at least two options'
    return ""


# --- admin ------------------------------------------------------------------

def admin_token() -> str:
    return os.environ.get("ADMIN_TOKEN", "")


def session_value() -> str:
    return hmac.new(admin_token().encode(), b"gigamail-ping-admin", hashlib.sha256).hexdigest()


def is_admin(request: Request) -> bool:
    token = admin_token()
    return bool(token) and hmac.compare_digest(request.cookies.get(COOKIE, ""), session_value())


def page(title: str, body: str) -> HTMLResponse:
    return HTMLResponse(
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<meta name='robots' content='noindex'>"
        f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body>"
        "<nav><b>GigaMail ping</b> <a href='/admin'>Numbers</a> <a href='/admin/notices'>Notices</a>"
        " <form method='post' action='/admin/logout' class='inline'><button>Log out</button></form></nav>"
        f"<main>{body}</main></body></html>",
        headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'",
                 "X-Frame-Options": "DENY", "Cache-Control": "no-store"})


CSS = """
body{font-family:system-ui,sans-serif;margin:0;color:#1f2430;background:#f6f8fb}
nav{display:flex;gap:16px;align-items:center;padding:12px 20px;background:#fff;border-bottom:1px solid #e3e7ee}
nav a{color:#c2185b;text-decoration:none} main{max-width:980px;margin:20px auto;padding:0 20px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.card{background:#fff;border:1px solid #e3e7ee;border-radius:10px;padding:14px}
.card b{display:block;font-size:26px} table{border-collapse:collapse;width:100%;background:#fff}
td,th{border-bottom:1px solid #eef1f5;padding:6px 8px;text-align:left;font-size:14px}
textarea{width:100%;height:300px;font-family:ui-monospace,monospace;font-size:13px}
.inline{display:inline;margin-left:auto} button{cursor:pointer} .err{color:#b00020}
svg{background:#fff;border:1px solid #e3e7ee;border-radius:10px} h2{margin-top:28px}
"""


@app.get("/admin/login")
def login_form(error: str = ""):
    msg = "<p class='err'>Wrong token.</p>" if error else ""
    return HTMLResponse(
        f"<!DOCTYPE html><meta charset='utf-8'><meta name='robots' content='noindex'><style>{CSS}</style>"
        "<main><h1>GigaMail ping</h1>" + msg +
        "<form method='post' action='/admin/login'><input type='password' name='token' "
        "placeholder='Admin token' autofocus> <button>Log in</button></form></main>",
        headers={"Cache-Control": "no-store"})


@app.post("/admin/login")
def login(token: str = Form("")):
    if not admin_token() or not hmac.compare_digest(token, admin_token()):
        time.sleep(1)
        return RedirectResponse("/admin/login?error=1", status_code=303)
    resp = RedirectResponse("/admin", status_code=303)
    resp.set_cookie(COOKIE, session_value(), httponly=True, secure=True, samesite="strict",
                    max_age=30 * 86400)
    return resp


@app.post("/admin/logout")
def logout():
    resp = RedirectResponse("/admin/login", status_code=303)
    resp.delete_cookie(COOKIE)
    return resp


def bar_chart(rows, width=940, height=180) -> str:
    """Daily actives as bars, oldest on the left."""
    if not rows:
        return "<p>No pings yet.</p>"
    top = max(n for _, n in rows) or 1
    bw = width / len(rows)
    bars = []
    for i, (day, n) in enumerate(rows):
        h = (height - 30) * n / top
        x = i * bw
        bars.append(f"<rect x='{x + 2:.1f}' y='{height - 20 - h:.1f}' width='{max(bw - 4, 1):.1f}' "
                    f"height='{h:.1f}' fill='#e0457b'><title>{day}: {n}</title></rect>")
        if n:
            bars.append(f"<text x='{x + bw / 2:.1f}' y='{height - 24 - h:.1f}' font-size='10' "
                        f"text-anchor='middle'>{n}</text>")
    first, last = rows[0][0], rows[-1][0]
    return (f"<svg viewBox='0 0 {width} {height}' width='100%'>{''.join(bars)}"
            f"<text x='2' y='{height - 4}' font-size='11'>{first}</text>"
            f"<text x='{width - 2}' y='{height - 4}' font-size='11' text-anchor='end'>{last}</text></svg>")


@app.get("/admin")
def numbers(request: Request):
    if not is_admin(request):
        return RedirectResponse("/admin/login", status_code=303)
    t = date.fromisoformat(today())
    days = [(t - timedelta(days=i)).isoformat() for i in range(29, -1, -1)]
    with db.tx() as cur:
        per_day = dict(cur.execute(
            "SELECT day, COUNT(*) FROM pings WHERE day >= ? GROUP BY day", (days[0],)).fetchall())
        new_per_day = dict(cur.execute(
            "SELECT substr(first_seen, 1, 10) AS d, COUNT(*) FROM installs"
            " WHERE first_seen >= ? GROUP BY d", (days[0],)).fetchall())
        active7 = cur.execute("SELECT COUNT(DISTINCT id) FROM pings WHERE day >= ?",
                              (days[-7],)).fetchone()[0]
        active30 = cur.execute("SELECT COUNT(DISTINCT id) FROM pings WHERE day >= ?",
                               (days[0],)).fetchone()[0]
        total = cur.execute("SELECT COUNT(*) FROM installs").fetchone()[0]
        versions = cur.execute(
            "SELECT version, COUNT(*) FROM installs WHERE last_seen >= ? GROUP BY version"
            " ORDER BY COUNT(*) DESC", (days[-7],)).fetchall()
        oses = cur.execute(
            "SELECT os, COUNT(*) FROM installs WHERE last_seen >= ? GROUP BY os"
            " ORDER BY COUNT(*) DESC", (days[-7],)).fetchall()
        returning = cur.execute(
            "SELECT COUNT(*) FROM installs WHERE last_seen >= ? AND substr(first_seen,1,10) < substr(last_seen,1,10)",
            (days[-7],)).fetchone()[0]
    cards = "".join(f"<div class='card'>{label}<b>{value}</b></div>" for label, value in [
        ("Active today", per_day.get(days[-1], 0)), ("Active, last 7 days", active7),
        ("Active, last 30 days", active30), ("Came back on another day (7 days)", returning),
        ("Installs ever seen", total)])
    table = "".join(
        f"<tr><td>{d}</td><td>{per_day.get(d, 0)}</td><td>{new_per_day.get(d, 0)}</td></tr>"
        for d in reversed(days))
    def small(rows):
        return "".join(f"<tr><td>{html.escape(str(k))}</td><td>{n}</td></tr>" for k, n in rows) or \
            "<tr><td colspan=2>—</td></tr>"
    body = (f"<h1>Numbers</h1><div class='cards'>{cards}</div>"
            f"<h2>Active installs per day (UTC)</h2>{bar_chart([(d, per_day.get(d, 0)) for d in days])}"
            "<h2>Last 7 days by version and system</h2><div class='cards'>"
            f"<table><tr><th>Version</th><th>Installs</th></tr>{small(versions)}</table>"
            f"<table><tr><th>System</th><th>Installs</th></tr>{small(oses)}</table></div>"
            f"<h2>Day by day</h2><table><tr><th>Day</th><th>Active</th><th>New</th></tr>{table}</table>")
    return page("Numbers", body)


TEMPLATE_MESSAGE = {"kind": "message",
                    "title": {"en": "A word from GigaMail", "it": "Due parole da GigaMail"},
                    "text": {"en": "Text in English.", "it": "Testo in italiano."},
                    "link": "https://gigamail.ai"}
TEMPLATE_SURVEY = {"kind": "survey",
                   "title": {"en": "One question", "it": "Una domanda"},
                   "intro": {"en": "Two seconds, and it helps a lot.", "it": "Due secondi, e ci aiuta molto."},
                   "questions": [
                       {"id": "approve", "type": "choice",
                        "label": {"en": "How do you approve a mail?", "it": "Come approvi una mail?"},
                        "options": [{"id": "console", "label": {"en": "In the console", "it": "Nella console"}},
                                    {"id": "terminal", "label": {"en": "From Claude/Codex (terminal)", "it": "Da Claude/Codex (terminale)"}},
                                    {"id": "telegram", "label": "Telegram"},
                                    {"id": "none", "label": {"en": "I don't send mail with it", "it": "Non mando mail con GigaMail"}}]},
                       {"id": "missing", "type": "text",
                        "label": {"en": "What is missing?", "it": "Cosa manca?"}}]}


@app.get("/admin/notices")
def notices(request: Request, error: str = "", draft: str = ""):
    if not is_admin(request):
        return RedirectResponse("/admin/login", status_code=303)
    with db.tx() as cur:
        rows = cur.execute(
            "SELECT n.id, n.kind, n.target_version, n.target_os, n.active, n.created_at, n.payload,"
            " (SELECT COUNT(*) FROM deliveries d WHERE d.notice_id = n.id),"
            " (SELECT COUNT(*) FROM answers a WHERE a.notice_id = n.id)"
            " FROM notices n ORDER BY n.created_at DESC").fetchall()
    items = ""
    for nid, kind, tv, tos, active, _created, payload, delivered, answered in rows:
        title = json.loads(payload).get("title")
        title = title.get("en") or title.get("it") if isinstance(title, dict) else title
        toggle = "Stop" if active else "Start"
        items += (f"<tr><td>{html.escape(nid)}</td><td>{kind}</td><td>{html.escape(str(title))}</td>"
                  f"<td>{html.escape(tv or 'all')} / {html.escape(tos or 'all')}</td>"
                  f"<td>{'on' if active else 'off'}</td><td>{delivered}</td><td>{answered}</td>"
                  f"<td><form method='post' action='/admin/notices/{html.escape(nid)}/toggle'>"
                  f"<button>{toggle}</button></form> <a href='/admin/notices/{html.escape(nid)}'>Answers</a></td></tr>")
    err = f"<p class='err'>{html.escape(error)}</p>" if error else ""
    text = draft or json.dumps(TEMPLATE_SURVEY, ensure_ascii=False, indent=2)
    body = ("<h1>Notices</h1><p>A notice goes to each install once, at its next daily ping, while it is "
            "on. It is shown in GigaMail as plain text; a link opens only if the person clicks it.</p>"
            "<table><tr><th>Id</th><th>Kind</th><th>Title</th><th>For</th><th>State</th>"
            f"<th>Delivered</th><th>Answers</th><th></th></tr>{items or '<tr><td colspan=8>None yet.</td></tr>'}</table>"
            f"<h2>New notice</h2>{err}<form method='post' action='/admin/notices'>"
            f"<textarea name='payload'>{html.escape(text)}</textarea>"
            "<p>For version <input name='target_version' placeholder='all, or 0.6.10'> "
            "system <select name='target_os'><option value=''>all</option><option>windows</option>"
            "<option>macos</option><option>linux</option></select> "
            "<label><input type='checkbox' name='active' value='1'> on now</label> "
            "<button>Save</button></p></form>"
            "<details><summary>Message template</summary><pre>"
            f"{html.escape(json.dumps(TEMPLATE_MESSAGE, ensure_ascii=False, indent=2))}</pre></details>")
    return page("Notices", body)


@app.post("/admin/notices")
def create_notice(request: Request, payload: str = Form(""), target_version: str = Form(""),
                  target_os: str = Form(""), active: str = Form("")):
    if not is_admin(request):
        return RedirectResponse("/admin/login", status_code=303)
    try:
        data = json.loads(payload)
    except Exception:
        data = None
    problem = check_notice(data)
    target_version = target_version.strip() or None
    target_os = target_os.strip() or None
    if not problem and target_version and not VERSION_RE.match(target_version):
        problem = "version must look like 0.6.10"
    if not problem and target_os and target_os not in OSES:
        problem = "unknown system"
    if problem:
        from urllib.parse import urlencode
        return RedirectResponse("/admin/notices?" + urlencode({"error": problem, "draft": payload}),
                                status_code=303)
    data.pop("id", None)
    nid = f"{date.today().strftime('%Y%m%d')}-{secrets.token_hex(3)}"
    with db.tx() as cur:
        cur.execute("INSERT INTO notices (id, kind, payload, target_version, target_os, active, created_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (nid, data["kind"], json.dumps(data, ensure_ascii=False), target_version,
                     target_os, 1 if active else 0, now_iso()))
    return RedirectResponse("/admin/notices", status_code=303)


@app.post("/admin/notices/{nid}/toggle")
def toggle_notice(request: Request, nid: str):
    if not is_admin(request):
        return RedirectResponse("/admin/login", status_code=303)
    with db.tx() as cur:
        cur.execute("UPDATE notices SET active = 1 - active WHERE id = ?", (nid,))
    return RedirectResponse("/admin/notices", status_code=303)


@app.get("/admin/notices/{nid}")
def notice_answers(request: Request, nid: str):
    if not is_admin(request):
        return RedirectResponse("/admin/login", status_code=303)
    with db.tx() as cur:
        row = cur.execute("SELECT payload FROM notices WHERE id = ?", (nid,)).fetchone()
        if not row:
            return Response(status_code=404)
        delivered = cur.execute("SELECT COUNT(*) FROM deliveries WHERE notice_id = ?",
                                (nid,)).fetchone()[0]
        rows = cur.execute("SELECT answers, created_at FROM answers WHERE notice_id = ?"
                           " ORDER BY created_at DESC", (nid,)).fetchall()
    notice = json.loads(row[0])
    parsed = [json.loads(a) for a, _ in rows]
    out = (f"<h1>{html.escape(nid)}</h1><p>Delivered to {delivered} installs, "
           f"answered by {len(rows)}.</p>")
    for q in notice.get("questions") or []:
        label = q.get("label")
        label = label.get("en") or label.get("it") if isinstance(label, dict) else label
        out += f"<h2>{html.escape(str(label))}</h2>"
        if q.get("type") == "text":
            texts = [a[q["id"]] for a in parsed if a.get(q["id"])]
            out += "<table>" + "".join(f"<tr><td>{html.escape(t)}</td></tr>" for t in texts) + \
                "</table>" if texts else "<p>—</p>"
            continue
        counts: Dict[str, int] = {}
        for a in parsed:
            value = a.get(q["id"])
            for v in (value if isinstance(value, list) else [value] if value else []):
                counts[v] = counts.get(v, 0) + 1
        opts = []
        for o in q.get("options") or []:
            oid = o.get("id") if isinstance(o, dict) else o
            ol = o.get("label") if isinstance(o, dict) else o
            ol = ol.get("en") or ol.get("it") if isinstance(ol, dict) else ol
            opts.append((oid, ol))
        out += "<table>" + "".join(
            f"<tr><td>{html.escape(str(ol))}</td><td>{counts.get(oid, 0)}</td></tr>"
            for oid, ol in opts) + "</table>"
    return page(nid, out)


def new_id() -> str:     # used by tests and by hand
    return str(uuid.uuid4())
