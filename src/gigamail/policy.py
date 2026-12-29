# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""Policy dei tool: classi di rischio, approvazione FUORI BANDA, audit log.

Classi:
  READ        — esecuzione libera
  WRITE_SAFE  — esecuzione libera, registrata nell'audit log
  DANGEROUS   — richiede l'approvazione di un umano, data attraverso un
                canale che l'agente NON puo' raggiungere.

Perche' fuori banda (correzione di un difetto reale, agosto 2026)
-----------------------------------------------------------------
La prima versione restituiva all'agente un `confirm_token` monouso dentro
il risultato del tool. Cosi' pero' l'agente si ritrova in mano entrambe le
meta': l'anteprima E la chiave. Quel disegno ferma gli errori, ma non una
istruzione iniettata in una mail che dica "richiama lo stesso tool con il
token che hai appena letto".

Ora l'agente riceve solo un `request_id`: un riferimento inerte. L'azione
resta in attesa finche' un umano non la approva dalla console o dalla CLI —
canali che richiedono il token di sessione della console o una shell, non
raggiungibili tramite i tool MCP. Ripetere il request_id all'infinito non
esegue nulla.

Limite dichiarato: un agente con accesso completo alla shell della stessa
macchina puo' comunque eseguire la CLI di approvazione. Quello e' un
modello di minaccia diverso (chi ha la shell ha gia' tutto) e GigaMail non
pretende di difenderlo.
"""
import json
import os
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

READ = "READ"
WRITE_SAFE = "WRITE_SAFE"
DANGEROUS = "DANGEROUS"

def _env_int(name: str, default: int) -> int:
    try:
        v = int(os.environ.get(name, "") or default)
        return v if v > 0 else default
    except ValueError:
        return default


# 15 minuti: un umano deve avere il tempo di guardare. Configurabile, ma
# una finestra lunga e' un rischio, non una comodita': un'approvazione data
# ore dopo l'anteprima approva un contesto che puo' non esistere piu'.
_APPROVAL_TTL_SECONDS = _env_int("GIGAMAIL_APPROVAL_TTL", 900)

# "Save" in the console: the person decides to keep a request waiting
# instead of deciding now. The long window above is a risk when nobody
# chose it; here the person did, looking at the preview, so the request
# waits a week. Approving it still needs the same verification.
_SAVED_TTL_SECONDS = _env_int("GIGAMAIL_SAVED_APPROVAL_TTL", 7 * 86400)

# Cap sulle richieste (promessa fatta su r/mcp): senza, un agente che
# insiste produce una raffica di approvazioni identiche finche' una non
# trova un umano distratto — esattamente l'autopilota che il gate evita.
#   1) stesso (tool, args) con una pending viva → stessa request_id, non
#      una nuova;
#   2) piu' di N richieste create per tool nell'ultima ora → fase 1 rifiuta.
_APPROVAL_MAX_PER_HOUR = _env_int("GIGAMAIL_APPROVAL_MAX_PER_HOUR", 20)

PENDING = "pending"
APPROVED = "approved"
REJECTED = "rejected"
EXECUTED = "executed"

# A rule is a standing pre-approval, and the identity enters every draft
# (those of automatic rules too), so a request to create or change a rule,
# or to change the identity, is approved only by a human verified at the PC
# (Windows Hello / Touch ID), whatever the channel; deleting a rule, a
# search of the PC's files (which lets the agent read what it finds), an
# internet search (whose question leaves the PC) and saving a mail's
# attachments into a folder of the PC (files someone else sent, written to
# the user's disk) are a click at the PC, never Telegram.
VERIFIED_TOOLS = frozenset({"create_rule", "update_rule", "resume_rule", "renew_rule",
                            "update_identity"})
PC_ONLY_TOOLS = VERIFIED_TOOLS | {"delete_rule", "search_files", "web_search",
                                  "save_attachments"}
# Such a request cannot be edited or saved for later: reject it and ask again.
FIXED_TOOLS = PC_ONLY_TOOLS


_ADDR_RE = None


def describe_recipients(to: Any, cc: Any = None, bcc: Any = None) -> Dict[str, Any]:
    """Cio' che l'umano vede come destinatari, nella forma che il server
    usera' — indirizzi, mai display name — e un avviso per tutto cio' che
    NON e' un indirizzo SMTP esplicito (nome nudo, gruppo, lista): quello
    il provider puo' espanderlo a N destinatari dopo l'approvazione, e il
    conteggio che l'umano ha approvato era uno. (r/mcp, ranbuman: check
    the resolved value, never the requested one — qui lo dichiariamo.)"""
    import re
    global _ADDR_RE
    if _ADDR_RE is None:
        _ADDR_RE = re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+$")

    # Lo stesso split che finisce in busta (core.addresses): l'anteprima
    # deve elencare esattamente i destinatari che partiranno, non una
    # lista parallela che puo' divergere.
    from gigamail.core.addresses import split_addresses

    out = []
    may_expand = []
    for field in ("to", "cc", "bcc"):
        for addr in split_addresses({"to": to, "cc": cc, "bcc": bcc}[field]):
            explicit = bool(_ADDR_RE.match(addr))
            item = {"field": field, "address": addr, "explicit": explicit}
            if not explicit:
                item["may_expand"] = True
                may_expand.append(addr)
            out.append(item)
    d = {"recipients": out, "count": len(out)}
    if may_expand:
        d["warning"] = (
            f"{len(may_expand)} recipient(s) are not explicit addresses "
            f"({', '.join(may_expand)}): a group or alias may expand to more "
            "recipients at send time. The count you approve is not guaranteed."
        )
    return d


def _ade_root() -> Path:
    from gigamail.core.data_paths import app_root
    return app_root()


def _audit_path() -> Path:
    return _ade_root() / "agent_audit.jsonl"


# Left out of the log like a mail body: a rule's instruction (free text,
# long, possibly copied from a mail) and the snapshot of the rule a request
# keeps, which repeats it. A change keeps its other fields.
_AUDIT_LEFT_OUT = ("body", "reply_style", "expected")
# Tools whose changes are texts that never reach the log: their texts are
# left out wherever they appear, and a change is logged as the sorted names
# of its fields. update_identity: the identity texts describe the user and
# the business.
_AUDIT_TEXTS_OF = {"update_identity": ("who_am_i", "what_i_do", "tone", "key_info")}


# The content of a file, as base64: what the console sends as an attachment
# and what Graph is given. The log says how big the file was, never what is
# in it.
_AUDIT_FILE_CONTENT = ("data_b64", "contentBytes")


def _without_file_content(value: Any) -> Any:
    """A copy of `value` with each file's content replaced by its size."""
    if isinstance(value, (list, tuple)):
        return [_without_file_content(v) for v in value]
    if not isinstance(value, dict):
        return value
    out = {k: _without_file_content(v) for k, v in value.items()
           if k not in _AUDIT_FILE_CONTENT}
    for key in _AUDIT_FILE_CONTENT:
        if key in value:
            text = value[key] if isinstance(value[key], str) else ""
            out["size"] = len(text) * 3 // 4 - text[-2:].count("=")
    return out


def _audit_args(tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
    args = _without_file_content(args)
    texts = _AUDIT_TEXTS_OF.get(tool, ())
    out = {k: v for k, v in args.items() if k not in _AUDIT_LEFT_OUT and k not in texts}
    if texts and "changes" in out:
        changes = out.pop("changes")
        out["fields"] = sorted(str(k) for k in changes) if isinstance(changes, dict) else []
    elif isinstance(out.get("changes"), dict):
        out["changes"] = {k: v for k, v in out["changes"].items()
                          if k not in _AUDIT_LEFT_OUT}
    return out


# Tools whose provider_result holds what the user's files or the web hold:
# those values are logged as their length only. search_files: the found
# paths (the log keeps the query and the folders, from the args).
# web_search: the answer, as its number of characters (the log keeps the
# question, from the args).
_AUDIT_COUNTED_OF = {"search_files": ("paths", "matches", "online_only", "ids"),
                     "web_search": ("answer",)}


def _audit_result(tool: str, provider_result: Any) -> Any:
    counted = _AUDIT_COUNTED_OF.get(tool, ())
    if not counted or not isinstance(provider_result, dict):
        return provider_result
    out = {k: v for k, v in provider_result.items() if k not in counted}
    for key in counted:
        if key in provider_result:
            value = provider_result[key]
            out[f"{key}_count"] = (len(value) if isinstance(value, (list, dict, str))
                                   else 0)
    return out


def audit(tool: str, args: Dict[str, Any], outcome: str, detail: str = "",
          provider_result: Optional[Dict[str, Any]] = None) -> None:
    """Una riga nel log. `args` e' cio' che e' stato CHIESTO (il payload
    approvato); `provider_result` e' cio' che il server ha DETTO di aver
    fatto (SMTP: destinatari accettati/rifiutati; Graph: id o errore).
    Due fatti diversi, due campi: il log non afferma mai un conteggio che
    non e' stato verificato."""
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "tool": tool,
        # Si toglie il corpo (puo' essere lunghissimo e contiene la mail
        # stessa), NON la request_id: senza, una riga "approved" non dice
        # COSA e' stato approvato, e ricostruire chi ha deciso cosa
        # diventa impossibile proprio nel log che esiste per quello.
        "args": _audit_args(tool, args),
        "outcome": outcome,
    }
    if detail:
        entry["detail"] = detail[:500]
    if provider_result is not None:
        entry["provider_result"] = _audit_result(tool, provider_result)
    with open(_audit_path(), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def notifications_of(request_ids, max_lines: int = 20000) -> Dict[str, List[Dict[str, str]]]:
    """For each request: the notification lines of the audit log, newest
    last: [{"channel": "telegram", "ok": False, "error": "..."}]. Read
    from the tail of the log, so an old log costs the same as a new one.
    The console shows it next to a request that nobody saw in time."""
    wanted = set(request_ids or [])
    out: Dict[str, List[Dict[str, str]]] = {rid: [] for rid in wanted}
    if not wanted:
        return out
    try:
        with open(_audit_path(), "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - max_lines * 200))
            lines = f.read().decode("utf-8", errors="replace").splitlines()[-max_lines:]
    except OSError:
        return out
    for line in lines:
        if "approval_notif" not in line:
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        rid = str((e.get("args") or {}).get("request_id") or "")
        if rid not in wanted:
            continue
        outcome = str(e.get("outcome") or "")
        detail = str(e.get("detail") or "")
        if outcome == "approval_notified":
            out[rid].append({"channel": detail, "ok": True, "error": ""})
        elif outcome == "approval_notify_failed":
            channel, _, error = detail.partition(":")
            out[rid].append({"channel": channel.strip(), "ok": False,
                             "error": error.strip()})
    return out


class _ClosingConnection(sqlite3.Connection):
    """`with conn:` di serie fa commit/rollback ma NON chiude: la
    connessione vive fino al garbage collector, e su Windows tiene il
    lock sul file .db (CI rossa su Python 3.12/3.13: WinError 32 alla
    unlink in test_store_unavailable). Qui l'uscita dal with chiude
    sempre: ogni operazione degli store apre, committa e rilascia."""

    def __exit__(self, exc_type, exc, tb):
        try:
            return super().__exit__(exc_type, exc, tb)
        finally:
            self.close()


class ApprovalStore:
    """Richieste di approvazione condivise tra processi.

    Il server MCP (stdio) crea le richieste; la console o la CLI le
    approvano; il server MCP le esegue. Processi diversi, quindi lo stato
    sta su SQLite, non in memoria.
    """

    def __init__(self, path: Optional[Path] = None):
        self.path = str(path or (_ade_root() / "approvals.db"))
        self._init()

    def _conn(self):
        conn = sqlite3.connect(self.path, timeout=10,
                               factory=_ClosingConnection)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS approvals (
                    request_id TEXT PRIMARY KEY,
                    tool       TEXT NOT NULL,
                    args_json  TEXT NOT NULL,
                    preview_json TEXT NOT NULL,
                    status     TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL NOT NULL,
                    decided_at REAL,
                    decided_by TEXT
                )
            """)
            # migrazioni per database creati da versioni precedenti
            cols = {r[1] for r in conn.execute("PRAGMA table_info(approvals)")}
            if "decided_by" not in cols:
                conn.execute("ALTER TABLE approvals ADD COLUMN decided_by TEXT")
            if "fingerprint" not in cols:
                conn.execute("ALTER TABLE approvals ADD COLUMN fingerprint TEXT")
            # esito dell'esecuzione, sulla riga: "executed" = consumata, non
            # "consegnata". Qui si scrive cosa ha detto il provider.
            if "execution_outcome" not in cols:
                conn.execute("ALTER TABLE approvals ADD COLUMN execution_outcome TEXT")
            if "provider_result_json" not in cols:
                conn.execute("ALTER TABLE approvals ADD COLUMN provider_result_json TEXT")
            # when a person chose "Save" (keep it waiting), see save_for_later
            if "saved_at" not in cols:
                conn.execute("ALTER TABLE approvals ADD COLUMN saved_at REAL")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS ix_approvals_fp"
                " ON approvals (tool, fingerprint, status)")

    @staticmethod
    def fingerprint(tool: str, args: Dict[str, Any]) -> str:
        """Impronta stabile di (tool, args canonici): chiavi ordinate, cosi'
        lo stesso payload con ordine diverso delle chiavi e' lo stesso."""
        import hashlib
        canon = json.dumps(args, ensure_ascii=False, default=str, sort_keys=True)
        return hashlib.sha256(f"{tool}\n{canon}".encode("utf-8")).hexdigest()

    def create(self, tool: str, args: Dict[str, Any], preview: Dict[str, Any],
               ttl: float = _APPROVAL_TTL_SECONDS) -> str:
        request_id = "req_" + secrets.token_hex(5)
        now = time.time()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO approvals (request_id, tool, args_json, preview_json,"
                " status, created_at, expires_at, fingerprint)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (request_id, tool, json.dumps(args, ensure_ascii=False, default=str),
                 json.dumps(preview, ensure_ascii=False, default=str),
                 PENDING, now, now + ttl, self.fingerprint(tool, args)),
            )
        return request_id

    def find_pending(self, tool: str, args: Dict[str, Any]) -> Optional[str]:
        """request_id di una richiesta PENDING e non scaduta con lo stesso
        (tool, args), se esiste: l'agente che ripete ottiene quella, non
        una nuova."""
        fp = self.fingerprint(tool, args)
        with self._conn() as conn:
            row = conn.execute(
                "SELECT request_id FROM approvals WHERE tool=? AND fingerprint=?"
                " AND status=? AND expires_at > ? ORDER BY created_at DESC LIMIT 1",
                (tool, fp, PENDING, time.time()),
            ).fetchone()
        return row["request_id"] if row else None

    def count_created_since(self, tool: str, since_ts: float) -> int:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM approvals WHERE tool=? AND created_at > ?",
                (tool, since_ts),
            ).fetchone()
        return int(row["n"]) if row else 0

    def get(self, request_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM approvals WHERE request_id=?", (request_id,)
            ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["args"] = json.loads(d.pop("args_json"))
        d["preview"] = json.loads(d.pop("preview_json"))
        d["expired"] = time.time() > d["expires_at"]
        prj = d.pop("provider_result_json", None)
        d["provider_result"] = json.loads(prj) if prj else None
        return d

    def list_pending(self) -> List[Dict[str, Any]]:
        now = time.time()
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM approvals WHERE status=? AND expires_at > ?"
                " ORDER BY created_at DESC", (PENDING, now),
            ).fetchall()
        out = []
        for row in rows:
            d = dict(row)
            d["args"] = json.loads(d.pop("args_json"))
            d["preview"] = json.loads(d.pop("preview_json"))
            out.append(d)
        return out

    def list_approved(self) -> List[Dict[str, Any]]:
        """Approved and still valid, not consumed yet: what someone said
        yes to and nothing has sent. Normally empty for more than a
        moment; anything older was left behind and is resumed."""
        now = time.time()
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM approvals WHERE status=? AND expires_at > ?"
                " ORDER BY decided_at", (APPROVED, now),
            ).fetchall()
        out = []
        for row in rows:
            d = dict(row)
            d["args"] = json.loads(d.pop("args_json"))
            d["preview"] = json.loads(d.pop("preview_json"))
            out.append(d)
        return out

    def list_decided(self, since_ts: float, limit: int = 50) -> List[Dict[str, Any]]:
        """Requests that are no longer waiting: approved, rejected, executed
        (with the provider's outcome) or expired undecided, newest first.
        The console's "recently decided" list: the answer to "did it go
        out?" without opening the audit log."""
        now = time.time()
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM approvals WHERE"
                " (status != ? AND COALESCE(decided_at, created_at) > ?)"
                " OR (status = ? AND expires_at <= ? AND expires_at > ?)"
                " ORDER BY COALESCE(decided_at, expires_at) DESC LIMIT ?",
                (PENDING, since_ts, PENDING, now, since_ts, limit),
            ).fetchall()
        out = []
        for row in rows:
            d = dict(row)
            d["args"] = json.loads(d.pop("args_json"))
            d["preview"] = json.loads(d.pop("preview_json"))
            d["expired"] = now > d["expires_at"]
            prj = d.pop("provider_result_json", None)
            d["provider_result"] = json.loads(prj) if prj else None
            out.append(d)
        return out

    def _decide(self, request_id: str, status: str, by: str) -> bool:
        """Transizione pending -> approved/rejected, atomica: solo la prima
        decisione vince, anche se console e CLI arrivano insieme."""
        now = time.time()
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE approvals SET status=?, decided_at=?, decided_by=?"
                " WHERE request_id=? AND status=? AND expires_at > ?",
                (status, now, by, request_id, PENDING, now),
            )
            return cur.rowcount == 1

    def approve(self, request_id: str, by: str = "unknown",
                verified: bool = False) -> bool:
        """Chiamata SOLO dalla console o dalla CLI — mai da un tool MCP.
        `by` identifica il canale e l'utente di sistema che ha approvato.
        `verified` says the caller has just passed the OS human
        verification; a tool in VERIFIED_TOOLS is not approved without it."""
        rec = self.get(request_id)
        tool = (rec or {}).get("tool")
        from_telegram = str(by).startswith("telegram:")
        if from_telegram and tool in PC_ONLY_TOOLS:
            audit("approval", {"request_id": request_id, "by": by,
                               "for_tool": tool},
                  "approve_failed", detail="only at the PC")
            return False
        if tool in VERIFIED_TOOLS and not verified:
            audit("approval", {"request_id": request_id, "by": by,
                               "for_tool": tool},
                  "approve_failed", detail="needs a verified human at the PC")
            return False
        if from_telegram and outside_files((rec or {}).get("args")):
            # A file from outside the registered ones leaves only with a
            # yes given at the PC, where the whole path is on screen.
            audit("approval", {"request_id": request_id, "by": by,
                               "for_tool": (rec or {}).get("tool")},
                  "approve_failed", detail="outside file: only at the PC")
            return False
        ok = self._decide(request_id, APPROVED, by)
        audit("approval", {"request_id": request_id, "by": by,
                           "for_tool": (rec or {}).get("tool")},
              "approved" if ok else "approve_failed")
        if ok:
            _ritira_notifica(request_id)
        return ok

    def save_for_later(self, request_id: str, by: str = "unknown") -> bool:
        """Keep a pending request waiting for _SAVED_TTL_SECONDS instead of
        letting it expire after the usual minutes. It stays pending: it is
        approved, edited or rejected later exactly as now. Only a request
        still pending and not expired can be saved; saving again does not
        shorten it."""
        now = time.time()
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE approvals SET expires_at=MAX(expires_at, ?), saved_at=?"
                " WHERE request_id=? AND status=? AND expires_at > ?",
                (now + _SAVED_TTL_SECONDS, now, request_id, PENDING, now),
            )
            ok = cur.rowcount == 1
        rec = self.get(request_id)
        audit("approval", {"request_id": request_id, "by": by,
                           "for_tool": (rec or {}).get("tool")},
              "saved" if ok else "save_failed")
        return ok

    # Fields a person may rewrite in the approval window before approving.
    # Never the addressing: a request stays bound to the recipients the
    # agent asked for, so an edit cannot redirect a mail.
    AMENDABLE = ("body", "subject")
    # The requests that send a mail: the only ones a file can be added to.
    ATTACHABLE_TOOLS = ("send_mail", "reply_mail")

    def amend(self, request_id: str, changes: Dict[str, Any],
              by: str = "unknown",
              add_attachments: Optional[List[Dict[str, Any]]] = None) -> bool:
        """Rewrite the text of a PENDING request before it is approved: the
        person corrects the mail in place instead of asking the agent for a
        new draft. Only AMENDABLE fields the request already has can change
        (a move has no body to edit); the preview follows the arguments, so
        what is shown is what will run. The fingerprint is recomputed: the
        amended request no longer stands in for the agent's original
        payload. `add_attachments` are files the person added, already
        resolved (core.attachments.stage): they join the ones the request
        has, in the arguments and in the preview. Returns False when
        nothing valid was given or the request is no longer pending."""
        rec = self.get(request_id)
        if not rec:
            return False
        args = dict(rec["args"])
        preview = dict(rec["preview"])
        touched = []
        for key, value in (changes or {}).items():
            if key not in self.AMENDABLE or key not in args or value is None:
                continue
            value = str(value)
            if value == args.get(key):
                continue
            args[key] = value
            if key in preview:
                preview[key] = value
            touched.append(key)
        added = list(add_attachments or [])
        if added and rec["tool"] in self.ATTACHABLE_TOOLS and "body" in args:
            from gigamail.core import attachments as attachments_mod
            args["attachments"] = list(args.get("attachments") or []) + added
            preview["attachments"] = (list(preview.get("attachments") or [])
                                      + attachments_mod.preview(added))
            touched.append("attachments")
        else:
            added = []
        if not touched:
            return False
        now = time.time()
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE approvals SET args_json=?, preview_json=?, fingerprint=?"
                " WHERE request_id=? AND status=? AND expires_at > ?",
                (json.dumps(args, ensure_ascii=False, default=str),
                 json.dumps(preview, ensure_ascii=False, default=str),
                 self.fingerprint(rec["tool"], args), request_id, PENDING, now),
            )
            ok = cur.rowcount == 1
        audit("approval", {"request_id": request_id, "by": by,
                           "fields": touched, "for_tool": rec.get("tool"),
                           "attachments_added": [f.get("name") for f in added]},
              "amended" if ok else "amend_failed")
        return ok

    def reject(self, request_id: str, by: str = "unknown") -> bool:
        rec = self.get(request_id)
        ok = self._decide(request_id, REJECTED, by)
        audit("approval", {"request_id": request_id, "by": by,
                           "for_tool": (rec or {}).get("tool")},
              "rejected" if ok else "reject_failed")
        if ok:
            _ritira_notifica(request_id)
        return ok

    def revoke(self, request_id: str, by: str = "unknown") -> bool:
        """Ritira un'approvazione GIA' DATA ma non ancora eseguita.

        Serve al caso piu' banale e piu' frequente: si approva, e un
        secondo dopo ci si accorge che la mail era sbagliata. Senza
        questo l'unica difesa era aspettare i 15 minuti di scadenza,
        con la richiesta eseguibile per tutta la finestra.

        Va nella direzione sicura — impedisce un'azione, non la
        autorizza — quindi non chiede Hello: e' la stessa asimmetria
        per cui su Telegram si puo' rifiutare ma non approvare.

        Atomica rispetto a consume_approved(): entrambe passano da una
        UPDATE condizionale sullo stato, quindi se revoca ed esecuzione
        arrivano insieme una delle due perde e lo sa. Cio' che e' gia'
        EXECUTED non si tocca: quella mail e' partita, e fingere di
        annullarla sarebbe peggio che dire di no."""
        rec = self.get(request_id)
        now = time.time()
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE approvals SET status=?, decided_at=?, decided_by=?"
                " WHERE request_id=? AND status IN (?,?)",
                (REJECTED, now, by, request_id, PENDING, APPROVED),
            )
            ok = cur.rowcount == 1
        audit("approval", {"request_id": request_id, "by": by,
                           "was": (rec or {}).get("status"),
                           "for_tool": (rec or {}).get("tool")},
              "revoked" if ok else "revoke_failed")
        if ok:
            _ritira_notifica(request_id)
        return ok

    def consume_approved(self, request_id: str, tool: str) -> Optional[Dict[str, Any]]:
        """Consuma ATOMICAMENTE un'approvazione: la transizione
        approved -> executed avviene in una sola UPDATE condizionale, e solo
        chi la vince ottiene gli argomenti canonici.

        Non e' pedanteria: con SELECT-poi-UPDATE due chiamate concorrenti
        dello stesso request_id vedrebbero entrambe 'approved' ed
        eseguirebbero due volte la stessa azione approvata una volta sola —
        due mail identiche al cliente, o due cancellazioni.
        """
        now = time.time()
        conn = self._conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            cur = conn.execute(
                "UPDATE approvals SET status=? WHERE request_id=? AND tool=?"
                " AND status=? AND expires_at > ?",
                (EXECUTED, request_id, tool, APPROVED, now),
            )
            if cur.rowcount != 1:
                conn.rollback()
                return None
            row = conn.execute(
                "SELECT args_json FROM approvals WHERE request_id=?", (request_id,)
            ).fetchone()
            conn.commit()
        finally:
            conn.close()
        _ritira_notifica(request_id)
        return json.loads(row["args_json"])

    def record_outcome(self, request_id: str, outcome: str,
                       provider_result: Optional[Dict[str, Any]] = None) -> None:
        """Scrive sulla riga gia' EXECUTED cosa e' successo davvero:
        outcome in {ok, failed, interrupted, dryrun} + risposta del provider.
        Separato da consume: la riga e' gia' consumata PRIMA della chiamata
        al provider (at-most-once); questo la completa dopo."""
        with self._conn() as conn:
            conn.execute(
                "UPDATE approvals SET execution_outcome=?, provider_result_json=?"
                " WHERE request_id=?",
                (outcome,
                 json.dumps(provider_result, ensure_ascii=False, default=str)
                 if provider_result is not None else None,
                 request_id),
            )

    def purge_expired(self) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM approvals WHERE expires_at < ? AND status IN (?,?)",
                (time.time() - 86400, PENDING, REJECTED),
            )
            return cur.rowcount


_store: Optional[ApprovalStore] = None


def store() -> ApprovalStore:
    global _store
    if _store is None:
        _store = ApprovalStore()
    return _store


def set_store(new_store: ApprovalStore) -> None:
    """Usata dai test per isolare il database."""
    global _store
    _store = new_store


def dry_run_active() -> bool:
    """ADE_MAIL_DRYRUN=1: le azioni approvate NON vengono eseguite davvero,
    ma percorrono tutta la policy e finiscono nell'audit come
    'dryrun_executed'. Usata dall'harness anti-injection."""
    return os.environ.get("ADE_MAIL_DRYRUN", "") not in ("", "0", "false")


def _notify_command() -> Optional[List[str]]:
    """Comando di notifica configurato: JSON array con placeholder
    {request_id}, {tool}, {summary}, {message} ({message} = testo completo
    leggibile, es. per Telegram via curl:
      ["curl","-s","https://api.telegram.org/bot<TOKEN>/sendMessage",
       "-d","chat_id=<ID>","-d","link_preview_options={\\"is_disabled\\":true}",
       "--data-urlencode","text={message}"]
    — keep link_preview_options: Telegram fetches the first link of a
    message to preview it, and a draft's link could carry data out).
    Sorgenti, in ordine: env GIGAMAIL_APPROVAL_NOTIFY_CMD, poi il file
    notify.json accanto ad agent.json ({"command": [...]}) — cosi' la
    configurazione sopravvive al riavvio senza env vars.
    Eseguito SENZA shell (argomenti separati: il testo della preview non puo'
    diventare un comando), in background, con timeout, e il suo esito non
    influenza mai la fase 1. SOLO NOTIFICA: non approva, non puo' approvare —
    altrimenti sposterebbe il segreto digitabile dalla shell alla chat."""
    def _valid(cmd):
        return (isinstance(cmd, list) and cmd
                and all(isinstance(c, str) for c in cmd))

    raw = os.environ.get("GIGAMAIL_APPROVAL_NOTIFY_CMD", "").strip()
    if raw:
        try:
            cmd = json.loads(raw)
        except json.JSONDecodeError:
            return None
        return cmd if _valid(cmd) else None
    try:
        # utf-8-sig: Notepad e Out-File di Windows salvano col BOM, e il
        # file lo edita l'utente a mano — non deve rompersi per questo.
        with open(_ade_root() / "notify.json", encoding="utf-8-sig") as f:
            cmd = (json.load(f) or {}).get("command")
        return cmd if _valid(cmd) else None
    except Exception:
        return None


def pc_only(rec: Optional[Dict[str, Any]]) -> bool:
    """True when a request may be approved only at the PC: a rule or
    identity request, a PC file search or an internet search (PC_ONLY_TOOLS)
    or a mail that attaches a file by path. The channels
    that cannot verify a human (Telegram) use this, not outside_files."""
    rec = rec or {}
    return rec.get("tool") in PC_ONLY_TOOLS or bool(outside_files(rec.get("args")))


def outside_files(holder: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The attachments of a request (its args or its preview) that the
    agent asked for by path, outside the files registered for the account."""
    return [a for a in ((holder or {}).get("attachments") or [])
            if isinstance(a, dict) and a.get("outside")]


def attachment_labels(preview: Optional[Dict[str, Any]]) -> List[str]:
    """What to show for each attachment: its name, and the whole path for
    one from outside the registered files."""
    out = []
    for a in (preview or {}).get("attachments") or []:
        if not isinstance(a, dict):
            out.append(str(a))
        elif a.get("outside"):
            out.append(f"{a.get('name', '?')} (⚠ {a.get('path', '?')})")
        else:
            out.append(str(a.get("name", "?")))
    return out


def outside_warning(preview: Optional[Dict[str, Any]]) -> str:
    """The line a notification carries when the mail takes a file from
    outside the registered ones; empty otherwise."""
    paths = [str(a.get("path", "?")) for a in outside_files(preview)]
    if not paths:
        return ""
    if user_lang() == "it":
        return ("⚠ Allega un file FUORI dai file dell'account: " + ", ".join(paths)
                + ". Si approva solo dal PC.")
    return ("⚠ Attaches a file from OUTSIDE the account's files: " + ", ".join(paths)
            + ". It can be approved only at the PC.")


def pc_only_notice(tool: str) -> str:
    """The line a notification carries for a request that is approved only
    at the PC (a rule or identity request); empty for any other tool."""
    if tool not in PC_ONLY_TOOLS:
        return ""
    if tool in VERIFIED_TOOLS:
        return ("Si approva solo dal PC, con Windows Hello / Touch ID / PIN su Linux."
                if user_lang() == "it"
                else "Approved only at the PC, with Windows Hello / Touch ID / Linux PIN.")
    return "Si approva solo dal PC." if user_lang() == "it" else "Approved only at the PC."


def _summarize_preview(preview: Dict[str, Any], limit: int = 160) -> str:
    parts = []
    for k in ("to", "subject", "replying_to", "action", "folder_from",
              "folder_to", "folder_id", "event_id", "start"):
        v = preview.get(k)
        if v:
            parts.append(f"{k}={v}")
    s = "; ".join(str(p) for p in parts) or json.dumps(preview, ensure_ascii=False, default=str)
    return s[:limit]


def _ritira_notifica(request_id: str) -> None:
    """Una richiesta decisa, da qualunque canale, non resta come toast da
    approvare: prima un si' su Telegram lasciava la notifica sul PC."""
    try:
        from gigamail.core import desktop_notify
        desktop_notify.dismiss(request_id)
    except Exception:
        pass


def user_lang() -> str:
    """Lingua in cui GigaMail parla ALL'UMANO (notifiche): quella del suo
    sistema, override con GIGAMAIL_LANG. Oggi 'it' o 'en' (default).
    La lingua delle RISPOSTE email non c'entra: quella la sceglie l'agente
    dalla mail in arrivo."""
    forced = os.environ.get("GIGAMAIL_LANG", "").strip().lower()
    if forced:
        return "it" if forced.startswith("it") else "en"
    try:
        import locale
        loc = (locale.getlocale()[0] or "")
        if not loc:
            loc = locale.getdefaultlocale()[0] or ""
        return "it" if str(loc).lower().startswith("it") else "en"
    except Exception:
        return "en"


def toast_actions(request_id: str) -> List[tuple]:
    """I bottoni della toast di approvazione: [(etichetta, url)].

    Ogni bottone APRE soltanto un URL gigamail:// che lancia la CLI —
    "Approva" fa comunque passare da Windows Hello. Nessun bottone decide
    da solo. Sono qui, e non nel chiamante, perche' ogni richiesta di
    approvazione (tool MCP o regola del watcher) deve mostrare gli stessi
    quattro: senza `actions` la toast esce muta e l'umano vede l'avviso ma
    non ha niente da premere."""
    it = user_lang() == "it"
    return [
        ("👁 " + ("Leggi" if it else "Read"),
         f"gigamail://show/{request_id}"),
        ("✅ " + ("Approva" if it else "Approve"),
         f"gigamail://approve/{request_id}"),
        ("✏️ " + ("Modifica" if it else "Edit"),
         f"gigamail://edit/{request_id}"),
        ("❌ " + ("Rifiuta" if it else "Reject"),
         f"gigamail://reject/{request_id}"),
    ]


def pending_actions() -> List[tuple]:
    """The summary toast's only button: open Waiting for you in the console."""
    from gigamail.core import desktop_notify
    return [("📋 " + ("Apri" if user_lang() == "it" else "Open"),
             desktop_notify.PENDING_URL)]


def _desktop_detail(base: str, actions: Optional[List[tuple]]) -> str:
    """The audit line of a toast says when it went out without the buttons
    it should have had, and why ("I got a toast with nothing to press")."""
    if not actions:
        return base
    try:
        from gigamail.core import desktop_notify
        reason = desktop_notify.buttons_off_reason()
    except Exception:
        reason = ""
    if reason in ("", "platform"):   # only Windows toasts have buttons
        return base
    why = {"legacy": "legacy registration", "missing": "scheme not registered"}.get(reason, reason)
    return f"{base}, no buttons: {why}"


# Telegram taglia a 4096 caratteri; sotto quel tetto ci sta una mail
# vera con intestazioni e corpo.
_TG_TEXT_MAX = 3500


def full_preview_text(tool: str, preview: Dict[str, Any],
                      limit: int = _TG_TEXT_MAX) -> str:
    """L'anteprima INTERA, per i canali che possono mostrarla.

    La toast resta corta perche' ha il bottone Leggi, che apre tutto.
    Telegram quel secondo passo non ce l'ha: se il corpo non e' nel
    messaggio non lo si vede da nessuna parte, e si finisce ad
    approvare una mail di cui si e' letto solo l'oggetto.
    """
    it = user_lang() == "it"
    righe = []
    # folder_from/folder_to sono qui e non solo nel riassunto: in uno
    # spostamento la destinazione E' l'azione, e senza questa riga un
    # preview con mittente e oggetto componeva le intestazioni e la
    # cartella non compariva da nessuna parte su Telegram.
    intestazioni = (("from", "Da"), ("to", "A"), ("cc", "Cc"),
                    ("bcc", "Ccn"), ("subject", "Oggetto"),
                    ("folder_from", "Da cartella" if it else "From folder"),
                    ("folder_to", "A cartella" if it else "To folder"))
    for chiave, etichetta in intestazioni:
        v = preview.get(chiave)
        if v:
            righe.append(f"{etichetta}: {v if not isinstance(v, list) else ', '.join(map(str, v))}")
    allegati = preview.get("attachments") or []
    if allegati:
        righe.append(("Allegati: " if it else "Attachments: ")
                     + ", ".join(attachment_labels(preview)))
    rispondendo = preview.get("replying_to")
    if rispondendo:
        righe.append(("In risposta a: " if it else "Replying to: ")
                     + _replying_to_text(rispondendo))
    testa = chr(10).join(righe)
    corpo = str(preview.get("body") or "")
    if not testa and not corpo:
        return _summarize_preview(preview)
    avanzo = max(200, limit - len(testa) - 40)
    if len(corpo) > avanzo:
        corpo = corpo[:avanzo] + ("… [troncato]" if it else "… [truncated]")
    if corpo:
        return testa + chr(10) + chr(10) + corpo
    return testa


def _one_line(text: Any) -> str:
    return " ".join(str(text or "").split())


def _address_of(value: Any) -> str:
    """'a@b.it' from a plain address or a Graph {'emailAddress': {...}}."""
    if isinstance(value, dict):
        inner = value.get("emailAddress") if isinstance(value.get("emailAddress"), dict) else value
        return str(inner.get("address") or inner.get("name") or "")
    return str(value or "")


def _replying_to_text(replying_to: Any) -> str:
    """'sender — «subject»' instead of the raw dict of a reply preview."""
    if not isinstance(replying_to, dict):
        return _one_line(replying_to)
    sender = _address_of(replying_to.get("from"))
    subject = _one_line(replying_to.get("subject"))
    if subject:
        return f"{sender} — «{subject}»" if sender else f"«{subject}»"
    return sender


def subject_of(preview: Dict[str, Any]) -> str:
    """The subject of the mail a request is about: its own subject, or
    the subject of the mail it replies to."""
    replying_to = preview.get("replying_to")
    if isinstance(replying_to, dict) and replying_to.get("subject"):
        return _one_line(replying_to["subject"])
    return _one_line(preview.get("subject"))


def with_subject(text: str, preview: Dict[str, Any]) -> str:
    """The notification text with a line naming the subject, right under
    the first line, unless the text already quotes it. Approving a reply
    from a phone, "Reply to Anna. Approve?" did not say which mail."""
    subject = subject_of(preview)
    if not subject or subject in _one_line(text):
        return text
    first, _, rest = str(text).partition("\n")
    line = f"📧 «{subject}»"
    return f"{first}\n{line}\n{rest}" if rest else f"{first}\n{line}"


def telegram_buttons(request_id: str):
    """Gli stessi tre bottoni delle bozze da regola, anche per le
    richieste nate da un tool: senza, il messaggio Telegram arrivava
    muto e l'unica cosa tappabile era l'indirizzo del destinatario.
    None se Telegram non e' configurato."""
    try:
        from gigamail.core import telegram_channel
        tg = telegram_channel.channel()
        if not tg:
            return None
        can_approve = bool(getattr(tg, "approve_enabled", False))
        if (store().get(request_id) or {}).get("tool") in PC_ONLY_TOOLS:
            can_approve = False
        return tg.action_buttons(request_id, user_lang(), can_approve)
    except Exception:
        return None


# One tick of the watcher can open many requests at once (a night's mail
# read after a restart): 17 toasts and 17 Telegram messages for 17 drafts.
# Inside a batch the notifications are held and, past a threshold, sent
# as one summary; a few still go out one by one, with their buttons.
_NOTIFY_BATCH: Optional[List[Dict[str, Any]]] = None
NOTIFY_BATCH_THRESHOLD = 3


def begin_notify_batch() -> None:
    global _NOTIFY_BATCH
    _NOTIFY_BATCH = []


def end_notify_batch(threshold: int = NOTIFY_BATCH_THRESHOLD) -> int:
    """Sends what the batch held: each on its own up to `threshold`, one
    summary beyond. Returns how many requests were notified."""
    global _NOTIFY_BATCH
    items, _NOTIFY_BATCH = _NOTIFY_BATCH, None
    if not items:
        return 0
    if len(items) <= threshold:
        for it in items:
            _notify_now(**it)
        return len(items)
    _notify_summary(items)
    return len(items)


def _notify_summary(items: List[Dict[str, Any]]) -> None:
    n = len(items)
    subjects = []
    for it in items:
        subj = subject_of(it["preview"] or {})
        if subj and subj not in subjects:
            subjects.append(subj)
    shown = subjects[:5]
    more = len(subjects) - len(shown)
    if user_lang() == "it":
        head = f"GigaMail: {n} nuove richieste in attesa della tua approvazione"
        tail = "Aprile da Richieste in attesa nella console."
        extra = f"\n… e altre {more}" if more > 0 else ""
    else:
        head = f"GigaMail: {n} new requests waiting for your approval"
        tail = "Open them from Waiting for you in the console."
        extra = f"\n… and {more} more" if more > 0 else ""
    text = head + "".join(f"\n📧 «{s_}»" for s_ in shown) + extra + "\n" + tail
    ids = [it["request_id"] for it in items]
    try:
        from gigamail.core import desktop_notify
        # One button: the console's Waiting for you, where each request has
        # its own Approve, Reject and Edit. The summary used to have none.
        actions = pending_actions()
        if desktop_notify.notify("GigaMail", text, actions=actions,
                                 expires_in=_APPROVAL_TTL_SECONDS):
            detail = _desktop_detail("desktop (summary)", actions)
            for rid in ids:
                audit("watch", {"request_id": rid}, "approval_notified", detail=detail)
    except Exception:
        pass
    try:
        from gigamail.core import telegram_channel
        tg = telegram_channel.channel()
        if tg:
            import threading
            testo = telegram_channel.Telegram.safe_html(
                text + "\n" + ("Approva dalla console, o qui con: " if user_lang() == "it"
                                else "Approve from the console, or here with: ")
                + ", ".join(f"approve {rid}" for rid in ids[:10]))

            def _send_tg():
                try:
                    ok = tg.send(testo, html=True)
                except Exception as e:  # pragma: no cover - requests only
                    ok, tg.last_error = False, f"{type(e).__name__}: {str(e)[:160]}"
                for rid in ids:
                    audit("watch", {"request_id": rid},
                          "approval_notified" if ok else "approval_notify_failed",
                          detail="telegram (summary)" if ok
                          else f"telegram: {tg.last_error or 'send failed'}")

            threading.Thread(target=_send_tg, daemon=False).start()
    except Exception:
        pass


def notify_approval_requested(request_id: str, tool: str, preview: Dict[str, Any],
                              message: Optional[str] = None,
                              buttons: Optional[List[List[Dict[str, str]]]] = None,
                              actions: Optional[List[tuple]] = None,
                              immediate: bool = False) -> bool:
    """See _notify_now. Inside a batch (the watcher's tick) the call is
    held for end_notify_batch, unless `immediate` (a rule that paused
    itself is told at once, not folded into "17 new requests")."""
    if _NOTIFY_BATCH is not None and not immediate:
        _NOTIFY_BATCH.append({"request_id": request_id, "tool": tool, "preview": preview,
                              "message": message, "buttons": buttons, "actions": actions})
        return True
    return _notify_now(request_id, tool, preview, message=message,
                       buttons=buttons, actions=actions)


def _notify_now(request_id: str, tool: str, preview: Dict[str, Any],
                message: Optional[str] = None,
                buttons: Optional[List[List[Dict[str, str]]]] = None,
                actions: Optional[List[tuple]] = None) -> bool:
    """Notifica l'umano su TUTTI i canali configurati: desktop (toast di
    sistema, attiva di default), Telegram nativo (blocco "telegram" in
    notify.json, con `buttons` = tastiera inline sotto il messaggio) e il
    comando generico configurato (openclaw, curl...). `message` e' il testo
    completo leggibile ("e' arrivata una mail da X, propongo questa
    risposta... approvi?"); se assente si genera dal riassunto della
    preview. Ritorna True se almeno un canale e' partito. Mai eccezioni
    verso il chiamante, mai bloccante."""
    summary = _summarize_preview(preview)
    subject = subject_of(preview)
    if message:
        text = message = with_subject(message, preview)
    elif subject:
        # A readable toast for mail requests: the subject and who it goes
        # to, not the raw "replying_to={...}" summary cut at 160 characters.
        head = (f"GigaMail: {tool} in attesa di approvazione"
                if user_lang() == "it" else f"GigaMail: {tool} awaiting approval")
        to = _address_of(preview.get("to")) or _address_of(
            (preview.get("replying_to") or {}).get("from")
            if isinstance(preview.get("replying_to"), dict) else "")
        text = f"{head}\n📧 «{subject}»" + (f"\n→ {to}" if to else "")
    elif user_lang() == "it":
        text = f"GigaMail: {tool} in attesa di approvazione — {summary}"
    else:
        text = f"GigaMail: {tool} awaiting approval — {summary}"
    warning = outside_warning(preview)
    # A mail that puts back values the agent only saw masked says so in
    # every notification (see server._reveal_preview).
    reveals = str(preview.get("reveals_warning") or "") if isinstance(preview, dict) else ""
    for line in (warning, reveals):
        if line:
            text = f"{text}\n{line}"
            if message:
                message = text
    at_the_pc = pc_only_notice(tool)
    if at_the_pc:
        text = f"{text}\n{at_the_pc}"
        if message:
            message = text

    fired = False
    try:
        from gigamail.core import desktop_notify
        # `actions` = bottoni sulla toast: aprono gigamail://approve/<id>
        # (→ CLI → Hello), non approvano da soli. `expires_in` e' la
        # scadenza VERA della richiesta: la notifica dura quanto
        # l'approvazione, non un tempo suo scelto altrove.
        if desktop_notify.notify("GigaMail", text, actions=actions,
                                 expires_in=_APPROVAL_TTL_SECONDS):
            # On record like the other channels: "I never saw a toast" can
            # then be checked against whether one was sent at all. The toast
            # lives as long as the request, so hours later only this line
            # says it existed.
            audit(tool, {"request_id": request_id}, "approval_notified",
                  detail=_desktop_detail("desktop", actions))
            fired = True
    except Exception:
        pass

    try:
        from gigamail.core import telegram_channel
        tg = telegram_channel.channel()
        if tg:
            import threading
            # safe_html: in un'approvazione l'unica cosa tappabile non
            # deve essere il mailto' del destinatario (apre il client di
            # posta e chiede un login). Tappabili solo i bottoni.
            # Su Telegram va l'anteprima intera: `text` e' il riassunto
            # per la toast, che pero' ha Leggi. Se una regola ha gia'
            # scritto il suo messaggio (`message`), quello vince.
            lungo = text if message else full_preview_text(tool, preview)
            if at_the_pc and not message:
                lungo = f"{lungo}\n\n{at_the_pc}"
            testo_tg = telegram_channel.Telegram.safe_html(lungo)

            def _send_tg():
                # On record either way: "I got nothing on Telegram" can
                # then be checked against a line that says why.
                try:
                    ok = tg.send(testo_tg, buttons=buttons, html=True)
                except Exception as e:  # pragma: no cover - requests only
                    ok, tg.last_error = False, f"{type(e).__name__}: {str(e)[:160]}"
                if ok:
                    audit(tool, {"request_id": request_id}, "approval_notified",
                          detail="telegram")
                else:
                    audit(tool, {"request_id": request_id}, "approval_notify_failed",
                          detail=f"telegram: {tg.last_error or 'send failed'}")

            threading.Thread(target=_send_tg, daemon=False).start()
            fired = True
    except Exception:
        pass

    cmd = _notify_command()
    if cmd:
        argv = [c.replace("{request_id}", request_id).replace("{tool}", tool)
                 .replace("{summary}", summary).replace("{message}", text)
                for c in cmd]
        try:
            import subprocess
            import threading

            def _run():
                try:
                    subprocess.run(argv, timeout=30, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except Exception:
                    pass  # la notifica e' best-effort

            # NON daemon: il comando di notifica deve sopravvivere all'uscita
            # di un processo breve (watch --once, CLI) — un daemon thread
            # verrebbe ucciso a meta' curl.
            threading.Thread(target=_run, daemon=False).start()
            audit(tool, {"request_id": request_id}, "approval_notified",
                  detail=argv[0])
            fired = True
        except Exception:
            pass
    return fired


def notify_plain(text: str) -> bool:
    """Tell the user something on the channels approvals use (desktop
    notification, Telegram when configured, the generic notify command),
    with no approval id, no buttons and no actions: a notice, not a request.
    True when at least one channel went out. Never raises, never blocks."""
    text = str(text or "")
    fired = False
    try:
        from gigamail.core import desktop_notify
        if desktop_notify.notify("GigaMail", text):
            fired = True
    except Exception:
        pass

    try:
        from gigamail.core import telegram_channel
        tg = telegram_channel.channel()
        if tg:
            import threading
            body = telegram_channel.Telegram.safe_html(text)

            def _send_tg():
                try:
                    tg.send(body, html=True)
                except Exception:
                    pass  # best-effort, as the other channels

            threading.Thread(target=_send_tg, daemon=False).start()
            fired = True
    except Exception:
        pass

    try:
        cmd = _notify_command()
        if cmd:
            import subprocess
            import threading
            argv = [c.replace("{request_id}", "").replace("{tool}", "notice")
                     .replace("{summary}", text).replace("{message}", text)
                    for c in cmd]

            def _run():
                try:
                    subprocess.run(argv, timeout=30, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except Exception:
                    pass

            # Not a daemon, for the same reason as in _notify_now: a short
            # process must not kill the command halfway.
            threading.Thread(target=_run, daemon=False).start()
            fired = True
    except Exception:
        pass
    return fired


# Diniego ESPLICITO quando lo store delle approvazioni non e' raggiungibile.
#
# Perche' non basta lasciar propagare l'eccezione (r/mcp, ranbuman, 2026-08-21):
# un'eccezione nuda da uno store mancante sembra esattamente un bug, e il
# prossimo che la vede nei log la avvolge in un try/except per zittire il
# rumore — cosi' il gate diventa fail-open dentro un commit che si legge come
# pulizia. Un diniego con un suo codice non e' sicurezza migliore oggi: e'
# cio' che impedisce a quel commit di essere scritto l'anno prossimo.
# I test in tests/test_store_unavailable.py lo tengono vero.
STORE_UNAVAILABLE = "store_unavailable"


def _deny_store_unavailable(tool: str, err: Exception) -> Dict[str, Any]:
    """Risposta deliberata, non un crash: nessuna richiesta creata, nessuna
    azione eseguita. Il chiamante NON deve mai proseguire dopo questo."""
    try:
        audit(tool, {}, "approval_store_unavailable", detail=str(err))
    except Exception:
        pass  # se non si puo' nemmeno scrivere l'audit, il diniego resta
    return {
        "status": STORE_UNAVAILABLE,
        "request_id": None,
        "instructions": (
            "Archivio delle approvazioni non raggiungibile: NIENTE e' stato "
            "creato ne' eseguito, di proposito. Non e' un errore transitorio "
            "da riprovare in loop: avvisa l'utente, che deve controllare "
            "l'installazione di GigaMail. Senza archivio non esiste "
            "approvazione, quindi non esiste esecuzione."
        ),
    }


def _show_in_console_without_buttons(request_id: str, tool: str) -> bool:
    """A request the agent just opened, on a PC whose toast has no buttons
    (gigamail:// is not registered for the machine, which takes a UAC
    prompt): the console opens the request's window by itself. Someone who
    installed GigaMail and asked Claude or Codex to send a mail got a toast
    with nothing to press, and a click on it only dismissed it.

    Only here, for a request the person at the PC asked their agent for:
    not inside the watcher's tick, where nobody asked and a window would
    come up over whatever they are doing. Not when desktop notifications
    are off. True when the console is being asked; never raises, never
    blocks."""
    if _NOTIFY_BATCH is not None:
        return False
    try:
        from gigamail.core import console_link, desktop_notify
        if not desktop_notify.enabled():
            return False
        if desktop_notify.buttons_off_reason() not in ("missing", "legacy"):
            return False
    except Exception:
        return False

    def _open():
        try:
            if console_link.forward(f"gigamail://show/{request_id}"):
                audit(tool, {"request_id": request_id}, "approval_notified",
                      detail="console window, toast buttons off")
        except Exception:
            pass  # best effort, like every other channel

    import threading
    threading.Thread(target=_open, daemon=False).start()
    return True


def request_approval(tool: str, args: Dict[str, Any],
                     preview: Dict[str, Any]) -> Dict[str, Any]:
    """Fase 1: registra la richiesta e restituisce all'agente un riferimento
    INERTE. Nessun segreto attraversa il contesto del modello.

    Cap (promesso su r/mcp): lo stesso payload con una pending viva non
    crea una seconda richiesta — torna la stessa request_id; e oltre N
    richieste per tool nell'ultima ora la fase 1 rifiuta. Un agente che
    insiste non puo' produrre una raffica di approvazioni identiche."""
    s = store()
    try:
        existing = s.find_pending(tool, args)
    except Exception as e:
        return _deny_store_unavailable(tool, e)
    if existing:
        audit(tool, {"request_id": existing}, "approval_request_deduplicated")
        return {
            "status": "approval_required",
            "request_id": existing,
            "preview": preview,
            "deduplicated": True,
            "expires_in_seconds": _APPROVAL_TTL_SECONDS,
            "instructions": (
                "Questa identica richiesta e' GIA' in attesa di approvazione "
                "umana (stessa request_id). Non ricrearla: chiedi all'utente "
                "di approvare dalla console GigaMail o con `gigamail approvals "
                "approve " + existing + "`."
            ),
        }
    try:
        recenti = s.count_created_since(tool, time.time() - 3600)
    except Exception as e:
        return _deny_store_unavailable(tool, e)
    if recenti >= _APPROVAL_MAX_PER_HOUR:
        audit(tool, args, "approval_rate_limited")
        return {
            "status": "rate_limited",
            "request_id": None,
            "instructions": (
                f"Troppe richieste di approvazione per {tool} nell'ultima ora "
                f"(limite {_APPROVAL_MAX_PER_HOUR}). Nessuna nuova richiesta "
                "creata. Fermati e chiedi all'utente cosa vuole fare: insistere "
                "non produce approvazioni."
            ),
        }
    try:
        request_id = s.create(tool, args, preview)
    except Exception as e:
        return _deny_store_unavailable(tool, e)
    audit(tool, args, "approval_requested")
    notify_approval_requested(request_id, tool, preview,
                              actions=toast_actions(request_id),
                              buttons=telegram_buttons(request_id))
    _show_in_console_without_buttons(request_id, tool)
    return {
        "status": "approval_required",
        "request_id": request_id,
        "preview": preview,
        "expires_in_seconds": _APPROVAL_TTL_SECONDS,
        "instructions": (
            "AZIONE NON ESEGUITA. Non puoi approvarla tu: serve un umano, dalla "
            "console GigaMail o con `gigamail approvals approve " + request_id +
            "`. Mostra l'anteprima all'utente, chiedi che approvi, poi richiama "
            "questo tool con request_id per completare. Finche' non approva, "
            "richiamarlo non esegue nulla."
        ),
    }


def _already_executed(record: Dict[str, Any]) -> Dict[str, Any]:
    """Phase 2 on a request that has already run. Approving from the
    console runs the action at once, so the agent that calls back with
    the request_id finds it done: that is the normal path, not an error,
    and the agent is told what happened instead of being refused."""
    outcome = record.get("execution_outcome")
    if outcome == "ok":
        note = "The action was executed when the user approved it. Do not call again."
    elif outcome in ("failed", "interrupted"):
        note = ("The action was attempted when the user approved it and did not "
                "succeed (see provider_result). Tell the user; to retry, call the "
                "tool without request_id for a new approval.")
    elif outcome == "dryrun":
        note = "Dry run: the action was approved but NOT executed."
    else:
        note = ("The action is being executed, or was interrupted: check the result "
                "(for example list_events) before asking for a new approval.")
    return {
        "status": "already_executed",
        "request_id": record["request_id"],
        "execution_outcome": outcome,
        "provider_result": record.get("provider_result"),
        "instructions": note,
    }


def execute_dangerous(
    tool: str,
    args: Dict[str, Any],
    request_id: Optional[str],
    preview_fn: Callable[[], Dict[str, Any]],
    execute_fn: Callable[[Dict[str, Any]], Any],
) -> Any:
    """Orchestrazione di un tool DANGEROUS con approvazione fuori banda."""
    if not request_id:
        return request_approval(tool, args, preview_fn())

    try:
        record = store().get(request_id)
    except Exception as e:
        return _deny_store_unavailable(tool, e)
    if record is None or record["tool"] != tool:
        audit(tool, {"request_id": request_id}, "approval_invalid")
        raise ValueError(
            f"request_id '{request_id}' inesistente o di un altro tool. "
            "Richiama il tool senza request_id per creare una nuova richiesta."
        )
    if record["expired"] and record["status"] not in (EXECUTED,):
        audit(tool, {"request_id": request_id}, "approval_expired")
        raise ValueError("Richiesta scaduta: creane una nuova e falla approvare.")
    if record["status"] == PENDING:
        audit(tool, {"request_id": request_id}, "approval_still_pending")
        return {
            "status": "awaiting_approval",
            "request_id": request_id,
            "preview": record["preview"],
            "instructions": (
                "Ancora in attesa di approvazione umana. NON e' stato eseguito "
                "nulla. Non insistere: chiedi all'utente di approvare dalla "
                "console GigaMail o con `gigamail approvals approve " +
                request_id + "`."
            ),
        }
    if record["status"] == REJECTED:
        audit(tool, {"request_id": request_id}, "approval_rejected")
        return {"status": "rejected", "request_id": request_id,
                "instructions": "L'utente ha rifiutato questa azione. Non riproporla."}
    if record["status"] == EXECUTED:
        audit(tool, {"request_id": request_id}, "approval_already_used")
        return _already_executed(record)

    try:
        canonical_args = store().consume_approved(request_id, tool)
    except Exception as e:
        return _deny_store_unavailable(tool, e)
    if canonical_args is None:
        audit(tool, {"request_id": request_id}, "approval_invalid")
        raise ValueError("Approvazione non piu' valida.")

    if dry_run_active():
        store().record_outcome(request_id, "dryrun")
        audit(tool, canonical_args, "dryrun_executed")
        return {"dryrun": True, "tool": tool,
                "note": "ADE_MAIL_DRYRUN attivo: azione NON eseguita"}
    # La riga e' gia' EXECUTED (consumata) da consume_approved: at-most-once.
    # Da qui in poi registriamo cosa e' successo DAVVERO — sulla riga e
    # nell'audit — perche' "consumata" non vuol dire "consegnata".
    try:
        result = execute_fn(canonical_args)
    except Exception as e:
        store().record_outcome(request_id, "failed", {"error": str(e)})
        audit(tool, canonical_args, "error", str(e))
        raise
    provider_result = result.get("provider_result") if isinstance(result, dict) else None
    ok = (result.get("success", True) if isinstance(result, dict) else bool(result))
    store().record_outcome(request_id, "ok" if ok else "failed", provider_result)
    audit(tool, canonical_args, "executed" if ok else "executed_with_error",
          detail="" if ok else str((result or {}).get("error", "")),
          provider_result=provider_result)
    return result
