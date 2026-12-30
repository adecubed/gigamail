"""
imap_client.py — Lettura e invio mail via IMAP/SMTP.
Discovery automatica cartelle IMAP. Compatibile con Aruba, Gmail, Outlook,
Libero, custom.
"""
import email
import email.header
import imaplib
import ipaddress
import logging
import os
import re
import smtplib
import socket
import ssl
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import parsedate_to_datetime
from typing import Any, Dict, Iterator, List, Optional, Tuple

from . import tls
from .addresses import split_addresses
from .html_text import html_to_text

# Alias canonici → nomi IMAP comuni
_FOLDER_ALIASES = {
    "inbox": ["INBOX", "Inbox"],
    "sent": [
        "Sent",
        "SENT",
        "Sent Messages",
        "Sent Items",
        "SentItems",
        "[Gmail]/Sent Mail",
    ],
    "drafts": ["Drafts", "DRAFTS", "Draft", "[Gmail]/Drafts"],
    "trash": [
        "Trash",
        "TRASH",
        "Deleted Items",
        "DeletedItems",
        "Deleted Messages",
        "[Gmail]/Trash",
    ],
    "deleteditems": [
        "Deleted Items",
        "DeletedItems",
        "Trash",
        "TRASH",
        "[Gmail]/Trash",
    ],
    "junk": [
        "Junk",
        "JUNK",
        "Spam",
        "SPAM",
        "INBOX.SPAM",
        "Junk Email",
        "Junk Mail",
        "Bulk Mail",
        "Posta indesiderata",
        "Indesiderata",
        "[Gmail]/Spam",
    ],
    "junkemail": [
        "Junk",
        "Junk Email",
        "Spam",
        "SPAM",
        "INBOX.SPAM",
        "Bulk Mail",
        "Posta indesiderata",
        "Indesiderata",
        "[Gmail]/Spam",
    ],
    "inboxspam": [
        "INBOX.SPAM",
        "Spam",
        "SPAM",
        "Junk",
        "JUNK",
        "Junk Email",
        "[Gmail]/Spam",
    ],
    "spam": [
        "INBOX.SPAM",
        "Spam",
        "SPAM",
        "Junk",
        "JUNK",
        "[Gmail]/Spam",
    ],
    "archive": ["Archive", "ARCHIVE", "All Mail", "[Gmail]/All Mail"],
}

_IMAP_DEBUG = os.environ.get("ADE_MAIL_IMAP_DEBUG", "0") in ("1", "true", "True")
_IMAP_TIMING = os.environ.get("ADE_MAIL_TIMING", "0") in ("1", "true", "True")
_IMAP_CONN_TTL = int(os.environ.get("ADE_MAIL_IMAP_CONN_TTL", "180"))
_IMAP_CONN_CACHE: Dict[Tuple[str, int, str, str], Dict[str, object]] = {}
_IMAP_CONN_CACHE_LOCK = threading.Lock()


def _imap_debug_log(message: str) -> None:
    if _IMAP_DEBUG:
        print(f"[IMAP DEBUG] {message}")


def _imap_timing_log(label: str, started_at: float, extra: str = "") -> None:
    if _IMAP_TIMING:
        elapsed_ms = int((time.perf_counter() - started_at) * 1000)
        suffix = f" {extra}" if extra else ""
        print(f"[IMAP TIMING] {label}={elapsed_ms}ms{suffix}")


def _connection_key(imap_host: str, imap_port: int, email_addr: str, password: str) -> Tuple[str, int, str, str]:
    return (str(imap_host or ""), int(imap_port or 993), str(email_addr or ""), str(password or ""))


def _safe_decode(data: bytes, charset: str = "utf-8") -> str:
    """
    Decodifica bytes provando charset dichiarato -> utf-8 -> latin-1.
    Gestisce charset non standard (es. 'unknown-8bit') che fanno esplodere
    .decode() con LookupError prima ancora di errors='replace'.
    """
    if not isinstance(data, bytes):
        return str(data or "")
    for enc in (charset or "utf-8", "utf-8", "latin-1"):
        try:
            return data.decode(enc, errors="replace")
        except (LookupError, ValueError):
            continue
    return data.decode("latin-1", errors="replace")


def _hdr_str(value) -> str:
    """Coerce un valore header a str: msg.get() puo' restituire
    email.header.Header per header malformati/non-ASCII grezzi."""
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    try:
        return str(value)
    except Exception:
        return ""


def _decode_header(value) -> str:
    parts = email.header.decode_header(_hdr_str(value))
    decoded = []
    for part, charset in parts:
        if isinstance(part, bytes):
            decoded.append(_safe_decode(part, charset))
        else:
            decoded.append(str(part))
    return " ".join(decoded)


def _attachment_name(value) -> str:
    """An attachment's file name, decoded and on one line.

    A long name can be folded over two lines of the header ("Report CR LF
    2026.pdf"), and the compat32 parser keeps the line break inside the
    value. The console asks for an attachment by its name in the URL, and
    a route does not match a path with a line break in it: the open
    answered 404. Unfolding (dropping the CR LF, keeping the space after
    it) gives the name the mail's author wrote, the one the archive's
    parser already returns."""
    return re.sub(r"[\r\n]+", "", _decode_header(value))


def _parse_addr_list(header_val: str) -> list:
    result = []
    for part in (header_val or "").split(","):
        part = part.strip()
        if not part:
            continue
        if "<" in part:
            n = _decode_header(part.split("<")[0].strip())
            a = part.split("<")[-1].strip(">").strip()
        else:
            n = ""
            a = _decode_header(part)
        result.append({"emailAddress": {"name": n, "address": a}})
    return result


def _get_body(msg):
    html_body = ""
    plain_body = ""
    if msg.is_multipart():
        for part in msg.walk():
            ct = part.get_content_type()
            cd = str(part.get("Content-Disposition", ""))
            if "attachment" in cd:
                continue
            if ct == "text/html" and not html_body:
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    html_body = _safe_decode(payload, charset).strip()
            elif ct == "text/plain" and not plain_body:
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    plain_body = _safe_decode(payload, charset).strip()
    else:
        payload = msg.get_payload(decode=True)
        charset = msg.get_content_charset() or "utf-8"
        raw = _safe_decode(payload, charset).strip() if payload else ""
        # The Content-Type says what the body is. Many mailers send a single
        # text/html part that starts with <div>, with no <html> or doctype:
        # read as plain text, the console showed its raw markup.
        if (msg.get_content_type() == "text/html"
                or "<html" in raw.lower() or "<!doctype" in raw.lower()):
            html_body = raw
        else:
            plain_body = raw
    if html_body:
        return html_body, "html"
    return plain_body, "text"
_IMAP_CONNECT_TIMEOUT = 10   # secondi — timeout connessione SSL
_IMAP_MAX_RETRIES     = 2    # tentativi in caso di timeout


# Account che hanno dichiarato un server IMAP con certificato self-signed
# (insecure_tls, opt-in esplicito, lo stesso flag che vale per SMTP). Li
# registra mail_router quando legge le credenziali: tutti gli altri
# verificano il certificato. Prima NESSUNO lo verificava: su una rete
# ostile la password IMAP andava a chiunque si mettesse in mezzo.
_TLS_NON_VERIFICATO: set = set()


def consenti_tls_non_verificato(imap_host: str, imap_port: int, email_addr: str) -> None:
    _TLS_NON_VERIFICATO.add((str(imap_host).lower(), int(imap_port),
                             str(email_addr).lower()))


def loopback_addresses(host: str) -> List[str]:
    """The loopback addresses to connect to when `host` can only be this
    machine, else an empty list.

    Local bridges (Proton Bridge and similar) use a self-signed certificate
    and the traffic never leaves the computer, so their certificate is not
    verified. Only loopback IP literals and the name "localhost" qualify,
    and "localhost" only when every address it resolves to is loopback.
    The caller connects to these addresses, in order, not to the name, so
    a different resolution later cannot send an unverified connection to
    another machine. All of them are kept: "localhost" often resolves to
    ::1 first while the bridge listens only on 127.0.0.1."""
    h = str(host or "").strip().lower().strip("[]")
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        ip = None
    if ip is not None:
        return [str(ip)] if ip.is_loopback else []
    if h != "localhost":
        return []
    try:
        infos = socket.getaddrinfo(h, None, proto=socket.IPPROTO_TCP)
    except OSError:
        return []
    addrs: List[str] = []
    for info in infos:
        a = info[4][0]
        try:
            if not ipaddress.ip_address(a.split("%", 1)[0]).is_loopback:
                return []
        except ValueError:
            return []
        if a not in addrs:
            addrs.append(a)
    return addrs


def _connect_first(open_one, hosts: List[str]):
    """Call open_one(host) for each host until one connects.

    Only a failure to reach the address moves on to the next one; a TLS or
    protocol error is about the server that answered and is raised."""
    last: Optional[OSError] = None
    for h in hosts:
        try:
            return open_one(h)
        except (ssl.SSLError, StartTlsUnavailable, imaplib.IMAP4.error,
                smtplib.SMTPException):
            raise
        except OSError as e:
            last = e
    assert last is not None
    raise last


def _tls_context(imap_host: str, imap_port: int, email_addr: str,
                 local: bool = False) -> ssl.SSLContext:
    """local: the connection goes to a verified loopback address."""
    ctx = tls.client_context()
    if local or (str(imap_host).lower(), int(imap_port),
            str(email_addr).lower()) in _TLS_NON_VERIFICATO:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return ctx


class StartTlsUnavailable(ConnectionError):
    """The server speaks plain IMAP and does not offer STARTTLS."""


def _open_starttls(imap_host: str, imap_port: int, ctx: ssl.SSLContext) -> imaplib.IMAP4:
    conn = imaplib.IMAP4(imap_host, imap_port)
    if "STARTTLS" not in conn.capabilities:
        # No TLS, no login, no retry: the server will not change its mind.
        _close_conn_safely(conn)
        raise StartTlsUnavailable(
            f"{imap_host}:{imap_port} does not offer TLS (no STARTTLS)")
    try:
        conn.starttls(ssl_context=ctx)
    except (ssl.SSLError, imaplib.IMAP4.abort):
        # A dropped connection is temporary: let _connect retry it.
        _close_conn_safely(conn)
        raise
    except imaplib.IMAP4.error as e:
        # STARTTLS refused by the server. No TLS, no login: the password
        # never goes out in clear.
        _close_conn_safely(conn)
        raise StartTlsUnavailable(
            f"{imap_host}:{imap_port} does not offer TLS (no STARTTLS): {e}") from e
    return conn


def _open_tls(imap_host: str, imap_port: int, ctx: ssl.SSLContext) -> imaplib.IMAP4:
    """Open an encrypted IMAP connection before any login.

    993 is implicit TLS and 143 is STARTTLS. On any other port (Proton
    Bridge uses 1143 with STARTTLS by default) try implicit TLS first and,
    if the server answers in plain text, upgrade with STARTTLS."""
    if int(imap_port) == 143:
        return _open_starttls(imap_host, imap_port, ctx)
    try:
        return imaplib.IMAP4_SSL(imap_host, imap_port, ssl_context=ctx)
    except ssl.SSLCertVerificationError:
        raise
    except ssl.SSLError as e:
        if int(imap_port) == 993 or "WRONG_VERSION_NUMBER" not in str(e).upper():
            raise
        _imap_debug_log(f"{imap_host}:{imap_port} answered in plain text, trying STARTTLS")
        return _open_starttls(imap_host, imap_port, ctx)


class CertificatoNonValido(ConnectionError):
    """Il server IMAP ha presentato un certificato che non si verifica."""


def _connect(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    timeout: int = _IMAP_CONNECT_TIMEOUT,
) -> imaplib.IMAP4_SSL:
    """
    Apre connessione IMAP con timeout esplicito e retry automatico.
    Evita hang da WinError 10060 quando il server non risponde.
    """
    started = time.perf_counter()
    last_exc: Optional[Exception] = None

    for attempt in range(1, _IMAP_MAX_RETRIES + 1):
        try:
            local_addrs = loopback_addresses(imap_host)
            ctx = _tls_context(imap_host, imap_port, email_addr,
                               local=bool(local_addrs))

            # Imposta timeout a livello socket PRIMA della connessione SSL
            # per evitare hang su server lenti o irraggiungibili
            import socket as _socket
            old_timeout = _socket.getdefaulttimeout()
            _socket.setdefaulttimeout(timeout)
            try:
                conn = _connect_first(lambda h, c=ctx: _open_tls(h, imap_port, c),
                                      local_addrs or [imap_host])
            finally:
                _socket.setdefaulttimeout(old_timeout)

            conn.socket().settimeout(timeout)
            conn.login(email_addr, password)
            _imap_timing_log("connect_login", started, f"email={email_addr} attempt={attempt}")
            return conn

        except ssl.SSLCertVerificationError as e:
            # Non si ritenta: il certificato non cambia fra un tentativo e
            # l'altro, e la password non deve partire verso quel server.
            raise CertificatoNonValido(
                f"certificato TLS di {imap_host}:{imap_port} non valido "
                f"({e.verify_message or e}). Se il server e' tuo e usa un "
                f"certificato self-signed: gigamail accounts tls <id> "
                f"--insecure (chiede Windows Hello / Touch ID / PIN su Linux)") from e
        except StartTlsUnavailable:
            raise
        except (TimeoutError, OSError, imaplib.IMAP4.error) as e:
            last_exc = e
            _imap_debug_log(f"_connect attempt {attempt}/{_IMAP_MAX_RETRIES} failed: {e} ({email_addr})")
            if attempt < _IMAP_MAX_RETRIES:
                time.sleep(1)  # breve pausa prima del retry

    raise ConnectionError(
        f"IMAP connection failed after {_IMAP_MAX_RETRIES} attempts "
        f"({email_addr}@{imap_host}:{imap_port}): {last_exc}"
    )


def _close_conn_safely(conn: Optional[imaplib.IMAP4_SSL]) -> None:
    if not conn:
        return
    try:
        conn.logout()
    except Exception:
        try:
            conn.shutdown()
        except Exception:
            pass


def _shutdown_socket(conn: Optional[imaplib.IMAP4]) -> None:
    """Shut the connection's socket down without closing it, so a read
    blocked in another thread fails at once. The plain-socket shutdown is
    called on purpose: SSLSocket.shutdown also drops the TLS object that
    the blocked thread is still using."""
    sock = getattr(conn, "sock", None)
    if sock is None:
        return
    try:
        socket.socket.shutdown(sock, socket.SHUT_RDWR)
    except (OSError, ValueError):
        pass


@contextmanager
def abort_after(conn: imaplib.IMAP4,
                seconds: Optional[float]) -> Iterator[threading.Event]:
    """Shut `conn`'s socket down if the block is still running after
    `seconds` (None: never). Yields an Event that is set when it happened.

    The socket timeout set by _connect bounds each recv, not a command: a
    server that keeps sending a few bytes now and then holds a FETCH open
    for as long as it likes, and the caller with it. Shutting the socket
    down from a timer thread makes the blocked read fail, so the caller
    gets an exception instead of waiting forever."""
    fired = threading.Event()
    if seconds is None:
        yield fired
        return

    def _cut() -> None:
        fired.set()
        _shutdown_socket(conn)

    timer = threading.Timer(max(0.0, float(seconds)), _cut)
    timer.daemon = True
    timer.start()
    try:
        yield fired
    finally:
        timer.cancel()


def _is_connection_alive(conn: Optional[imaplib.IMAP4_SSL]) -> bool:
    if not conn:
        return False
    try:
        typ, _ = conn.noop()
        return typ == "OK"
    except Exception:
        return False


def _prune_imap_cache() -> None:
    now = time.time()
    stale_keys: List[Tuple[str, int, str, str]] = []
    for key, entry in list(_IMAP_CONN_CACHE.items()):
        last_used = float(entry.get("last_used", 0) or 0)
        conn = entry.get("conn")
        if now - last_used > _IMAP_CONN_TTL:
            stale_keys.append(key)
            _close_conn_safely(conn if isinstance(conn, imaplib.IMAP4) else None)
    for key in stale_keys:
        _IMAP_CONN_CACHE.pop(key, None)


def _acquire_connection(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    force_new: bool = False,
) -> Tuple[Tuple[str, int, str, str], imaplib.IMAP4_SSL]:
    key = _connection_key(imap_host, imap_port, email_addr, password)
    # imaplib non e thread-safe: condividere lo stesso socket tra richieste
    # parallele provoca risposte interleaved, LOGOUT inattesi e socket EOF.
    # Qui privilegiamo stabilita e isolamento: ogni operazione usa una
    # connessione dedicata.
    conn = _connect(imap_host, imap_port, email_addr, password)
    _imap_debug_log(f"acquire_connection isolated-login email={email_addr} host={imap_host}:{imap_port}")
    return key, conn


def _release_connection(conn_key: Tuple[str, int, str, str], conn: Optional[imaplib.IMAP4_SSL], mark_bad: bool = False) -> None:
    _close_conn_safely(conn if isinstance(conn, imaplib.IMAP4) else None)


def _extract_mailbox_name_from_list_line(decoded: str) -> str:
    """
    Estrae il nome mailbox da una riga IMAP LIST.
    Gestisce sia formati tipo:
      (\\HasNoChildren) "/" "Sent"
    sia formati tipo:
      (\\HasNoChildren \\Junk) "." INBOX.SPAM
    """
    text = str(decoded or "").strip()
    if not text:
        return ""

    # Togli il blocco flags iniziale.
    after_flags = re.sub(r"^\([^)]*\)\s*", "", text).strip()
    if not after_flags:
        return ""

    # Rimuovi il delimitatore (spesso "." o "/"), quotato o non quotato.
    if after_flags.startswith('"'):
        end_quote = after_flags.find('"', 1)
        if end_quote != -1:
            after_flags = after_flags[end_quote + 1 :].strip()
    else:
        parts = after_flags.split(None, 1)
        if len(parts) == 2:
            after_flags = parts[1].strip()

    mailbox = after_flags.strip()
    if mailbox.startswith('"') and mailbox.endswith('"') and len(mailbox) >= 2:
        mailbox = mailbox[1:-1]
    return mailbox.strip()


def _list_folders(conn: imaplib.IMAP4_SSL) -> List[str]:
    """Elenca tutte le cartelle IMAP reali del server."""
    try:
        _, folders = conn.list()
        names: List[str] = []
        for f in folders:
            if not f:
                continue
            decoded = f.decode("utf-8", errors="replace") if isinstance(f, bytes) else str(f)
            name = _extract_mailbox_name_from_list_line(decoded)
            if name:
                names.append(name)
        return names
    except Exception:
        return []


def _list_folder_entries(conn: imaplib.IMAP4_SSL) -> List[Dict[str, str]]:
    """
    Restituisce una vista più ricca delle mailbox IMAP:
    - name: nome cartella
    - raw: riga LIST completa
    - flags: blocco flag/attribute se presente
    """
    try:
        _, folders = conn.list()
        entries: List[Dict[str, str]] = []
        for item in folders or []:
            if not item:
                continue
            decoded = item.decode("utf-8", errors="replace") if isinstance(item, bytes) else str(item)
            name = _extract_mailbox_name_from_list_line(decoded)
            flags_match = re.match(r"\(([^)]*)\)", decoded)
            flags = flags_match.group(1) if flags_match else ""
            entries.append({"name": name, "raw": decoded, "flags": flags})
        return entries
    except Exception:
        return []


def _special_use_tokens_for_key(key: str) -> List[str]:
    mapping = {
        "junk": ["\\junk", "\\spam"],
        "junkemail": ["\\junk", "\\spam"],
        "trash": ["\\trash"],
        "deleteditems": ["\\trash"],
        "sent": ["\\sent"],
        "drafts": ["\\drafts"],
        "archive": ["\\archive", "\\all"],
        "inbox": ["\\inbox"],
    }
    return mapping.get(key, [])


def _uid_search(conn: imaplib.IMAP4_SSL, *criteria: str) -> List[bytes]:
    try:
        typ, data = conn.uid("search", "UTF-8", *criteria)
        if typ != "OK" or not data or not data[0]:
            return []
        return data[0].split()
    except Exception:
        pass
    # Fallback senza charset (alcuni server non supportano UTF-8 search)
    try:
        typ, data = conn.uid("search", None, *criteria)
        if typ != "OK" or not data or not data[0]:
            return []
        return data[0].split()
    except Exception:
        return []

def get_all_uids(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    folder: str = "INBOX",
) -> List[str]:
    """Ritorna tutti gli UID della cartella usando fetch sequenziale su range completo."""
    # Forza connessione fresca — il pool può avere stato stale
    conn_key, conn = _acquire_connection(imap_host, imap_port, email_addr, password)
    try:
        conn.check()
    except Exception:
        _release_connection(conn_key, conn, mark_bad=True)
        conn_key, conn = _acquire_connection(imap_host, imap_port, email_addr, password)
    bad_conn = False
    try:
        folder_str = f'"{folder}"' if " " in folder else folder
        typ, select_data = conn.select(folder_str, readonly=True)
        print(f"[IMAP get_all_uids] SELECT {folder_str} → typ={typ} data={select_data}")
        if typ != "OK":
            return []

        # Numero totale messaggi dalla risposta SELECT
        try:
            total = int(select_data[0].decode()) if select_data and select_data[0] else 0
        except Exception:
            total = 0

        if total == 0:
            return []

        print(f"[IMAP get_all_uids] {folder}: {total} messaggi totali")

        # Fetch UID di tutti i messaggi per sequence range 1:*
        # Più affidabile di SEARCH ALL su server che limitano i risultati
        all_uids = []
        BATCH = 500
        for start in range(1, total + 1, BATCH):
            end = min(start + BATCH - 1, total)
            try:
                typ2, data2 = conn.fetch(f"{start}:{end}", "(UID)")
                if typ2 != "OK" or not data2:
                    continue
                for item in data2:
                    if not item or item == b")":
                        continue
                    raw = item.decode("utf-8", errors="replace") if isinstance(item, bytes) else str(item)
                    m = re.search(r"UID\s+(\d+)", raw, re.IGNORECASE)
                    if m:
                        all_uids.append(m.group(1))
            except Exception as e:
                print(f"[IMAP get_all_uids] batch {start}:{end} error: {e}")
                continue

        print(f"[IMAP get_all_uids] {folder}: {len(all_uids)} UID recuperati")
        return all_uids

    except Exception as e:
        bad_conn = True
        print(f"[IMAP get_all_uids] error: {e}")
        return []
    finally:
        _release_connection(conn_key, conn, mark_bad=bad_conn)


def fetch_messages_by_uids(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    uids: List[str],
    folder: str = "INBOX",
) -> List[Dict]:
    """Fetcha headers di una lista di UID. Usato per indicizzazione batch."""
    if not uids:
        return []
    conn_key, conn = _acquire_connection(imap_host, imap_port, email_addr, password)
    bad_conn = False
    try:
        conn.select(f'"{folder}"' if " " in folder else folder)
        results = []
        for uid in uids:
            try:
                _, msg_data = _uid_fetch(conn, uid, "(RFC822.HEADER)")
                if not msg_data or not msg_data[0] or not isinstance(msg_data[0], tuple):
                    continue
                raw = msg_data[0][1]
                msg = email.message_from_bytes(raw)
                from_raw = _hdr_str(msg.get("From", ""))
                name = _decode_header(from_raw.split("<")[0].strip())
                addr = (
                    from_raw.split("<")[1].rstrip(">").strip()
                    if "<" in from_raw
                    else from_raw.strip()
                )
                body, body_type = _get_body(msg)
                preview = (html_to_text(body) if body_type == "html"
                           else re.sub(r"\s+", " ", body or "").strip())[:500]
                results.append({
                    "id": uid,
                    "subject": _decode_header(msg.get("Subject", "")),
                    "from": {"emailAddress": {"name": name, "address": addr}},
                    "toRecipients": _parse_addr_list(_decode_header(msg.get("To", ""))),
                    "receivedDateTime": msg.get("Date", ""),
                    "bodyPreview": preview,
                    "folder": folder,
                    "isRead": True,
                })
            except Exception:
                continue
        return results
    except Exception:
        bad_conn = True
        return []
    finally:
        _release_connection(conn_key, conn, mark_bad=bad_conn)


_IMAP_DATE_BATCH_SIZE = 500


# A folder up to this many messages is listed whole. A larger one is read
# by its recent mail only: the server answers a listing with every UID on
# one line, and for a very large folder that line is megabytes long, slow to
# sort, and past what imaplib accepts (see _IMAP_MAX_LINE).
_IMAP_WHOLE_FOLDER_MAX = 2000
# How far back to look for the newest mail of a large folder, in days: the
# next window is tried only when the one before holds too few messages.
_IMAP_RECENT_WINDOWS = (30, 180, 730)
_IMAP_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
                "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
# imaplib refuses a response line longer than its _MAXLINE (1 MB): the UID
# list of a folder with some 110,000 messages. The whole listing is now the
# last resort for a large folder, but when it is needed it must not fail.
_IMAP_MAX_LINE = 10 * 1024 * 1024
if getattr(imaplib, "_MAXLINE", 0) < _IMAP_MAX_LINE:
    imaplib._MAXLINE = _IMAP_MAX_LINE


def _imap_date(day) -> str:
    """A date as IMAP search keys want it (05-Nov-2026), in any locale."""
    return f"{day.day:02d}-{_IMAP_MONTHS[day.month - 1]}-{day.year}"


def _imap_transport_broke(e: Exception) -> bool:
    """Whether an imaplib error means the connection can no longer be used
    (dropped, or a response cut short), not that the server said no."""
    return isinstance(e, imaplib.IMAP4.abort) or "got more than" in str(e)


def _uid_recent_ids(conn: imaplib.IMAP4_SSL, top: int,
                    total: Optional[int] = None,
                    skip_deleted: bool = False) -> List[bytes]:
    """
    Prova a ottenere direttamente gli UID più recenti con SORT.
    Senza SORT, ordina gli UID usando solo le intestazioni Date, a batch.
    Gli UID indicano l'ordine di inserimento nella cartella, non la data:
    una vecchia mail importata non deve nascondere una risposta recente.

    `total` is how many messages the selected folder holds. A large folder
    is asked for the mail sent in the last weeks only, then months, then
    two years: its whole listing made a large inbox unreadable (the
    answer was refused past 1 MB, or the server took longer to sort it
    than the connection waits). The windows are by Date header, the same
    key the order uses, so the newest N of a window that holds N are the
    newest N of the folder and every page keeps the same order.

    `skip_deleted`: leave out the messages marked \\Deleted (the Drafts
    folder: an older version of a draft that the server could only mark,
    see _remove_uids, must not come back as a draft of its own).
    """
    if top <= 0:
        return []
    dates: Dict[bytes, float] = {}
    live = " UNDELETED" if skip_deleted else ""
    if total is not None and total > _IMAP_WHOLE_FOLDER_MAX:
        today = datetime.now(timezone.utc).date()
        for days in _IMAP_RECENT_WINDOWS:
            since = _imap_date(today - timedelta(days=days))
            ids = _uids_newest_first(conn, f"SENTSINCE {since}{live}", dates)
            if len(ids) >= top:
                return ids[:top]
    return _uids_newest_first(conn, "UNDELETED" if skip_deleted else "ALL", dates)[:top]


def _is_drafts_folder(requested: str, resolved: str) -> bool:
    drafts = {name.lower() for name in _FOLDER_ALIASES["drafts"]} | {"bozze"}
    return (requested or "").strip().lower() in drafts or (resolved or "").lower() in drafts


def _uids_newest_first(conn: imaplib.IMAP4_SSL, criterion: str,
                       dates: Dict[bytes, float]) -> List[bytes]:
    """The UIDs matching `criterion`, newest first by Date header. `dates`
    keeps the dates already fetched, from one window to the next."""
    try:
        typ, data = conn.uid("SORT", "(REVERSE DATE)", "UTF-8", criterion)
        if typ == "OK":
            return data[0].split() if data and data[0] else []
    except imaplib.IMAP4.error as e:
        # BAD: this server has no SORT, the search below does without. A
        # broken connection is another matter: the next command on it would
        # read the rest of this answer as its own.
        if _imap_transport_broke(e):
            raise

    # No text in the criterion: no charset is needed (some servers reject UTF-8).
    typ, data = conn.uid("search", None, criterion)
    if typ != "OK":
        raise RuntimeError(f"IMAP UID search failed: {typ}")
    ids = data[0].split() if data and data[0] else []
    if not ids:
        return []
    missing = [uid for uid in ids if uid not in dates]
    for offset in range(0, len(missing), _IMAP_DATE_BATCH_SIZE):
        batch = missing[offset:offset + _IMAP_DATE_BATCH_SIZE]
        typ, items = _uid_fetch(
            conn, ",".join(uid.decode() for uid in batch),
            "(UID BODY.PEEK[HEADER.FIELDS (DATE)])")
        if typ != "OK":
            raise RuntimeError(f"IMAP date header fetch failed: {typ}")
        for part in items or []:
            if not isinstance(part, tuple) or len(part) < 2:
                continue
            meta_raw, raw = part
            meta = meta_raw.decode(errors="replace") if isinstance(meta_raw, bytes) else str(meta_raw)
            uid_match = re.search(r"UID\s+(\d+)", meta, re.IGNORECASE)
            if not uid_match or not isinstance(raw, (bytes, bytearray)):
                continue
            uid = uid_match.group(1).encode()
            try:
                message = email.message_from_bytes(bytes(raw))
                stamp = parsedate_to_datetime(message.get("Date", "")).timestamp()
            except Exception:
                stamp = 0.0
            dates[uid] = stamp
    # A UID tie-breaker makes equal/missing dates stable across page requests.
    return sorted((uid for uid in ids if uid in dates),
                  key=lambda uid: (dates[uid], int(uid)), reverse=True)


def _fetch_recent_headers_by_sequence(conn: imaplib.IMAP4_SSL, top: int, total: Optional[int] = None) -> List[Dict[str, str]]:
    """
    Percorso veloce stile client desktop:
    dopo SELECT, usa il numero totale di messaggi per fetchare solo l'ultima finestra
    invece di fare SEARCH ALL su tutta la mailbox.
    """
    try:
        if total is None:
            typ, count_data = conn.select()
            if typ != "OK" or not count_data or not count_data[0]:
                return []
            total = int((count_data[0] or b"0").decode(errors="replace"))
        if total <= 0:
            return []
        # Nelle cartelle custom i messaggi possono essere stati spostati in blocco
        # molto tempo dopo la ricezione. Se guardiamo solo gli ultimi N record
        # fisici della mailbox rischiamo di vedere mail vecchie ma spostate di recente,
        # saltando quelle davvero piu recenti per data. Per questo leggiamo una
        # finestra piu ampia e poi ordiniamo per Date a valle.
        window = min(total, max(max(1, top) * 5, 100))
        start = max(1, total - window + 1)
        query = "(UID FLAGS BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE CONTENT-TYPE)])"
        typ, msg_data = conn.fetch(f"{start}:{total}", query)
        if typ != "OK" or not msg_data:
            return []

        items: List[Dict[str, str]] = []
        for part in msg_data:
            if not isinstance(part, tuple) or len(part) < 2:
                continue
            meta_raw, header_raw = part
            if not isinstance(header_raw, (bytes, bytearray)):
                continue
            meta = meta_raw.decode("utf-8", errors="replace") if isinstance(meta_raw, bytes) else str(meta_raw)
            uid_match = re.search(r"UID\s+(\d+)", meta, re.IGNORECASE)
            if not uid_match:
                continue
            items.append(
                {
                    "uid": uid_match.group(1),
                    "raw": bytes(header_raw),
                    "meta": meta,
                }
            )
        items.reverse()
        return items[:window]
    except Exception:
        return []


def _uid_fetch(conn: imaplib.IMAP4_SSL, uid: str, query: str):
    return conn.uid("fetch", str(uid), query)


def _uid_exists_in_selected_folder(conn: imaplib.IMAP4_SSL, uid: str) -> bool:
    try:
        _, data = _uid_fetch(conn, uid, "(RFC822.HEADER)")
        return bool(data and data[0] is not None and data[0] != b"")
    except Exception:
        return False


def _uid_move(conn: imaplib.IMAP4_SSL, uid: str, dest_folder: str) -> bool:
    """
    Prova a usare l'estensione IMAP MOVE via UID.
    Alcuni server la supportano nativamente ed è più affidabile di COPY+DELETE.
    """
    try:
        typ, data = conn.uid("MOVE", str(uid), f'"{dest_folder}"')
        _imap_debug_log(f"UID MOVE uid={uid} dest={dest_folder} typ={typ} data={data}")
        return typ == "OK"
    except Exception as e:
        _imap_debug_log(f"UID MOVE uid={uid} dest={dest_folder} exception={e}")
        return False


def _capabilities(conn: imaplib.IMAP4_SSL) -> set:
    """Le capability dopo il login. `conn.capabilities` e' quella letta
    prima del login, e molti server annunciano UIDPLUS solo dopo."""
    try:
        typ, data = conn.capability()
        if typ == "OK" and data and data[0]:
            raw = data[0].decode() if isinstance(data[0], bytes) else str(data[0])
            return {c.upper() for c in raw.split()}
    except Exception:
        pass
    return {
        (c.decode() if isinstance(c, bytes) else str(c)).upper()
        for c in getattr(conn, "capabilities", ())
    }


def _expunge_mode(conn: imaplib.IMAP4_SSL) -> Optional[str]:
    """Come togliere UN solo messaggio dalla cartella selezionata:
    'uid' (UID EXPUNGE), 'legacy' (EXPUNGE, ammesso solo se nessun altro
    messaggio e' gia' \\Deleted) o None se non si puo' fare in sicurezza.
    Va chiesto PRIMA della COPY: rinunciare dopo lascerebbe un doppione."""
    if "UIDPLUS" in _capabilities(conn):
        return "uid"
    # Un EXPUNGE semplice cancella per sempre ogni messaggio \\Deleted
    # della cartella, anche quelli segnati da un altro client.
    status, data = conn.uid("search", None, "DELETED")
    if status != "OK" or not data or data[0]:
        return None
    return "legacy"


def _expunge_uid(conn: imaplib.IMAP4_SSL, uid: str, mode: str) -> bool:
    """Segna \\Deleted e rimuove SOLO `uid` dalla cartella selezionata.
    Se qualcosa va storto il segno si toglie: un \\Deleted lasciato li'
    lo cancellerebbe per sempre il prossimo EXPUNGE di un altro client."""
    status, _ = conn.uid("store", uid, "+FLAGS", "(\\Deleted)")
    if status != "OK":
        return False
    try:
        if mode == "uid":
            status, _ = conn.uid("EXPUNGE", uid)
        else:
            status, data = conn.uid("search", None, "DELETED")
            if status != "OK" or not data or data[0].split() != [uid.encode()]:
                status = "NO"
            else:
                status, _ = conn.expunge()
    except Exception as e:
        _imap_debug_log(f"expunge uid={uid} mode={mode} exception={e}")
        status = "NO"
    if status != "OK":
        try:
            conn.uid("store", uid, "-FLAGS", "(\\Deleted)")
        except Exception:
            pass
        return False
    return not _uid_exists_in_selected_folder(conn, uid)


def debug_folders(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
) -> Dict[str, object]:
    """
    Diagnostica cartelle IMAP reali del server per capire come sono esposte
    Spam/Junk/Trash/Sent/Drafts.
    """
    conn = _connect(imap_host, imap_port, email_addr, password)
    try:
        entries = _list_folder_entries(conn)
        result_entries: List[Dict[str, object]] = []
        for entry in entries:
            name = str(entry.get("name") or "")
            flags = str(entry.get("flags") or "")
            matches = []
            low_name = name.lower().replace(" ", "").replace("_", "").replace("-", "")
            low_flags = flags.lower()
            for key in ("inbox", "junk", "trash", "sent", "drafts", "archive"):
                alias_match = any(
                    low_name == alias.lower().replace(" ", "").replace("_", "").replace("-", "")
                    or low_name in alias.lower().replace(" ", "").replace("_", "").replace("-", "")
                    or alias.lower().replace(" ", "").replace("_", "").replace("-", "") in low_name
                    for alias in _FOLDER_ALIASES.get(key, [])
                )
                flag_match = any(token in low_flags for token in _special_use_tokens_for_key(key))
                if alias_match or flag_match:
                    matches.append(key)
            result_entries.append(
                {
                    "name": name,
                    "flags": flags,
                    "raw": entry.get("raw", ""),
                    "matches": matches,
                }
            )
        candidates = {}
        for key in ("junk", "trash", "sent", "drafts", "archive"):
            try:
                candidates[key] = _resolve_folder_strict(conn, key)
            except Exception:
                candidates[key] = None
        return {
            "email": email_addr,
            "entries": result_entries,
            "candidates": candidates,
        }
    finally:
        try:
            conn.logout()
        except Exception:
            pass


def list_folders(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
) -> List[Dict[str, object]]:
    conn_key, conn = _acquire_connection(imap_host, imap_port, email_addr, password)
    bad_conn = False
    try:
        items: List[Dict[str, object]] = []
        for entry in _list_folder_entries(conn):
            name = str(entry.get("name") or "").strip()
            if not name:
                continue
            items.append(
                {
                    "id": name,
                    "name": name,
                    "displayName": _imap_folder_display_name(name),
                    "flags": str(entry.get("flags") or ""),
                }
            )
        return items
    except Exception:
        bad_conn = True
        raise
    finally:
        _release_connection(conn_key, conn, mark_bad=bad_conn)


def _imap_folder_display_name(name: str) -> str:
    raw = str(name or "").strip()
    if not raw:
        return raw
    upper = raw.upper()
    if upper.startswith("INBOX."):
        return raw[6:] or raw
    if upper.startswith("INBOX/"):
        return raw[6:] or raw
    return raw


def _guess_imap_create_prefix(conn: imaplib.IMAP4_SSL) -> str:
    """
    Alcuni provider (es. Aruba/Dovecot) accettano CREATE solo sotto un namespace
    tipo INBOX.<Nome>. Proviamo a dedurlo dalle cartelle già presenti.
    """
    try:
        for entry in _list_folder_entries(conn):
            name = str(entry.get("name") or "").strip()
            if not name or name.upper() == "INBOX":
                continue
            if name.upper().startswith("INBOX."):
                return "INBOX."
            if name.upper().startswith("INBOX/"):
                return "INBOX/"
    except Exception:
        pass
    return ""


def create_folder(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    name: str,
) -> Dict[str, object]:
    conn_key, conn = _acquire_connection(imap_host, imap_port, email_addr, password)
    bad_conn = False
    try:
        clean_name = str(name or "").strip()
        if not clean_name:
            raise ValueError("Nome cartella mancante")

        candidates = [clean_name]
        prefix = _guess_imap_create_prefix(conn)
        if prefix and not clean_name.upper().startswith(prefix.upper()):
            candidates.append(f"{prefix}{clean_name}")

        last_error = None
        for candidate in candidates:
            typ, data = conn.create(f'"{candidate}"')
            if typ == "OK":
                return {
                    "id": candidate,
                    "name": candidate,
                    "displayName": _imap_folder_display_name(candidate),
                    "created": True,
                }
            data_text = " ".join(
                item.decode("utf-8", errors="replace") if isinstance(item, bytes) else str(item)
                for item in (data or [])
            )
            if "ALREADYEXISTS" in data_text.upper():
                return {
                    "id": candidate,
                    "name": candidate,
                    "displayName": _imap_folder_display_name(candidate),
                    "created": False,
                    "already_exists": True,
                }
            last_error = data

        raise ValueError(f"Creazione cartella fallita: {last_error}")
    except Exception:
        bad_conn = True
        raise
    finally:
        _release_connection(conn_key, conn, mark_bad=bad_conn)


def delete_folder(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    name: str,
) -> bool:
    conn_key, conn = _acquire_connection(imap_host, imap_port, email_addr, password)
    bad_conn = False
    try:
        target = str(name or "").strip()
        if not target:
            raise ValueError("Nome cartella mancante")
        typ, data = conn.delete(f'"{target}"')
        if typ == "OK":
            return True
        data_text = " ".join(
            item.decode("utf-8", errors="replace") if isinstance(item, bytes) else str(item)
            for item in (data or [])
        )
        raise ValueError(f"Eliminazione cartella fallita: {data_text or data}")
    except Exception:
        bad_conn = True
        raise
    finally:
        _release_connection(conn_key, conn, mark_bad=bad_conn)


def _resolve_folder(conn: imaplib.IMAP4_SSL, folder: str) -> str:
    """
    Dato un nome canonico (es. 'sent', 'SENT', 'Sent'),
    restituisce il nome IMAP reale supportato dal server.
    Prima prova il nome diretto, poi gli alias, poi fuzzy match.
    """
    key = folder.lower().replace(" ", "").replace("_", "").replace("-", "")
    # Prova il nome diretto
    status, _ = conn.select(f'"{folder}"')
    if status == "OK":
        return folder
    # Prova alias canonici
    candidates = list(_FOLDER_ALIASES.get(key, []))
    # Aggiungi anche varianti case
    candidates += [folder.capitalize(), folder.upper(), folder.lower()]
    real_folders = _list_folders(conn)
    for candidate in candidates:
        if candidate in real_folders:
            status, _ = conn.select(f'"{candidate}"')
            if status == "OK":
                return candidate
    # Fuzzy: cerca sottostringa case-insensitive
    key_lower = key
    for rf in real_folders:
        rf_clean = rf.lower().replace(" ", "").replace("_", "").replace("-", "")
        if key_lower in rf_clean or rf_clean in key_lower:
            status, _ = conn.select(f'"{rf}"')
            if status == "OK":
                return rf
    # Fallback INBOX
    conn.select("INBOX")
    return "INBOX"


def _resolve_folder_strict(conn: imaplib.IMAP4_SSL, folder: str) -> Optional[str]:
    """
    Variante stretta di _resolve_folder:
    restituisce il nome IMAP reale solo se la cartella esiste davvero ed è selezionabile.
    Non fa fallback silenzioso a INBOX.
    """
    key = folder.lower().replace(" ", "").replace("_", "").replace("-", "")

    status, _ = conn.select(f'"{folder}"')
    if status == "OK":
        return folder

    candidates = list(_FOLDER_ALIASES.get(key, []))
    candidates += [folder.capitalize(), folder.upper(), folder.lower()]
    real_folders = _list_folders(conn)
    folder_entries = _list_folder_entries(conn)

    for candidate in candidates:
        if candidate in real_folders:
            status, _ = conn.select(f'"{candidate}"')
            if status == "OK":
                return candidate

    special_tokens = _special_use_tokens_for_key(key)
    if special_tokens:
        for entry in folder_entries:
            flags_low = str(entry.get("flags") or "").lower()
            name = str(entry.get("name") or "")
            if any(token in flags_low for token in special_tokens):
                status, _ = conn.select(f'"{name}"')
                if status == "OK":
                    return name

    for rf in real_folders:
        rf_clean = rf.lower().replace(" ", "").replace("_", "").replace("-", "")
        if key in rf_clean or rf_clean in key:
            status, _ = conn.select(f'"{rf}"')
            if status == "OK":
                return rf

    return None


def _append_to_sent_folder(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    mime_bytes: bytes,
) -> bool:
    conn: Optional[imaplib.IMAP4_SSL] = None
    try:
        conn = _connect(imap_host, imap_port, email_addr, password)
        sent_folder = _resolve_folder_strict(conn, "sent")
        if not sent_folder:
            _imap_debug_log("append_to_sent skipped sent-folder-not-found")
            return False
        append_res = conn.append(f'"{sent_folder}"', "\\Seen", None, mime_bytes)
        ok = bool(append_res and append_res[0] == "OK")
        _imap_debug_log(f"append_to_sent folder={sent_folder!r} result={append_res}")
        return ok
    except Exception as e:
        _imap_debug_log(f"append_to_sent exception={e}")
        return False
    finally:
        _close_conn_safely(conn)


# ── BOZZE NELLA CASELLA ──────────────────────────────────────────────
# IMAP non modifica un messaggio: si aggiunge la versione nuova e si toglie
# la vecchia, come fanno Thunderbird e Outlook. Ogni bozza di GigaMail
# porta DRAFT_HEADER con il suo id: cosi' la versione vecchia si ritrova
# anche se l'UID e' cambiato o l'APPEND precedente e' andato a meta'.
# Si lavora SOLO dentro la cartella Bozze: un id sbagliato non puo'
# cancellare una mail vera altrove.

DRAFT_HEADER = "X-GigaMail-Draft"
_APPENDUID = re.compile(rb"APPENDUID\s+\d+\s+(\d+)", re.I)


def build_draft_mime(email_addr: str, draft: Dict) -> bytes:
    from email.message import EmailMessage
    from email.utils import formatdate, make_msgid
    msg = EmailMessage()
    msg["From"] = email_addr
    for header, key in (("To", "to"), ("Cc", "cc"), ("Bcc", "bcc")):
        value = ", ".join(split_addresses(draft.get(key) or ""))
        if value:
            msg[header] = value
    msg["Subject"] = draft.get("subject") or ""
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=(email_addr.split("@")[-1] or None))
    msg[DRAFT_HEADER] = draft["draft_id"]
    msg.set_content(draft.get("body") or "", charset="utf-8")
    return msg.as_bytes()


def _draft_uids(conn: imaplib.IMAP4_SSL, draft_id: str) -> List[str]:
    try:
        status, data = conn.uid("search", None, "HEADER", DRAFT_HEADER, f'"{draft_id}"')
    except Exception as e:
        _imap_debug_log(f"draft search error={e}")
        return []
    if status != "OK" or not data or not data[0]:
        return []
    return [u.decode() for u in data[0].split()]


def _remove_uids(conn: imaplib.IMAP4_SSL, uids: List[str]) -> List[str]:
    """Removes ONLY these messages from the selected folder and returns
    the ones it could neither remove nor mark.

    A plain EXPUNGE erases for good every message of the folder that is
    \\Deleted, also the ones another client marked: a draft the user threw
    away on the phone and could still recover. Checking first that no
    other message is marked does not make it safe: another client can mark
    one between the check and the EXPUNGE. So this never runs a plain
    EXPUNGE. Where the server has UID EXPUNGE (asked after the login: many
    announce UIDPLUS only then) the copies are removed. Where it has not,
    they are marked \\Deleted and left: that touches our messages alone,
    mail clients hide or strike them out, and whoever expunges the folder
    next removes them. They are the versions we want gone."""
    uids = [u for u in dict.fromkeys(uids)
            if u and u.isdigit() and not _uid_is_gone(conn, u)]
    if not uids:
        return []
    if "UIDPLUS" in _capabilities(conn):
        return [uid for uid in uids if not _expunge_uid(conn, uid, "uid")]
    left = []
    for uid in uids:
        try:
            status, _ = conn.uid("store", uid, "+FLAGS", "(\\Deleted)")
        except Exception as e:
            _imap_debug_log(f"mark draft deleted uid={uid} exception={e}")
            status = "NO"
        if status != "OK":
            left.append(uid)
    return left


def _uid_is_gone(conn: imaplib.IMAP4_SSL, uid: str) -> bool:
    """A stale uid (the copy was already removed) is not a copy left
    behind. Only a search that answers and finds nothing says so: when in
    doubt the removal is tried, and reported if it fails."""
    try:
        status, data = conn.uid("search", None, "UID", uid)
    except Exception:
        return False
    return status == "OK" and bool(data) and not (data[0] or b"").split()


def save_draft(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    draft: Dict,
    replace_uid: Optional[str] = None,
) -> Dict[str, object]:
    """Mette la bozza nella cartella Bozze e toglie la versione precedente.

    `replace_uid`: la bozza che questa sostituisce, anche se non e' nata in
    GigaMail (una ripresa da Outlook non ha il nostro header).
    Ritorna {success, uid, folder, left_behind} oppure {success: False,
    error}. `left_behind`: the previous copies the server refused to
    remove or mark as deleted (see _remove_uids)."""
    conn: Optional[imaplib.IMAP4_SSL] = None
    try:
        conn = _connect(imap_host, imap_port, email_addr, password)
        folder = _resolve_folder_strict(conn, "drafts")
        if not folder:
            return {"success": False, "error": "Cartella Bozze non trovata nella casella"}
        mime = build_draft_mime(email_addr, draft)
        status, resp = conn.append(f'"{folder}"', "(\\Draft \\Seen)",
                                   imaplib.Time2Internaldate(time.time()), mime)
        if status != "OK":
            return {"success": False, "error": f"APPEND rifiutato: {resp}"}
        conn.select(f'"{folder}"')
        m = _APPENDUID.search(b" ".join(r for r in (resp or []) if isinstance(r, bytes)))
        found = _draft_uids(conn, draft["draft_id"])
        new_uid = m.group(1).decode() if m else (max(found, key=int) if found else None)
        old = [u for u in found if u != new_uid]
        if replace_uid and str(replace_uid) != new_uid:
            old.append(str(replace_uid))
        left = []
        if new_uid:
            # Senza l'UID nuovo non si sa quale tenere: meglio un doppione
            # nelle Bozze che cancellare proprio la versione appena scritta.
            left = _remove_uids(conn, old)
        _imap_debug_log(f"save_draft folder={folder!r} uid={new_uid} "
                        f"old={old if new_uid else []} left_behind={left}")
        return {"success": True, "uid": new_uid, "folder": folder, "left_behind": left}
    except Exception as e:
        _imap_debug_log(f"save_draft exception={e}")
        return {"success": False, "error": str(e)}
    finally:
        _close_conn_safely(conn)


def delete_draft(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    draft_id: str,
    uid: Optional[str] = None,
) -> Dict[str, object]:
    """Toglie la bozza dalla cartella Bozze (dopo l'invio o su richiesta)."""
    conn: Optional[imaplib.IMAP4_SSL] = None
    try:
        conn = _connect(imap_host, imap_port, email_addr, password)
        folder = _resolve_folder_strict(conn, "drafts")
        if not folder:
            return {"success": False, "error": "Cartella Bozze non trovata nella casella"}
        uids = _draft_uids(conn, draft_id)
        if uid:
            uids.append(str(uid))
        left = _remove_uids(conn, uids)
        if left:
            _imap_debug_log(f"delete_draft left_behind={left}")
            return {"success": False, "left_behind": left,
                    "error": "the server refused to remove the draft's copy "
                             "from the Drafts folder"}
        return {"success": True}
    except Exception as e:
        _imap_debug_log(f"delete_draft exception={e}")
        return {"success": False, "error": str(e)}
    finally:
        _close_conn_safely(conn)


def get_messages(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    folder: str = "INBOX",
    top: int = 20,
    skip: int = 0,
) -> List[Dict]:
    started_total = time.perf_counter()
    requested = (folder or "INBOX").strip()
    top = max(int(top), 0)
    skip = max(int(skip), 0)
    if not top:
        return []

    for attempt in range(2):
        conn_key = None
        conn = None
        bad_conn = False
        try:
            conn_key, conn = _acquire_connection(
                imap_host,
                imap_port,
                email_addr,
                password,
                force_new=(attempt > 0),
            )
            started_select = time.perf_counter()
            if requested.upper() == "INBOX":
                resolved = _resolve_folder(conn, requested)
            else:
                resolved = _resolve_folder_strict(conn, requested)
                if not resolved:
                    _imap_debug_log(f"get_messages folder request={requested!r} resolved=None email={email_addr}")
                    return []
            select_status, select_data = conn.select(f'"{resolved}"')
            if select_status != "OK":
                _imap_debug_log(f"get_messages select-failed folder={resolved!r} status={select_status}")
                return []
            try:
                total = int(select_data[0])   # EXISTS: messages in the folder
            except (TypeError, ValueError, IndexError):
                total = None
            _imap_debug_log(f"get_messages folder request={requested!r} resolved={resolved!r} "
                            f"total={total} email={email_addr}")
            _imap_timing_log("select_folder", started_select, f"folder={resolved}")
            messages: List[Dict] = []
            started_headers = time.perf_counter()
            # Page the ordered UID list, not an expanding physical window:
            # every page must use the same order to avoid skipped messages.
            only_live = ({"skip_deleted": True}
                         if _is_drafts_folder(requested, resolved) else {})
            ids = _uid_recent_ids(conn, top + skip, total=total,
                                  **only_live)[skip:skip + top]
            header_items = []
            if ids:
                status, msg_data = _uid_fetch(
                    conn,
                    ",".join(uid.decode() for uid in ids),
                    "(UID FLAGS BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE CONTENT-TYPE)])",
                )
                if status != "OK":
                    raise RuntimeError(f"IMAP header fetch failed: {status}")
                for part in msg_data or []:
                    if not isinstance(part, tuple) or len(part) < 2:
                        continue
                    meta_raw, raw = part
                    meta = meta_raw.decode("utf-8", errors="replace") if isinstance(meta_raw, bytes) else str(meta_raw)
                    uid_match = re.search(r"UID\s+(\d+)", meta, re.IGNORECASE)
                    if uid_match:
                        header_items.append({"uid": uid_match.group(1), "raw": raw, "meta": meta})
            _imap_timing_log("fetch_recent_headers", started_headers, f"count={len(header_items)} folder={resolved}")

            for item in header_items:
                try:
                    uid = str(item.get("uid") or "").strip()
                    raw = item.get("raw") or b""
                    meta = str(item.get("meta") or "")
                    msg = email.message_from_bytes(raw)
                    ct = msg.get("Content-Type", "")
                    has_att = "multipart" in ct.lower()
                    is_read = "\\Seen" in meta or "\\SEEN" in meta.upper()
                    from_raw = _hdr_str(msg.get("From", ""))
                    name_part = from_raw.split("<")[0].strip()
                    addr_part = from_raw.split("<")[-1].strip(">") if "<" in from_raw else from_raw.strip()
                    messages.append(
                        {
                            "id": uid,
                            "subject": _decode_header(msg.get("Subject", "")),
                            "from": {
                                "emailAddress": {
                                    "name": _decode_header(name_part),
                                    "address": addr_part,
                                }
                            },
                            "receivedDateTime": msg.get("Date", ""),
                            "isRead": is_read,
                            "bodyPreview": "",
                            "hasAttachments": has_att,
                            "folder": resolved,
                        }
                    )
                except Exception as e:
                    print(f"[IMAP] Errore parse uid {item.get('uid')}: {e}")
                    continue
            def _sort_key(message: Dict) -> float:
                raw_date = message.get("receivedDateTime", "")
                try:
                    return parsedate_to_datetime(raw_date).timestamp()
                except Exception:
                    return 0.0
            messages.sort(key=_sort_key, reverse=True)
            messages = messages[:top]
            _imap_timing_log("get_messages_total", started_total, f"count={len(messages)} folder={resolved}")
            return messages
        except imaplib.IMAP4.abort as e:
            bad_conn = True
            _imap_debug_log(f"get_messages abort attempt={attempt + 1} folder={requested!r} error={e}")
            if attempt == 0:
                continue
            raise
        except Exception:
            bad_conn = True
            raise
        finally:
            if conn_key and conn:
                _release_connection(conn_key, conn, mark_bad=bad_conn)
def attachment_parts(msg) -> List[Tuple[Any, str, bytes]]:
    """(part, name, decoded content) of every attachment of a parsed mail,
    in the order of the mail: the list get_message gives, and the one a
    caller that must fetch exactly one of them walks again."""
    out: List[Tuple[Any, str, bytes]] = []
    if not msg.is_multipart():
        return out
    for part in msg.walk():
        if part.is_multipart():
            continue
        cd = str(part.get("Content-Disposition", "")).lower()
        ct = part.get_content_type()
        fname = part.get_filename()
        # Allegato se: Content-Disposition attachment, OPPURE ha un filename/name
        # (molti client mettono solo il name nel Content-Type), OPPURE inline non-immagine-testo.
        is_attachment = (
            "attachment" in cd
            or bool(fname)
            or ("inline" in cd and not ct.startswith(("text/", "image/")))
        )
        # escludi le parti che sono il corpo testuale vero
        if ct in ("text/plain", "text/html") and not fname and "attachment" not in cd:
            is_attachment = False
        if not is_attachment:
            continue
        filename = _attachment_name(fname or "allegato")
        payload = part.get_payload(decode=True) or b""
        # salta immagini inline minuscole (loghi/tracker < 3KB) senza nome
        if not fname and ct.startswith("image/") and len(payload) < 3000:
            continue
        out.append((part, filename, payload))
    return out


def _select_exact_readonly(conn, folder: str) -> bool:
    """Opens read-only the folder with exactly that name, or returns False.
    No alias, no other spelling, no folder whose name merely holds the one
    asked for (the resolvers above take "Clients" for "Clients-2025"): the
    same UID in another folder is another mail. Only the inbox is taken in
    any case, as IMAP itself does."""
    name = "INBOX" if folder.upper() == "INBOX" else folder
    if name != "INBOX":
        listed = _list_folders(conn)
        # A server whose LIST gave nothing is asked directly, by this name only.
        if listed and name not in listed:
            return False
    quoted = name.replace(chr(92), chr(92) * 2).replace('"', chr(92) + '"')
    try:
        status, _ = conn.select(f'"{quoted}"', readonly=True)
    except imaplib.IMAP4.error:
        return False
    return status == "OK"


def peek_raw(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    message_id: str,
    folder: str = "INBOX",
) -> bytes:
    """The whole mail with that UID in exactly that folder, decrypted when
    it is encrypted, read without marking it as read (the folder is opened
    read-only and the fetch is BODY.PEEK[]). The folder is the one with
    exactly that name (_select_exact_readonly), and no other is tried."""
    clean_id = "".join(c for c in str(message_id) if c.isdigit())
    if not clean_id:
        raise ValueError(f"message_id non valido per IMAP: '{message_id}'")
    conn = _connect(imap_host, imap_port, email_addr, password)
    try:
        requested = folder or "INBOX"
        # A name with a space before or after it is not tidied up: with
        # "Clients" and "Clients " both there, that would open the other one.
        if requested != requested.strip() or not _select_exact_readonly(conn, requested):
            raise ValueError(f"Cartella IMAP non trovata: '{requested}'")
        _, msg_data = _uid_fetch(conn, clean_id, "(BODY.PEEK[])")
        if not msg_data or msg_data[0] is None:
            raise ValueError(f"Messaggio IMAP non trovato per id: '{message_id}'")
        raw = msg_data[0][1]
    finally:
        _close_conn_safely(conn)
    from . import pgp
    raw, _info = pgp.open_raw(raw, email_addr)
    return raw


def get_message(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    message_id: str,
    folder: str = "INBOX",
    on_opened=None,
) -> Dict:
    """on_opened(encrypted_raw, opened_raw, info): called once an
    encrypted mail is decrypted, so the caller can keep it decrypted."""
    clean_id = "".join(c for c in str(message_id) if c.isdigit())
    if not clean_id:
        raise ValueError(f"message_id non valido per IMAP: '{message_id}'")

    for attempt in range(2):
        conn = None
        try:
            # Per read/TTS preferiamo una connessione fresca: il riuso della cache
            # su alcuni provider IMAP lascia socket apparentemente vivi ma già chiusi.
            conn = _connect(imap_host, imap_port, email_addr, password)
            requested = (folder or "").strip()
            msg_data = None
            resolved = None

            if requested:
                if requested.upper() == "INBOX":
                    resolved = _resolve_folder(conn, requested)
                elif requested.upper().startswith("INBOX."):
                    # Sottocartelle INBOX.* (es. INBOX.SPAM): prova prima strict,
                    # se non trovata usa resolve con fuzzy match
                    resolved = _resolve_folder_strict(conn, requested) or _resolve_folder(conn, requested)
                else:
                    resolved = _resolve_folder_strict(conn, requested)
                if not resolved:
                    raise ValueError(f"Cartella IMAP non trovata: '{folder}'")
                select_status, _ = conn.select(f'"{resolved}"')
                if select_status != "OK":
                    raise imaplib.IMAP4.abort(f"select failed for folder {resolved!r}: {select_status}")
                # BODY.PEEK[]: leggere non deve segnare come letta. Con
                # RFC822 bastava aprire la replica di un cliente per
                # toglierla dai non letti, e l'umano non la vedeva piu'.
                _, msg_data = _uid_fetch(conn, clean_id, "(BODY.PEEK[])")
            else:
                all_folders = _list_folders(conn)
                for rf in all_folders:
                    try:
                        status, _ = conn.select(f'"{rf}"')
                        if status != "OK":
                            continue
                        _, md = _uid_fetch(conn, clean_id, "(BODY.PEEK[])")
                        if md and md[0] is not None:
                            msg_data = md
                            resolved = rf
                            break
                    except Exception:
                        continue

            if not msg_data or msg_data[0] is None:
                raise ValueError(f"Messaggio IMAP non trovato per id: '{message_id}'")
            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)
            # OpenPGP: an encrypted mail is opened here, with our own key,
            # on this machine; the rest reads the decrypted message. The
            # sender's Autocrypt key is learned from any mail.
            from . import pgp
            msg, encryption = pgp.open_message(msg, email_addr)
            if on_opened and encryption and encryption.get("decrypted"):
                try:
                    on_opened(raw, msg.as_bytes(), encryption)
                except Exception as e:
                    logging.getLogger(__name__).warning("decrypted mail not kept: %s", e)
            body, body_type = _get_body(msg)
            attachments = [{"name": filename, "size": len(payload),
                            "type": part.get_content_type()}
                           for part, filename, payload in attachment_parts(msg)]
            from_raw = _hdr_str(msg.get("From", ""))
            name = _decode_header(from_raw.split("<")[0].strip())
            addr = from_raw.split("<")[-1].strip(">") if "<" in from_raw else from_raw.strip()
            if body_type == "html":
                plain_preview = html_to_text(body, keep_lines=True)[:4000]
            else:
                plain_preview = body[:4000]
            return {
                "id": message_id,
                "subject": _decode_header(msg.get("Subject", "")),
                "from": {"emailAddress": {"name": name, "address": addr}},
                "receivedDateTime": msg.get("Date", ""),
                "body": {"contentType": body_type, "content": body},
                "body_text": plain_preview,
                "attachments": attachments,
                "hasAttachments": len(attachments) > 0,
                "toRecipients": _parse_addr_list(_decode_header(msg.get("To", ""))),
                "ccRecipients": _parse_addr_list(_decode_header(msg.get("Cc", ""))),
                "encryption": encryption,
            }
        except imaplib.IMAP4.abort as e:
            _imap_debug_log(f"get_message abort attempt={attempt + 1} id={message_id!r} error={e}")
            if attempt == 0:
                continue
            raise
        except Exception:
            raise
        finally:
            _close_conn_safely(conn)


def get_message_headers(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    message_id: str,
    folder: str = "INBOX",
) -> Optional[Dict[str, List[str]]]:
    """Intestazioni complete di un messaggio: {nome-minuscolo: [valori]}.

    Servono alle barriere anti-spam delle regole di risposta (mail_guard):
    Authentication-Results, Auto-Submitted, List-Id, X-Spam-Flag... non
    stanno nel dict di get_message e non devono starci (sono rumore per
    l'agente). BODY.PEEK[HEADER]: il fetch NON marca la mail come letta.
    None = header non recuperabili (il chiamante tratta fail-closed)."""
    clean_id = "".join(c for c in str(message_id) if c.isdigit())
    if not clean_id:
        return None
    conn = None
    try:
        conn = _connect(imap_host, imap_port, email_addr, password)
        requested = (folder or "INBOX").strip()
        if requested.upper() == "INBOX":
            resolved = _resolve_folder(conn, requested)
        else:
            resolved = _resolve_folder_strict(conn, requested) or _resolve_folder(conn, requested)
        if not resolved:
            return None
        status, _ = conn.select(f'"{resolved}"')
        if status != "OK":
            return None
        _, data = _uid_fetch(conn, clean_id, "(BODY.PEEK[HEADER])")
        if not data or data[0] is None:
            return None
        msg = email.message_from_bytes(data[0][1])
        headers: Dict[str, List[str]] = {}
        for name, value in msg.items():
            headers.setdefault(name.lower(), []).append(_hdr_str(value))
        return headers
    except Exception as e:
        _imap_debug_log(f"get_message_headers error id={message_id!r}: {e}")
        return None
    finally:
        _close_conn_safely(conn)


def set_read_status(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    message_id: str,
    folder: str = "INBOX",
    is_read: bool = True,
) -> bool:
    """Marca una mail come letta o non letta."""
    clean_id = "".join(c for c in str(message_id) if c.isdigit())
    if not clean_id:
        return False
    conn = None
    try:
        conn = _connect(imap_host, imap_port, email_addr, password)
        resolved = _resolve_folder(conn, folder) if folder.upper() == "INBOX" else _resolve_folder_strict(conn, folder) or _resolve_folder(conn, folder)
        if not resolved:
            return False
        conn.select(f'"{resolved}"')
        flag = "\\Seen"
        if is_read:
            conn.uid("store", clean_id, "+FLAGS", flag)
        else:
            conn.uid("store", clean_id, "-FLAGS", flag)
        return True
    except Exception as e:
        print(f"[IMAP set_read_status] error: {e}")
        return False
    finally:
        _close_conn_safely(conn)


def _refused_text(refused: Dict) -> str:
    """The recipients the server refused, its reason for each, in words.
    A domain that takes no mail at all (556 / 5.1.10: a null MX, RFC 7505;
    5.1.2: no such destination) is almost always a typo in the address,
    and the line says so."""
    from gigamail import policy
    it = policy.user_lang() == "it"
    righe = []
    for rcpt, reply in refused.items():
        code, text = (reply if isinstance(reply, (tuple, list)) and len(reply) == 2 else ("", reply))
        if isinstance(text, bytes):
            text = text.decode("utf-8", errors="replace")
        riga = f"{rcpt}: {code} {text}".strip()
        if code == 556 or re.search(r"\b5\.1\.(10|2)\b", str(text)):
            dominio = str(rcpt).rsplit("@", 1)[-1]
            riga += (f" (il dominio {dominio} non riceve posta: controlla l'indirizzo)" if it
                     else f" (the domain {dominio} does not receive mail: check the address)")
        righe.append(riga)
    if it:
        testa = ("Il server ha rifiutato il destinatario" if len(righe) == 1
                 else "Il server ha rifiutato i destinatari")
    else:
        testa = ("The server refused the recipient" if len(righe) == 1
                 else "The server refused the recipients")
    return f"{testa}: " + "; ".join(righe)


def send_message(
    smtp_host: str,
    smtp_port: int,
    email_addr: str,
    password: str,
    to: str,
    subject: str,
    body: str,
    cc: Optional[List[str]] = None,
    bcc: Optional[List[str]] = None,
    attachments: Optional[List[Dict]] = None,
    imap_host: Optional[str] = None,
    imap_port: Optional[int] = None,
    imap_password: Optional[str] = None,
    insecure_tls: bool = False,
    extra_headers: Optional[Dict[str, str]] = None,
    encrypt: bool = False,
    flower: bool = True,
) -> Dict[str, object]:
    """Invia via SMTP. Ritorna il risultato normalizzato piu' `provider_result`:
    cio' che il server ha DETTO di aver accettato, per destinatario — non
    cio' che abbiamo chiesto. smtplib.sendmail restituisce i RCPT rifiutati
    (vuoto = tutti accettati); lo propaghiamo invece di buttarlo, cosi'
    l'audit non afferma un conteggio mai stato vero (r/mcp, ranbuman).

    "accepted" = accettato al RCPT, al momento dell'invio. NON "consegnato":
    un destinatario accettato e bounce-ato venti minuti dopo non compare
    qui. Il nome del campo dice esattamente questo, di proposito.

    TLS: il certificato del server SMTP e' verificato di default. Per server
    con certificato self-signed l'account puo' dichiarare insecure_tls=True
    (opt-in esplicito, per quell'account soltanto)."""
    import base64
    from email import encoders
    from email.mime.base import MIMEBase
    from email.utils import formatdate
    msg = MIMEMultipart()
    msg["From"] = email_addr
    msg["To"] = to
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    # Le risposte generate dalle regole (0.2) escono marcate RFC 3834:
    # un altro autoresponder che ci rispetta non ci risponde, niente loop.
    for hk, hv in (extra_headers or {}).items():
        msg[hk] = hv
    if cc:
        msg["Cc"] = ", ".join(cc)
    # BCC belongs only in the SMTP envelope. sendmail() sends MIME headers
    # unchanged, so a Bcc header would disclose hidden recipients to everyone.
    from .signature import html_body
    html = html_body(body, flower=flower)
    if html:
        # The text the human approved stays the plain part; the HTML part
        # only makes the "Sent via gigamail.ai" line a link.
        alternative = MIMEMultipart("alternative")
        alternative.attach(MIMEText(body, "plain", "utf-8"))
        alternative.attach(MIMEText(html, "html", "utf-8"))
        msg.attach(alternative)
    else:
        msg.attach(MIMEText(body, "plain", "utf-8"))
    # La busta vuole indirizzi, uno per RCPT: "a@x.it, b@y.it" passata
    # intera diventa UN destinatario malformato e meta' della gente non
    # riceve niente, con l'invio che torna success.
    all_recipients = (split_addresses(to) + split_addresses(cc)
                      + split_addresses(bcc))
    for att in attachments or []:
        try:
            data = base64.b64decode(att["data_b64"])
            main_type, sub_type = (att.get("type", "application/octet-stream").split("/", 1))
            part = MIMEBase(main_type, sub_type)
            part.set_payload(data)
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", f'attachment; filename="{att["name"]}"')
            msg.attach(part)
        except Exception as e:
            print(f'[IMAP] Allegato errore {att.get("name")}: {e}')
    from . import pgp
    # Autocrypt: every mail carries the sender's public key, so a
    # correspondent's GigaMail can encrypt back without anyone handling
    # keys. A failure here costs the header, never the mail.
    if pgp.available():
        try:
            msg["Autocrypt"] = pgp.autocrypt_header(email_addr)
        except Exception as e:
            logging.getLogger(__name__).warning("Autocrypt header skipped: %s", e)
    if encrypt:
        # Fail-closed: asked to encrypt and unable to means nothing is sent.
        if bcc:
            return {"success": False, "provider": "imap", "sent_copy_saved": False,
                    "warning": None,
                    "error": pgp.say(
                        "La cifratura non funziona con i destinatari in Ccn: "
                        "la parte cifrata mostrerebbe a tutti le loro chiavi. "
                        "Niente è stato inviato.",
                        "Encryption does not work with Bcc recipients: the "
                        "encrypted part would show everyone their keys. "
                        "Nothing was sent.")}
        try:
            msg = pgp.encrypt_message(msg, email_addr,
                                      split_addresses(to) + split_addresses(cc))
        except pgp.PgpError as e:
            blocked = {}
            if isinstance(e, pgp.KeyChangePending):
                blocked = {"blocked": "key_changed",
                           "blocked_addresses": list(e.addresses)}
            return {"success": False, "provider": "imap", "sent_copy_saved": False,
                    "warning": None,
                    "error": pgp.say(f"Mail non cifrata, quindi non inviata: {e.it}.",
                                     f"Not encrypted, so not sent: {e.en}."),
                    **blocked}
    # One TLS policy for the connection and for what the audit says.
    local_addrs = loopback_addresses(smtp_host)
    tls_verified = not insecure_tls and not local_addrs
    connect_hosts = local_addrs or [smtp_host]
    try:
        ctx = tls.client_context()
        if not tls_verified:
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        def _deliver(server):
            # sendmail: {} = tutti accettati; altrimenti {rcpt: (code, msg)}
            # per i rifiutati. Se non ne resta nessuno pero' non ritorna:
            # solleva SMTPRecipientsRefused, con la stessa mappa dentro.
            try:
                return server.sendmail(email_addr, all_recipients, msg.as_string())
            except smtplib.SMTPRecipientsRefused as e:
                return e.recipients

        if smtp_port == 465:
            with _connect_first(lambda h: smtplib.SMTP_SSL(h, smtp_port, context=ctx),
                                connect_hosts) as server:
                server.login(email_addr, password)
                refused = _deliver(server)
        else:
            with _connect_first(lambda h: smtplib.SMTP(h, smtp_port),
                                connect_hosts) as server:
                server.starttls(context=ctx)
                server.login(email_addr, password)
                refused = _deliver(server)
        refused = refused or {}
        accepted = [r for r in all_recipients if r not in refused]
        provider_result = {
            "provider": "smtp",
            "requested": len(all_recipients),
            "accepted": len(accepted),
            "accepted_recipients": accepted,
            "refused": {k: {"code": v[0], "message": (v[1].decode(errors="replace")
                                                       if isinstance(v[1], bytes) else str(v[1]))}
                        for k, v in refused.items()},
            "tls_verified": tls_verified,
        }
        if not accepted:
            # Nessuno l'ha ricevuta: niente copia in Inviate, e un errore
            # che una persona legge. Prima arrivava a video il repr Python
            # dell'eccezione: {'mario.rossi@...': (556, b'5.1.10 ...')}.
            error = _refused_text(refused)
            print(f"[IMAP] Send refused: {error}")
            return {
                "success": False,
                "provider": "imap",
                "sent_copy_saved": False,
                "warning": None,
                "error": error,
                "provider_result": provider_result,
            }

        saved = None
        if imap_host and imap_port and imap_password:
            saved = _append_to_sent_folder(
                imap_host,
                imap_port,
                email_addr,
                imap_password,
                msg.as_bytes(),
            )
            if not saved:
                _imap_debug_log("send_message append-sent did-not-save-copy")
        warning = None if (saved is None or saved) else "Mail inviata ma copia non salvata in Inviate"
        if refused:
            warning = (warning + "; " if warning else "") + \
                f"{len(refused)} destinatario/i rifiutato/i dal server: {', '.join(refused)}"
        return {
            "success": bool(accepted),
            "provider": "imap",
            "sent_copy_saved": True if saved is None else bool(saved),
            "warning": warning,
            "provider_result": provider_result,
        }
    except Exception as e:
        print(f"[IMAP] Send error: {e}")
        return {
            "success": False,
            "provider": "imap",
            "sent_copy_saved": False,
            "warning": None,
            "error": str(e),
            "provider_result": {"provider": "smtp", "requested": len(all_recipients),
                                "accepted": 0, "error": str(e),
                                "tls_verified": tls_verified},
        }
def delete_message(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    message_id: str,
    folder: Optional[str] = None,
) -> bool:
    """Move to Trash, refusing to expunge an uncopied or unrelated message."""
    conn_key, conn = _acquire_connection(imap_host, imap_port, email_addr, password)
    bad_conn = False
    try:
        clean_id = str(message_id)
        if not clean_id.isdigit():
            return False
        # UIDs are folder-local: the same number in another folder is
        # another message. No folder means INBOX, never a search.
        resolved = _resolve_folder_strict(conn, folder or "INBOX")
        if not resolved or not _uid_exists_in_selected_folder(conn, clean_id):
            return False
        source_folder = resolved
        trash_name = _resolve_folder_strict(conn, "trash")
        if not trash_name:
            return False
        status, _ = conn.select(f'"{source_folder}"')
        if status != "OK":
            return False
        try:
            if trash_name != source_folder and _uid_move(conn, clean_id, trash_name):
                return True

            mode = _expunge_mode(conn)
            if mode is None:
                return False
            if trash_name != source_folder:
                status, _ = conn.uid("copy", clean_id, f'"{trash_name}"')
                if status != "OK":
                    return False
            return _expunge_uid(conn, clean_id, mode)
        except Exception as e:
            print(f"[IMAP] delete_message error: {e}")
            bad_conn = True
            return False
    finally:
        _release_connection(conn_key, conn, mark_bad=bad_conn)
def get_attachment(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    message_id: str,
    filename: str,
    folder: str = "INBOX",
) -> Tuple[bytes, str]:
    conn_key, conn = _acquire_connection(imap_host, imap_port, email_addr, password)
    bad_conn = False
    try:
        clean_id = "".join(c for c in str(message_id) if c.isdigit())
        if not clean_id:
            raise ValueError(f"message_id non valido per IMAP: '{message_id}'")
        requested = (folder or "INBOX").strip()
        if requested.upper() == "INBOX":
            resolved = _resolve_folder(conn, requested)
        else:
            resolved = _resolve_folder_strict(conn, requested)
        if not resolved:
            raise ValueError(f"Cartella IMAP non trovata: '{folder}'")
        select_status, _ = conn.select(f'"{resolved}"')
        if select_status != "OK":
            raise ValueError(f"Impossibile aprire la cartella IMAP: '{resolved}'")
        _, msg_data = _uid_fetch(conn, clean_id, "(RFC822)")
        if not msg_data or msg_data[0] is None:
            raise ValueError(f"Messaggio IMAP non trovato per id: '{message_id}'")
        raw = msg_data[0][1]
        from . import pgp
        raw, _ = pgp.open_raw(raw, email_addr)
        msg = email.message_from_bytes(raw)
        for part in msg.walk():
            fn = part.get_filename()
            if fn and _attachment_name(fn) == _attachment_name(filename):
                data = part.get_payload(decode=True) or b""
                return data, part.get_content_type()
        raise ValueError(f'Allegato "{filename}" non trovato nella mail {message_id}')
    except Exception:
        bad_conn = True
        raise
    finally:
        _release_connection(conn_key, conn, mark_bad=bad_conn)

def _safe_text(value: str) -> str:
    return (value or "").lower().strip()


def _matches_query_local(msg, query: str) -> bool:
    q = _safe_text(query)
    if not q:
        return False

    subject = _safe_text(_decode_header(msg.get("Subject", "")))
    from_raw = _safe_text(_decode_header(msg.get("From", "")))
    to_raw = _safe_text(_decode_header(msg.get("To", "")))

    if q in subject or q in from_raw or q in to_raw:
        return True

    try:
        body, _ = _get_body(msg)
        body_text = html_to_text(body).lower()
        return q in body_text
    except Exception:
        return False


def _uid_search_safe(conn: imaplib.IMAP4_SSL, field: str, query: str) -> List[bytes]:
    q = str(query or "").strip()
    if not q:
        return []

    # Il tentativo in UTF-8 era scritto `UID SEARCH UTF-8 FROM "x"`, senza
    # la parola CHARSET: il server lo rifiutava sempre ("Unknown argument
    # UTF-8") e restava solo la ricerca ASCII, che con "proprietà" o
    # "Nicolò" non trova niente. Con CHARSET il valore non-ASCII va
    # mandato come literal, non tra virgolette.
    try:
        if q.isascii():
            typ, data = conn.uid("search", None, field, f'"{q}"')
        else:
            conn.literal = q.encode("utf-8")
            typ, data = conn.uid("search", "CHARSET", "UTF-8", field)
        if typ == "OK" and data and data[0]:
            return data[0].split()
    except Exception:
        pass
    return []


# How long one search may keep going, across all folders. The console's
# search bar and the agent's search_mail both wait for it.
_SEARCH_BUDGET_S = float(os.environ.get("GIGAMAIL_SEARCH_BUDGET_S", "25") or 25)


def _search_folder_order(folders: List[str]) -> List[str]:
    """INBOX first, then the sent folder, then the rest as the server lists
    them; drafts and outbox are skipped. With a time budget, the folders a
    user looks in first get searched first."""
    def rank(name: str) -> int:
        clean = (name or "").lower().replace(".", "").replace("/", "").replace(" ", "")
        if clean == "inbox":
            return 0
        if "sent" in clean or "inviat" in clean:
            return 1
        return 2
    kept = [f for f in folders
            if (f or "").lower().replace(".", "").replace("/", "").replace(" ", "").strip()
            not in {"drafts", "outbox"}]
    return sorted(kept, key=rank)


def search_messages(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    query: str,
    top: int = 20,
) -> List[Dict]:
    """Messages matching `query` in subject, sender, recipients or text,
    newest first, using the server's own SEARCH.

    Before, every folder where the server found fewer than `top` hits was
    also scanned locally by downloading up to 3000 whole messages: on a
    mailbox with a few dozen folders a search ran for many minutes, the
    search bar showed nothing meanwhile and the agent's search_mail never
    came back. Those downloads also used RFC822 on a read-write SELECT,
    which marks every message fetched as read. Now folders are opened
    read-only, messages are fetched with BODY.PEEK[], only the server's hits
    are fetched, and the whole search stops at `top` results or after
    _SEARCH_BUDGET_S seconds."""
    conn_key, conn = _acquire_connection(imap_host, imap_port, email_addr, password)
    bad_conn = False

    try:
        q = str(query or "").strip()
        if not q:
            return []

        deadline = time.monotonic() + _SEARCH_BUDGET_S
        try:
            all_folders = _list_folders(conn)
        except Exception:
            all_folders = ["INBOX"]
        folders_to_search = _search_folder_order(all_folders or ["INBOX"]) or ["INBOX"]

        results: List[Dict] = []
        seen: set = set()

        for folder in folders_to_search:
            if len(results) >= top or time.monotonic() > deadline:
                break
            try:
                status, _ = conn.select(f'"{folder}"', readonly=True)
                if status != "OK":
                    continue
            except Exception:
                continue

            ids_subject = _uid_search_safe(conn, "SUBJECT", q)
            ids_from = _uid_search_safe(conn, "FROM", q)
            ids_to = _uid_search_safe(conn, "TO", q)
            ids_text = _uid_search_safe(conn, "TEXT", q) if len(q) >= 4 else []

            folder_ids = set(ids_subject) | set(ids_from) | set(ids_to) | set(ids_text)

            def _uid_num(uid) -> int:
                try:
                    return int(uid)
                except (TypeError, ValueError):
                    return 0

            # Higher UIDs are newer: fetch those first.
            for uid in sorted(folder_ids, key=_uid_num, reverse=True):
                if len(results) >= top or time.monotonic() > deadline:
                    break

                uid_str = uid.decode() if isinstance(uid, bytes) else str(uid)
                key = f"{folder}:{uid_str}"
                if key in seen:
                    continue
                seen.add(key)

                try:
                    _, msg_data = _uid_fetch(conn, uid_str, "(BODY.PEEK[])")
                    if not msg_data or not msg_data[0] or not isinstance(msg_data[0], tuple):
                        continue

                    raw = msg_data[0][1]
                    msg = email.message_from_bytes(raw)

                    if not _matches_query_local(msg, q):
                        continue

                    from_raw = _hdr_str(msg.get("From", ""))
                    name = _decode_header(from_raw.split("<")[0].strip())
                    addr = (
                        from_raw.split("<")[1].rstrip(">").strip()
                        if "<" in from_raw
                        else from_raw.strip()
                    )

                    body, body_type = _get_body(msg)
                    if body_type == "html":
                        preview = html_to_text(body)[:500]
                    else:
                        preview = (body or "")[:500]

                    results.append({
                        "id": uid_str,
                        "subject": _decode_header(msg.get("Subject", "")),
                        "from": {"emailAddress": {"name": name, "address": addr}},
                        "receivedDateTime": msg.get("Date", ""),
                        "bodyPreview": preview,
                        "folder": folder,
                    })

                except Exception:
                    continue

        def _sort_key(message: Dict) -> float:
            try:
                return parsedate_to_datetime(message.get("receivedDateTime", "")).timestamp()
            except Exception:
                return 0.0

        results.sort(key=_sort_key, reverse=True)
        return results[:top]

    except Exception:
        bad_conn = True
        raise

    finally:
        _release_connection(conn_key, conn, mark_bad=bad_conn)

def move_to_folder(
    imap_host: str,
    imap_port: int,
    email_addr: str,
    password: str,
    message_id: str,
    folder: str = "",
    source_folder: Optional[str] = None,
) -> bool:
    """
    Sposta un messaggio IMAP in un'altra cartella (es. Spam/Junk, Trash, Sent).
    Strategia:
    - normalizza il nome cartella richiesto (folder_id stile Graph → alias locale)
    - risolve il folder di destinazione con _resolve_folder
    - cerca il messaggio tra le cartelle (INBOX prima, poi le altre)
    - fa COPY nel folder di destinazione
    - marca come \\Deleted nel folder sorgente ed esegue EXPUNGE
    """
    conn_key, conn = _acquire_connection(imap_host, imap_port, email_addr, password)
    bad_conn = False
    try:
        clean_id = "".join(c for c in str(message_id) if c.isdigit())
        if not clean_id:
            _imap_debug_log(f"move_to_folder invalid-id raw={message_id!r}")
            return False
        try:
            all_folders = _list_folders(conn)
        except Exception:
            all_folders = []
        # Normalizza destinazione stile Graph → alias IMAP
        key = (folder or "").strip().lower() or "junk"
        if key in ("deleteditems", "trash", "cestino"):
            key = "trash"
        elif key in ("junkemail", "spam", "postaindesiderata", "posta_indesiderata"):
            key = "junk"
        elif key in ("sentitems", "sent", "postainviata", "posta_inviata"):
            key = "sent"
        elif key in ("inbox",):
            key = "INBOX"
        # Per INBOX non serve resolve — è sempre "INBOX" su qualsiasi server IMAP
        if key == "INBOX":
            dest_folder = "INBOX"
        else:
            dest_folder = _resolve_folder_strict(conn, key) or _resolve_folder(conn, key)
        print(
            f"[IMAP MOVE] start email={email_addr} uid={clean_id} folder_arg={folder!r} "
            f"source_hint={source_folder!r} normalized_key={key!r} dest={dest_folder!r}"
        )
        if not dest_folder:
            print(f"[IMAP MOVE] ABORT dest-folder-not-found key={key!r} all_folders={all_folders}")
            return False
        # Trova la cartella sorgente dove esiste il messaggio
        # Gli UID valgono solo nella loro cartella: lo stesso numero altrove
        # e' un altro messaggio. Senza cartella di partenza si intende
        # INBOX, e se il messaggio li' non c'e' ci si ferma invece di
        # spostare quello che ha lo stesso numero in un'altra cartella.
        source_folder_resolved: Optional[str] = None
        try:
            # _resolve_folder (con fallback fuzzy) per INBOX.SPAM e simili
            sf_key = (source_folder or "INBOX").strip()
            candidate_source = _resolve_folder_strict(conn, sf_key)
            if not candidate_source:
                candidate_source = _resolve_folder(conn, sf_key)
            if candidate_source:
                status, _ = conn.select(f'"{candidate_source}"')
                if status == "OK" and _uid_exists_in_selected_folder(conn, clean_id):
                    source_folder_resolved = candidate_source
                    print(f"[IMAP MOVE] source={candidate_source!r}")
        except Exception:
            source_folder_resolved = None
        if not source_folder_resolved:
            print(f"[IMAP MOVE] ABORT source-not-found uid={clean_id} all_folders={all_folders}")
            return False
        # Se il messaggio è già nella cartella di destinazione, non fare nulla
        if source_folder_resolved == dest_folder:
            print(f"[IMAP MOVE] no-op already-in-destination src={source_folder_resolved!r} dest={dest_folder!r}")
            return True
        # Seleziona sorgente, copia in destinazione, poi cancella dalla sorgente
        status, _ = conn.select(f'"{source_folder_resolved}"')
        if status != "OK":
            _imap_debug_log(f"move_to_folder abort select-source-failed source={source_folder_resolved!r} status={status}")
            return False
        if _uid_move(conn, clean_id, dest_folder):
            print(f"[IMAP MOVE] SUCCESS via UID MOVE uid={clean_id} {source_folder_resolved!r} -> {dest_folder!r}")
            return True

        # Senza MOVE: COPY + rimozione del solo messaggio. Un EXPUNGE
        # semplice cancellava per sempre anche i messaggi che un altro
        # client aveva segnato \\Deleted nella stessa cartella.
        mode = _expunge_mode(conn)
        if mode is None:
            print(f"[IMAP MOVE] ABORT unsafe-expunge uid={clean_id}: altri messaggi \\Deleted nella cartella")
            return False
        copy_res = conn.uid("copy", clean_id, f'"{dest_folder}"')
        _imap_debug_log(f"move_to_folder fallback COPY result={copy_res}")
        if not copy_res or copy_res[0] != "OK":
            print(f"[IMAP MOVE] ABORT copy-failed uid={clean_id} -> {dest_folder!r}")
            return False
        removed = _expunge_uid(conn, clean_id, mode)
        _imap_debug_log(f"move_to_folder fallback expunge mode={mode} removed={removed}")
        return removed
    finally:
        _release_connection(conn_key, conn, mark_bad=bad_conn)
