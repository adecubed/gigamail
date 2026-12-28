# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""Regole di risposta (0.2): semi-auto e auto reply.

Una regola dice: per le mail che arrivano DA questi mittenti (o IN questa
cartella), prepara una risposta pescando SOLO da questi documenti, in
questo stile. `mode` decide il finale:
  semi  la bozza diventa una normale richiesta di approvazione (pending,
        notificata): l'umano approva con Hello, poi parte.
  auto  la richiesta nasce gia' approvata, decided_by "automode:<rule_id>":
        la pre-approvazione E' la regola, che l'umano ha creato dietro
        Windows Hello / Touch ID, con scadenza e tetto giornaliero.

Who can create or reactivate a rule: the user, from the CLI or the console,
behind verification of the physical user (consent.require_human); or the
user approving at the PC a request the agent made (the tools in
tools_automations, approved behind Windows Hello / Touch ID). No tool creates,
changes or reactivates a rule without that approval (pausing is free). That
is why a hidden instruction in a mail can make the agent ASK for a rule, but
can never make one exist.

Lo stato vive in .rules.db sotto app_root(), accanto ad approvals.db:
processi diversi (watcher, CLI, console) condividono SQLite, non memoria.
"""
import json
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

# Trigger possibili, dal meno al piu' rischioso:
#   senders  lista esplicita di indirizzi (match sul From autenticato)
#   folder   una cartella: mittente arbitrario — e' il trigger da cui
#            first_contact:semi e le barriere anti-spam difendono
TRIGGER_KINDS = ("senders", "folder")
MODES = ("semi", "auto")

# Default prudenti. La scadenza e' OBBLIGATORIA: una regola eterna e' una
# pre-approvazione eterna, e nessuna approvazione dovrebbe esserlo.
DEFAULT_EXPIRY_DAYS = 30
# A rule this close to its expiry is "expiring": the console shows a
# Renew button and the watcher tells the user once, so an office does not
# find out from the mail that went unanswered.
EXPIRY_WARNING_DAYS = 3
DEFAULT_DAILY_CAP = 10
DEFAULT_COOLDOWN_HOURS = 4
# Raffica: piu' di BURST_MAX match sulla stessa regola in BURST_WINDOW
# secondi → la regola si pausa da sola (fail-closed) e riparte solo con
# Hello. Un attacco manda 5 mail, non 200.
BURST_MAX = 5
BURST_WINDOW_SECONDS = 600


def _db_path() -> Path:
    from gigamail.core.data_paths import app_root
    return app_root() / ".rules.db"


class _ClosingConnection(sqlite3.Connection):
    """Come in policy.py: l'uscita dal `with` chiude la connessione,
    non solo commit/rollback — senza, su Windows il file resta lockato
    fino al GC."""

    def __exit__(self, exc_type, exc, tb):
        try:
            return super().__exit__(exc_type, exc, tb)
        finally:
            self.close()


class RuleStore:
    def __init__(self, path: Optional[Path] = None):
        self.path = str(path or _db_path())
        self._init()

    def _conn(self):
        conn = sqlite3.connect(self.path, timeout=10,
                               factory=_ClosingConnection)
        conn.row_factory = sqlite3.Row
        # WAL (set once, kept by the file) and synchronous=NORMAL (per
        # connection): the watcher writes its heartbeat many times a tick,
        # and a full fsync per write stalled a slow Windows disk (CI timed
        # out inside kv_set). Durable across a crash of the process; a
        # power loss can lose the last heartbeat, which is nothing.
        try:
            conn.execute("PRAGMA synchronous=NORMAL")
        except sqlite3.Error:
            pass
        return conn

    def _init(self) -> None:
        with self._conn() as conn:
            try:
                conn.execute("PRAGMA journal_mode=WAL")
            except sqlite3.Error:
                pass
            conn.execute("""
                CREATE TABLE IF NOT EXISTS rules (
                    rule_id           TEXT PRIMARY KEY,
                    account_id        INTEGER NOT NULL,
                    trigger_kind      TEXT NOT NULL,
                    trigger_values    TEXT NOT NULL,
                    reply_style       TEXT NOT NULL DEFAULT '',
                    doc_paths         TEXT NOT NULL DEFAULT '[]',
                    mode              TEXT NOT NULL,
                    first_contact     TEXT NOT NULL DEFAULT 'semi',
                    daily_cap         INTEGER NOT NULL,
                    cooldown_hours    REAL NOT NULL,
                    expires_at        REAL NOT NULL,
                    created_at        REAL NOT NULL,
                    created_by        TEXT NOT NULL,
                    hello_verified_at REAL NOT NULL,
                    paused            INTEGER NOT NULL DEFAULT 0,
                    pause_reason      TEXT,
                    -- 1 = rispondi all'indirizzo scritto NEL CORPO,
                    -- non al mittente. Serve ai portali (idealista,
                    -- immobiliare): li' il From e' un relay e la
                    -- persona vera sta dentro il messaggio. Default 0:
                    -- l'indirizzamento fisso resta la norma.
                    reply_to_body_address INTEGER NOT NULL DEFAULT 0,
                    -- copie fisse e allegati fissi della regola: i
                    -- secondi sono NOMI di file registrati
                    -- nell'identity, risolti al momento della bozza e
                    -- mostrati nell'anteprima che l'umano approva.
                    cc                TEXT NOT NULL DEFAULT '[]',
                    attachments       TEXT NOT NULL DEFAULT '[]'
                )
            """)
            # Ogni mail che una regola ha guardato, con l'esito: e' insieme
            # l'idempotenza del watcher (mai due bozze per la stessa mail),
            # il contatore del tetto giornaliero, il cooldown per mittente e
            # la finestra del rilevatore di raffica.
            conn.execute("""
                CREATE TABLE IF NOT EXISTS handled (
                    rule_id    TEXT NOT NULL,
                    account_id INTEGER NOT NULL,
                    message_id TEXT NOT NULL,
                    sender     TEXT NOT NULL DEFAULT '',
                    status     TEXT NOT NULL,
                    reason     TEXT,
                    request_id TEXT,
                    ts         REAL NOT NULL,
                    PRIMARY KEY (rule_id, message_id)
                )
            """)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS ix_handled_rule_ts"
                " ON handled (rule_id, ts)")
            # The people a rule has answered: a reply from one of them
            # belongs to that rule, whatever the trigger says. A lead
            # from the site form was answered; the person wrote back from
            # her own address, and no rule matched her.
            conn.execute("""
                CREATE TABLE IF NOT EXISTS contacts (
                    rule_id    TEXT NOT NULL,
                    account_id INTEGER NOT NULL,
                    address    TEXT NOT NULL,
                    ts         REAL NOT NULL,
                    PRIMARY KEY (rule_id, address)
                )
            """)
            # feedback dell'umano per "rifiuta e riprova con modifica"
            cols = {r[1] for r in conn.execute("PRAGMA table_info(handled)")}
            if "feedback" not in cols:
                conn.execute("ALTER TABLE handled ADD COLUMN feedback TEXT")
            # When the mail ARRIVED: the burst guard counts by this, not by
            # when the watcher got to it (a night's backlog read in one
            # tick is not a burst).
            if "received_ts" not in cols:
                conn.execute("ALTER TABLE handled ADD COLUMN received_ts REAL")
            # The folder the rule was reading when it met the mail: an IMAP
            # number is a mail's own only inside its folder, and the rule's
            # folder can be changed afterwards.
            if "folder" not in cols:
                conn.execute("ALTER TABLE handled ADD COLUMN folder TEXT")
            cols = {r[1] for r in conn.execute("PRAGMA table_info(rules)")}
            if "reply_to_body_address" not in cols:
                conn.execute("ALTER TABLE rules ADD COLUMN"
                             " reply_to_body_address INTEGER NOT NULL"
                             " DEFAULT 0")
            if "cc" not in cols:
                conn.execute("ALTER TABLE rules ADD COLUMN cc TEXT"
                             " NOT NULL DEFAULT '[]'")
            if "attachments" not in cols:
                conn.execute("ALTER TABLE rules ADD COLUMN attachments"
                             " TEXT NOT NULL DEFAULT '[]'")
            # How long the rule lasts, for a renewal: NULL on rules made
            # before it was kept (they were never renewed, so expires_at -
            # created_at is still their length).
            if "expiry_days" not in cols:
                conn.execute("ALTER TABLE rules ADD COLUMN expiry_days REAL")
            # stato piccolo del watcher (es. offset di getUpdates Telegram)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS kv (
                    key   TEXT PRIMARY KEY,
                    value TEXT
                )
            """)

    # ------------------------------------------------------------- rules

    def create(self, *, account_id: int, trigger_kind: str,
               trigger_values: List[str], reply_style: str,
               doc_paths: List[str], mode: str,
               first_contact: str = "semi",
               daily_cap: int = DEFAULT_DAILY_CAP,
               cooldown_hours: float = DEFAULT_COOLDOWN_HOURS,
               expiry_days: float = DEFAULT_EXPIRY_DAYS,
               created_by: str = "unknown",
               hello_verified_at: float = 0.0,
               reply_to_body_address: bool = False,
               cc: Optional[List[str]] = None,
               attachments: Optional[List[str]] = None) -> str:
        """Registra una regola. `hello_verified_at` e' l'istante in cui il
        chiamante ha superato consent.require_human: DEVE essere valorizzato
        (the caller is the CLI or the console, or the executor of an agent
        request that a human just approved at the PC: never a tool call that
        was not approved). Qui e' un dato, non un controllo: il controllo
        sta nel fatto che solo codice con accesso a questo modulo — e al
        prompt OS — puo' arrivarci."""
        if trigger_kind not in TRIGGER_KINDS:
            raise ValueError(f"trigger_kind '{trigger_kind}' non valido")
        if mode not in MODES:
            raise ValueError(f"mode '{mode}' non valido")
        if first_contact not in MODES:
            raise ValueError(f"first_contact '{first_contact}' non valido")
        if not trigger_values:
            raise ValueError("trigger_values vuoto")
        if not hello_verified_at:
            raise ValueError(
                "hello_verified_at mancante: una regola nasce solo dietro "
                "verifica dell'utente fisico (Windows Hello / Touch ID / PIN su Linux)")
        rule_id = "rule_" + secrets.token_hex(4)
        now = time.time()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO rules (rule_id, account_id, trigger_kind,"
                " trigger_values, reply_style, doc_paths, mode, first_contact,"
                " daily_cap, cooldown_hours, expires_at, created_at,"
                " created_by, hello_verified_at, reply_to_body_address,"
                " cc, attachments, expiry_days)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (rule_id, int(account_id), trigger_kind,
                 json.dumps(trigger_values, ensure_ascii=False),
                 reply_style, json.dumps(doc_paths, ensure_ascii=False),
                 mode, first_contact, int(daily_cap), float(cooldown_hours),
                 now + expiry_days * 86400, now, created_by,
                 float(hello_verified_at), 1 if reply_to_body_address else 0,
                 json.dumps(cc or [], ensure_ascii=False),
                 json.dumps(attachments or [], ensure_ascii=False),
                 float(expiry_days)),
            )
        return rule_id

    @staticmethod
    def _row_to_rule(row) -> Dict[str, Any]:
        d = dict(row)
        d["trigger_values"] = json.loads(d["trigger_values"])
        d["doc_paths"] = json.loads(d["doc_paths"])
        d["paused"] = bool(d["paused"])
        d["reply_to_body_address"] = bool(d.get("reply_to_body_address", 0))
        d["cc"] = json.loads(d.get("cc") or "[]")
        d["attachments"] = json.loads(d.get("attachments") or "[]")
        now = time.time()
        days = d.get("expiry_days") or round((d["expires_at"] - d["created_at"]) / 86400)
        d["expiry_days"] = max(1, days)
        d["expired"] = now > d["expires_at"]
        d["expiring"] = (not d["expired"]
                         and d["expires_at"] - now <= EXPIRY_WARNING_DAYS * 86400)
        return d

    def get(self, rule_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM rules WHERE rule_id=?", (rule_id,)).fetchone()
        return self._row_to_rule(row) if row else None

    def list_all(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM rules ORDER BY created_at DESC").fetchall()
        return [self._row_to_rule(r) for r in rows]

    def active(self) -> List[Dict[str, Any]]:
        """Regole che il watcher deve considerare: non in pausa, non scadute."""
        now = time.time()
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM rules WHERE paused=0 AND expires_at > ?"
                " ORDER BY created_at", (now,)).fetchall()
        return [self._row_to_rule(r) for r in rows]

    def record_contact(self, rule_id: str, account_id: int, address: str) -> None:
        """The rule answered (or drafted an answer to) this person."""
        address = (address or "").strip().lower()
        if not address or "@" not in address:
            return
        with self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO contacts (rule_id, account_id, address, ts)"
                " VALUES (?,?,?,?)", (rule_id, int(account_id), address, time.time()))

    def is_contact(self, rule_id: str, address: str) -> bool:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM contacts WHERE rule_id=? AND address=? LIMIT 1",
                (rule_id, (address or "").strip().lower())).fetchone()
        return row is not None

    def pause(self, rule_id: str, reason: str = "") -> bool:
        """Mettere in pausa e' sempre lecito, da chiunque: riduce l'autonomia.
        E' riattivare che richiede l'umano."""
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE rules SET paused=1, pause_reason=? WHERE rule_id=?",
                (reason or None, rule_id))
            return cur.rowcount == 1

    def resume(self, rule_id: str, hello_verified_at: float) -> bool:
        """Riattivazione: come la creazione, solo dietro verifica umana."""
        if not hello_verified_at:
            raise ValueError("hello_verified_at mancante")
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE rules SET paused=0, pause_reason=NULL,"
                " hello_verified_at=? WHERE rule_id=?",
                (float(hello_verified_at), rule_id))
            return cur.rowcount == 1

    def renew(self, rule_id: str, hello_verified_at: float) -> Optional[float]:
        """Another period of the rule's own length from now, behind the
        same human check as its creation: renewing is approving again.
        Returns the new expiry, None when the rule does not exist. A
        paused rule stays paused: renewing is not resuming."""
        if not hello_verified_at:
            raise ValueError("hello_verified_at missing")
        rule = self.get(rule_id)
        if not rule:
            return None
        expires_at = time.time() + float(rule["expiry_days"]) * 86400
        with self._conn() as conn:
            conn.execute(
                "UPDATE rules SET expires_at=?, expiry_days=?, hello_verified_at=?"
                " WHERE rule_id=?",
                (expires_at, float(rule["expiry_days"]), float(hello_verified_at), rule_id))
        return expires_at

    EDITABLE = ("trigger_kind", "trigger_values", "reply_style", "doc_paths",
                "mode", "first_contact", "daily_cap", "cooldown_hours",
                "attachments", "cc", "reply_to_body_address")

    def update(self, rule_id: str, hello_verified_at: float, **fields) -> bool:
        """Changes what a rule does, behind the same human check as its
        creation: another instruction, trigger, document or limit is
        another pre-approval. The rule keeps its id, its expiry and its
        state (active, paused, expired); the mails it handled stay
        handled. Returns False for an unknown rule."""
        if not hello_verified_at:
            raise ValueError("hello_verified_at missing")
        unknown = [k for k in fields if k not in self.EDITABLE]
        if unknown:
            raise ValueError(f"not editable: {', '.join(unknown)}")
        if fields.get("trigger_kind", TRIGGER_KINDS[0]) not in TRIGGER_KINDS:
            raise ValueError(f"trigger_kind '{fields['trigger_kind']}' non valido")
        for key in ("mode", "first_contact"):
            if fields.get(key, MODES[0]) not in MODES:
                raise ValueError(f"{key} '{fields[key]}' non valido")
        if "trigger_values" in fields and not fields["trigger_values"]:
            raise ValueError("trigger_values vuoto")
        sets, vals = [], []
        for key, value in fields.items():
            if key in ("trigger_values", "doc_paths", "attachments", "cc"):
                value = json.dumps(list(value or []), ensure_ascii=False)
            elif key == "daily_cap":
                value = int(value)
            elif key == "cooldown_hours":
                value = float(value)
            elif key == "reply_to_body_address":
                value = 1 if value else 0
            sets.append(f"{key}=?")
            vals.append(value)
        sets.append("hello_verified_at=?")
        vals.append(float(hello_verified_at))
        vals.append(rule_id)
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE rules SET " + ", ".join(sets) + " WHERE rule_id=?", vals)
            return cur.rowcount == 1

    def delete(self, rule_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM rules WHERE rule_id=?", (rule_id,))
            conn.execute("DELETE FROM handled WHERE rule_id=?", (rule_id,))
            return cur.rowcount == 1

    # ----------------------------------------------------------- handled

    # 'matched' e' uno stato di passaggio: viene scritto all'inizio del
    # giro e sostituito appena la bozza c'e'. Se resta, il processo e'
    # morto a meta' — PC spento, watcher riavviato — e la mail non va
    # persa per sempre solo perche' era in mano a qualcuno che non c'e'
    # piu'. Oltre questa soglia si rilavora.
    MATCHED_ORFANO_SECONDI = 1800

    def already_handled(self, rule_id: str, message_id: str) -> bool:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT status, ts FROM handled WHERE rule_id=? AND message_id=?",
                (rule_id, str(message_id))).fetchone()
        if row is None:
            return False
        if row["status"] == "matched" and (
                time.time() - float(row["ts"] or 0)
                > self.MATCHED_ORFANO_SECONDI):
            return False
        return True

    @staticmethod
    def _folder_read(trigger_kind, trigger_values) -> str:
        """The folder a rule reads: its own for a folder rule, the inbox
        for a rule on senders."""
        if trigger_kind != "folder":
            return "inbox"
        try:
            values = json.loads(trigger_values or "[]")
        except (TypeError, ValueError):
            values = []
        return str(values[0]) if values else "inbox"

    def record(self, rule_id: str, account_id: int, message_id: str,
               sender: str, status: str, reason: str = "",
               request_id: str = "", received_ts: Optional[float] = None,
               folder: Optional[str] = None) -> None:
        """What a rule did with a mail. The folder is the one the rule
        reads at this moment, kept from the first time the mail is
        recorded: changing the rule's folder later does not move it."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT received_ts, folder FROM handled WHERE rule_id=? AND message_id=?",
                (rule_id, str(message_id))).fetchone()
            if received_ts is None:
                received_ts = row["received_ts"] if row else None
            if folder is None:
                folder = row["folder"] if row else None
            if folder is None:
                rule = conn.execute(
                    "SELECT trigger_kind, trigger_values FROM rules WHERE rule_id=?",
                    (rule_id,)).fetchone()
                if rule:
                    folder = self._folder_read(rule["trigger_kind"], rule["trigger_values"])
            conn.execute(
                "INSERT OR REPLACE INTO handled (rule_id, account_id,"
                " message_id, sender, status, reason, request_id, ts, received_ts, folder)"
                " VALUES (?,?,?,?,?,?,?,?,?,?)",
                (rule_id, int(account_id), str(message_id),
                 (sender or "").lower(), status, reason or None,
                 request_id or None, time.time(), received_ts, folder))

    def set_status(self, rule_id: str, message_id: str, status: str,
                   reason: str = "") -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE handled SET status=?, reason=?, ts=?"
                " WHERE rule_id=? AND message_id=?",
                (status, reason or None, time.time(), rule_id, str(message_id)))

    def get_handled(self, rule_id: str, message_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM handled WHERE rule_id=? AND message_id=?",
                (rule_id, str(message_id))).fetchone()
        return dict(row) if row else None

    def find_by_request(self, request_id: str) -> Optional[Dict[str, Any]]:
        """La riga handled che ha generato una certa richiesta di
        approvazione: serve per tradurre un "approva req_x" arrivato da
        Telegram nella mail e nella regola a cui appartiene."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM handled WHERE request_id=?",
                (request_id,)).fetchone()
        return dict(row) if row else None

    def replies_to(self, message_id: str) -> List[Dict[str, Any]]:
        """Every handled row for one mail, whatever drafted the reply: a
        rule, a reply asked from Telegram, the video-call link. One mail
        deserves one reply, and each path checks here before drafting
        (core.reply_guard)."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM handled WHERE message_id=? ORDER BY ts",
                (str(message_id),)).fetchall()
        return [dict(r) for r in rows]

    def request_retry(self, rule_id: str, message_id: str, feedback: str) -> None:
        """L'umano ha rifiutato la bozza e chiesto una modifica: la mail
        torna in coda con il feedback, e il watcher la rifa' al prossimo
        giro (process_retries) — ripassando dal gate."""
        with self._conn() as conn:
            conn.execute(
                "UPDATE handled SET status='retry', reason=NULL, feedback=?,"
                " ts=? WHERE rule_id=? AND message_id=?",
                (feedback, time.time(), rule_id, str(message_id)))

    def retries(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM handled WHERE status='retry'").fetchall()
        return [dict(r) for r in rows]

    def kv_get(self, key: str, default: str = "") -> str:
        with self._conn() as conn:
            row = conn.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return row["value"] if row and row["value"] is not None else default

    def kv_set(self, key: str, value: str) -> None:
        with self._conn() as conn:
            conn.execute("INSERT OR REPLACE INTO kv (key, value) VALUES (?,?)",
                         (key, str(value)))

    def kv_raise(self, key: str, value: int) -> None:
        """Set a number, never lowering it, in one statement: two processes
        moving the same mark forward cannot take it back."""
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO kv (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE"
                " SET value = CAST(MAX(CAST(kv.value AS INTEGER), CAST(excluded.value AS INTEGER)) AS TEXT)",
                (key, str(int(value))))

    def kv_set_many(self, values: Dict[str, str]) -> None:
        """Several keys in one transaction: one commit, not one per key."""
        with self._conn() as conn:
            conn.executemany("INSERT OR REPLACE INTO kv (key, value) VALUES (?,?)",
                             [(k, str(v)) for k, v in values.items()])

    def kv_keys(self, prefix: str) -> List[str]:
        """Keys starting with `prefix`, in key order."""
        like = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        with self._conn() as conn:
            rows = conn.execute("SELECT key FROM kv WHERE key LIKE ? ESCAPE '\\'"
                                " ORDER BY key", (like + "%",)).fetchall()
        return [r["key"] for r in rows]

    def kv_delete(self, key: str) -> bool:
        """Remove a key; True when this call removed it, so two readers of a
        queue never both take the same entry."""
        with self._conn() as conn:
            return conn.execute("DELETE FROM kv WHERE key=?", (key,)).rowcount > 0

    def pending_requests(self, rule_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Le mail per cui esiste una richiesta di approvazione creata dal
        watcher e non ancora conclusa (semi in attesa dell'umano)."""
        q = ("SELECT * FROM handled WHERE status='awaiting_approval'"
             " AND request_id IS NOT NULL")
        args: tuple = ()
        if rule_id:
            q += " AND rule_id=?"
            args = (rule_id,)
        with self._conn() as conn:
            rows = conn.execute(q, args).fetchall()
        return [dict(r) for r in rows]

    # Contatori per le barriere che hanno bisogno di memoria: il tetto
    # giornaliero conta le risposte USCITE, il cooldown guarda l'ultima
    # risposta allo stesso mittente, la raffica conta i MATCH (qualunque
    # esito: e' il volume in ingresso che segnala l'attacco).

    def sent_today(self, rule_id: str) -> int:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM handled WHERE rule_id=?"
                " AND status='sent' AND ts > ?",
                (rule_id, time.time() - 86400)).fetchone()
        return int(row["n"]) if row else 0

    def last_reply_to(self, rule_id: str, sender: str) -> Optional[float]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT MAX(ts) AS t FROM handled WHERE rule_id=? AND sender=?"
                " AND status IN ('sent','awaiting_approval')",
                (rule_id, (sender or "").lower())).fetchone()
        return float(row["t"]) if row and row["t"] else None

    def matches_since(self, rule_id: str, since_ts: float) -> int:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM handled WHERE rule_id=? AND ts > ?",
                (rule_id, since_ts)).fetchone()
        return int(row["n"]) if row else 0

    def matches_received_between(self, rule_id: str, lo: float, hi: float) -> int:
        """Mails of this rule that ARRIVED in [lo, hi]: the burst window
        by arrival, so six mails spread over a night are six mails, not
        a burst, however many the watcher reads in one tick."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM handled WHERE rule_id=?"
                " AND received_ts IS NOT NULL AND received_ts >= ? AND received_ts <= ?",
                (rule_id, lo, hi)).fetchone()
        return int(row["n"]) if row else 0

    def has_request_for(self, account_id: int, message_id: str,
                        folder: str = "") -> bool:
        """Did a rule turn this mail into a request to approve, or answer
        it? Such a mail already has its own notification.

        `folder` is for IMAP, where a mail's number is its own only inside
        its folder: number 42 of the inbox and number 42 of another folder
        are two mails. The folder is the one written with the request. A
        row from before it was written goes by the folder its rule reads
        now, and one with no rule behind it (a reply asked from an alert)
        is about the inbox."""
        if not message_id:
            return False
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT h.folder, r.trigger_kind, r.trigger_values FROM handled h"
                " LEFT JOIN rules r ON r.rule_id = h.rule_id"
                " WHERE h.account_id=? AND h.message_id=?"
                " AND (h.status='sent' OR COALESCE(h.request_id, '') <> '')",
                (int(account_id), str(message_id))).fetchall()
        if not folder:
            return bool(rows)
        wanted = folder.strip().casefold()
        for row in rows:
            read = row["folder"] or self._folder_read(row["trigger_kind"], row["trigger_values"])
            if read.strip().casefold() == wanted:
                return True
        return False

    def ever_replied_to(self, sender: str, account_id: int) -> bool:
        """Il mittente ha gia' ricevuto una risposta approvata (da qualunque
        regola di questo account)? Serve a first_contact: il primo messaggio
        di un mittente nuovo passa sempre dall'umano; dai successivi in poi
        la fiducia e' progressiva."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM handled WHERE account_id=? AND sender=?"
                " AND status='sent' LIMIT 1",
                (int(account_id), (sender or "").lower())).fetchone()
        return row is not None


_store: Optional[RuleStore] = None
_store_lock = threading.Lock()


def store() -> RuleStore:
    """The shared store, built once. On a fresh profile the backend's
    watcher guard and the console's first requests ask for it at the same
    moment: without the lock each built its own RuleStore on the same new
    rules.db. The likely cause of a GET /onboarding that answered 500 in
    the desktop build (26/10), when the first-run guide did not open."""
    global _store
    if _store is None:
        with _store_lock:
            if _store is None:
                _store = RuleStore()
    return _store


def set_store(new_store: RuleStore) -> None:
    """Usata dai test per isolare il database."""
    global _store
    _store = new_store
