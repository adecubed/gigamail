r"""
accounts.py — Gestione multi-account ADE Mail.
Salva account Microsoft e IMAP in SQLite locale cifrato.
DB e KEY in %APPDATA%\ADE\mail\ per persistenza tra riavvii.
"""
import hashlib
import json
import os
import sqlite3
from typing import Dict, List, Optional

from cryptography.fernet import Fernet

from . import os_keyring as _os_keyring
from .data_paths import data_root as _data_root

_ADE_DATA = str(_data_root())
DB_PATH  = os.path.join(_ADE_DATA, '.accounts.db')
KEY_PATH = os.path.join(_ADE_DATA, '.accounts.key')
KEY_PATH_DPAPI = KEY_PATH + '.dpapi'
# macOS/Linux: the key is in the OS keyring; this file names the entry.
KEY_PATH_KEYRING = KEY_PATH + '.keyring'

try:
    from . import win_dpapi as _dpapi
except ImportError:
    _dpapi = None


def _dpapi_ok() -> bool:
    return _dpapi is not None and _dpapi.available()


class KeyUnavailableError(RuntimeError):
    """The accounts key lives in the OS keyring and cannot be read now."""


def _keyring_name() -> str:
    # One entry per data folder: a test run or a second data root never
    # reads or overwrites the key of the real one.
    digest = hashlib.sha256(os.path.abspath(_ADE_DATA).encode()).hexdigest()
    return f"accounts-key:{digest[:16]}"


def _write_private(path: str, data: bytes) -> None:
    """Write a secret file readable only by its owner (0600 on POSIX)."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(data)
    _restrict(path)


def _restrict(path: str) -> None:
    if os.name == 'posix':
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


def _store_in_keyring(key: bytes) -> bool:
    """Put the key in the OS keyring and leave the marker file that says
    so. True only when the key reads back identical."""
    if not _os_keyring.available():
        return False
    name = _keyring_name()
    try:
        _os_keyring.store(name, key.decode('ascii'))
        if _os_keyring.load(name) != key.decode('ascii'):
            return False
    except OSError:
        return False
    _write_private(KEY_PATH_KEYRING, name.encode('ascii'))
    return True


def _get_key() -> bytes:
    """Chiave Fernet degli account. Su Windows la chiave su disco è protetta
    con DPAPI (legata all'utente): copiare i file non basta a decifrarla.
    La chiave legacy in chiaro viene migrata al primo accesso.

    On macOS and Linux the key goes to the OS keyring (Keychain, Secret
    Service) when there is one, with a marker file next to the database
    naming the entry. Where there is none (a Linux server) it stays in a
    file readable only by its owner."""
    # 1. formato protetto
    if _dpapi_ok() and os.path.exists(KEY_PATH_DPAPI):
        with open(KEY_PATH_DPAPI, 'rb') as f:
            return _dpapi.unprotect(f.read())
    # 1b. OS keyring. A missing entry is an error, never a reason to make
    # a new key: that would orphan every account already saved.
    if os.path.exists(KEY_PATH_KEYRING):
        with open(KEY_PATH_KEYRING, 'rb') as f:
            name = f.read().decode('ascii').strip()
        try:
            value = _os_keyring.load(name)
        except OSError as e:
            raise KeyUnavailableError(
                f"The GigaMail accounts key is in the system keyring "
                f"({_os_keyring.SERVICE} / {name}) and the keyring cannot be "
                f"reached: {e}. Unlock it (or log in to a desktop session) "
                f"and try again."
            ) from e
        if not value:
            raise KeyUnavailableError(
                f"The GigaMail accounts key is missing from the system "
                f"keyring ({_os_keyring.SERVICE} / {name}). Without it the "
                f"saved accounts cannot be decrypted."
            )
        return value.encode('ascii')
    # 2. legacy in chiaro -> migra se possibile
    if os.path.exists(KEY_PATH):
        with open(KEY_PATH, 'rb') as f:
            key = f.read()
        if _dpapi_ok():
            with open(KEY_PATH_DPAPI, 'wb') as f:
                f.write(_dpapi.protect(key))
            os.remove(KEY_PATH)
        elif _store_in_keyring(key):
            os.remove(KEY_PATH)
        else:
            _restrict(KEY_PATH)
        return key
    # 3. prima esecuzione
    key = Fernet.generate_key()
    if _dpapi_ok():
        with open(KEY_PATH_DPAPI, 'wb') as f:
            f.write(_dpapi.protect(key))
    elif not _store_in_keyring(key):
        _write_private(KEY_PATH, key)
    return key
def _encrypt(text: str) -> str:
    f = Fernet(_get_key())
    return f.encrypt(text.encode()).decode()
def _decrypt(token: str) -> str:
    f = Fernet(_get_key())
    return f.decrypt(token.encode()).decode()
def _init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                email TEXT,
                data_enc TEXT,
                active INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
_init_db()
def get_accounts() -> List[Dict]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute('SELECT id, name, type, email, active FROM accounts ORDER BY id').fetchall()
        return [dict(r) for r in rows]
def get_active_account() -> Optional[Dict]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute('SELECT * FROM accounts WHERE active=1 LIMIT 1').fetchone()
        if not row:
            row = conn.execute('SELECT * FROM accounts LIMIT 1').fetchone()
        if not row:
            return None
        acc = dict(row)
        if acc.get('data_enc'):
            try:
                acc['data'] = json.loads(_decrypt(acc['data_enc']))
            except Exception:
                acc['data'] = {}
        return acc
def get_account_by_id(account_id: int) -> Optional[Dict]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute('SELECT * FROM accounts WHERE id=?', (account_id,)).fetchone()
        if not row:
            return None
        acc = dict(row)
        if acc.get('data_enc'):
            try:
                acc['data'] = json.loads(_decrypt(acc['data_enc']))
            except Exception:
                acc['data'] = {}
        return acc
def add_microsoft_account(name: str, email: str, token_cache: str, username: str = '') -> int:
    """username: the name Microsoft signs this identity in with, when it
    is not the mailbox address (see microsoft_names)."""
    data = json.dumps({'token_cache': token_cache, **({'username': username} if username else {})})
    data_enc = _encrypt(data)
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            'INSERT INTO accounts (name, type, email, data_enc) VALUES (?,?,?,?)',
            (name, 'microsoft', email, data_enc)
        )
        conn.commit()
        return cur.lastrowid
def add_imap_account(name: str, email: str, password: str,
                     imap_host: str, imap_port: int,
                     smtp_host: str, smtp_port: int,
                     insecure_tls: bool = False) -> int:
    """insecure_tls: il server SMTP ha un certificato self-signed.
    Opt-in esplicito, per questo account soltanto."""
    dati = {
        'password': password,
        'imap_host': imap_host,
        'imap_port': imap_port,
        'smtp_host': smtp_host,
        'smtp_port': smtp_port,
    }
    if insecure_tls:
        dati['insecure_tls'] = True
    data = json.dumps(dati)
    data_enc = _encrypt(data)
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            'INSERT INTO accounts (name, type, email, data_enc) VALUES (?,?,?,?)',
            (name, 'imap', email, data_enc)
        )
        conn.commit()
        return cur.lastrowid
def add_demo_account(name: str, email: str, seed_path: str) -> int:
    """Account con la casella su file (demo_mailbox): niente rete, niente
    credenziali. Serve per le riprese e per le prove a vuoto; l'installer
    non ne crea nessuno."""
    data_enc = _encrypt(json.dumps({'seed_path': seed_path}))
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            'INSERT INTO accounts (name, type, email, data_enc) VALUES (?,?,?,?)',
            (name, 'demo', email, data_enc)
        )
        conn.commit()
        return cur.lastrowid


def set_active_account(account_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('UPDATE accounts SET active=0')
        conn.execute('UPDATE accounts SET active=1 WHERE id=?', (account_id,))
        conn.commit()
def delete_account(account_id: int):
    """Cancella account + dati correlati nello stesso DB (identity, caldav).
    NB: le mail indicizzate sono in mail_memory.db (DB separato): vedi
    mail_memory.delete_account_data() per quelle."""
    gone = get_account_by_id(account_id)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('DELETE FROM accounts WHERE id=?', (account_id,))
        # Pulisci tabelle correlate (se esistono — try/except per migrazioni)
        for sql in (
            'DELETE FROM account_identity WHERE account_id=?',
            'DELETE FROM caldav_config WHERE account_id=?',
        ):
            try:
                conn.execute(sql, (account_id,))
            except Exception:
                pass
        conn.commit()
    if gone and gone.get('type') == 'microsoft':
        _forget_microsoft_tokens(gone)


def _forget_microsoft_tokens(gone: Dict) -> None:
    """A deleted Microsoft account's tokens go with it: out of the shared
    token file and out of the copies the other accounts keep. Not the
    tokens of an identity another account still signs in with (the same
    mailbox added twice): that account keeps its session. Never raises."""
    try:
        from . import auth as _auth
        remaining = [get_account_by_id(a['id']) for a in get_accounts()
                     if a.get('type') == 'microsoft']
        still_used = set().union(*(microsoft_names(a) for a in remaining)) if remaining else set()
        names = microsoft_names(gone) - still_used
        _auth.forget_identities(names, others_remain=bool(remaining))
        for name in names:
            _strip_identity_from_other_accounts(name)
    except Exception as e:
        print(f'[ACCOUNTS] forget tokens: {type(e).__name__}: {e}')


def _strip_identity_from_other_accounts(email: str) -> None:
    """Take a deleted account's tokens out of the copies the other
    Microsoft accounts keep. Each account used to save the whole shared
    token file, so an account signed in later held the earlier ones'
    tokens too. Never raises."""
    try:
        from . import auth as _auth
        for acc in get_accounts():
            if acc.get('type') != 'microsoft':
                continue
            full = get_account_by_id(acc['id']) or {}
            kept = (full.get('data') or {}).get('token_cache') or ''
            cleaned = _auth.without_identity(kept, email)
            if cleaned != kept:
                update_microsoft_token(acc['id'], cleaned)
    except Exception as e:
        print(f'[ACCOUNTS] strip identity: {type(e).__name__}: {e}')
def set_insecure_tls(account_id: int, on: bool) -> bool:
    """Accende o spegne l'eccezione TLS di un account IMAP (certificato
    self-signed). Ritorna False se l'account non e' IMAP."""
    acc = get_account_by_id(account_id)
    if not acc or acc.get('type') != 'imap':
        return False
    data = dict(acc.get('data') or {})
    if on:
        data['insecure_tls'] = True
    else:
        data.pop('insecure_tls', None)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('UPDATE accounts SET data_enc=? WHERE id=?',
                     (_encrypt(json.dumps(data)), account_id))
        conn.commit()
    return True


def update_demo_seed(account_id: int, seed_path: str, email: str = '') -> None:
    """Cambia il file da cui pesca un account demo. Serve a passare da una
    casella all'altra (per esempio fra italiano e inglese) senza rifare
    l'account e senza perdere le identity, che sono agganciate al suo id."""
    data_enc = _encrypt(json.dumps({'seed_path': seed_path}))
    with sqlite3.connect(DB_PATH) as conn:
        if email:
            conn.execute('UPDATE accounts SET data_enc=?, email=? WHERE id=? AND type=?',
                         (data_enc, email, account_id, 'demo'))
        else:
            conn.execute('UPDATE accounts SET data_enc=? WHERE id=? AND type=?',
                         (data_enc, account_id, 'demo'))
        conn.commit()


def microsoft_names(account: Optional[Dict]) -> set:
    """The sign-in names a Microsoft account's tokens can be filed under,
    lower case: its address, the sign-in name saved with it and, when the
    copy of the tokens it keeps holds one identity only, that one's."""
    if not account or account.get('type') != 'microsoft':
        return set()
    data = account.get('data') or {}
    names = {str(account.get('email') or '').strip().lower(),
             str(data.get('username') or '').strip().lower()}
    from . import auth as _auth
    held = _auth.identity_names(data.get('token_cache') or '')
    if len(held) == 1:
        names.add(held[0])
    names.discard('')
    return names


def microsoft_sign_in_name(account: Optional[Dict]) -> str:
    """The name to look this account's tokens up by: the sign-in name
    saved with it, or its address when none was saved (the two are the
    same for most accounts)."""
    data = (account or {}).get('data') or {}
    return str(data.get('username') or (account or {}).get('email') or '')


def find_microsoft_account(email: str, username: str = '') -> Optional[int]:
    """The id of the Microsoft account with this address, or signed in
    with this name, or None."""
    wanted = {str(email or '').strip().lower(), str(username or '').strip().lower()} - {''}
    if not wanted:
        return None
    for listed in get_accounts():
        if listed.get('type') != 'microsoft':
            continue
        if wanted & microsoft_names(get_account_by_id(listed['id'])):
            return listed['id']
    return None


def save_microsoft_sign_in(name: str, email: str, token_cache: str, username: str = '') -> int:
    """The account that just signed in, made active: the one already
    there with that address or sign-in name, which gets the new tokens,
    or a new one. Signing in again, from the console or from the command
    line, must not leave two copies of the same mailbox."""
    acc_id = find_microsoft_account(email, username)
    if acc_id is None:
        acc_id = add_microsoft_account(name, email, token_cache, username)
    else:
        update_microsoft_token(acc_id, token_cache, username)
    set_active_account(acc_id)
    return acc_id


def update_microsoft_token(account_id: int, token_cache: str, username: str = ''):
    """Replace the tokens kept with a Microsoft account. What else is kept
    with it (its sign-in name) stays; username, when given, replaces it."""
    kept = dict((get_account_by_id(account_id) or {}).get('data') or {})
    kept['token_cache'] = token_cache
    if username:
        kept['username'] = username
    data = json.dumps(kept)
    data_enc = _encrypt(data)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('UPDATE accounts SET data_enc=? WHERE id=?', (data_enc, account_id))
        conn.commit()
PROVIDERS = {
    'aruba': {
        'imap_host': 'imaps.aruba.it', 'imap_port': 993,
        'smtp_host': 'smtps.aruba.it', 'smtp_port': 465,
    },
    'gmail': {
        'imap_host': 'imap.gmail.com', 'imap_port': 993,
        'smtp_host': 'smtp.gmail.com',  'smtp_port': 587,
    },
    'outlook': {
        'imap_host': 'outlook.office365.com', 'imap_port': 993,
        'smtp_host': 'smtp.office365.com',    'smtp_port': 587,
    },
    'libero': {
        'imap_host': 'imapmail.libero.it', 'imap_port': 993,
        'smtp_host': 'smtp.libero.it',     'smtp_port': 465,
    },
    'custom': {
        'imap_host': '', 'imap_port': 993,
        'smtp_host': '', 'smtp_port': 465,
    },
}

# ── IDENTITY PER ACCOUNT ─────────────────────────────────────────────────────

def _init_identity_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS account_identity (
                account_id        INTEGER PRIMARY KEY,
                who_am_i          TEXT DEFAULT '',
                what_i_do         TEXT DEFAULT '',
                tone              TEXT DEFAULT '',
                key_info          TEXT DEFAULT '',
                file_paths        TEXT DEFAULT '[]',
                folder_identities TEXT DEFAULT '{}',
                updated_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Migrazione: aggiungi colonna se non esiste
        try:
            conn.execute("ALTER TABLE account_identity ADD COLUMN folder_identities TEXT DEFAULT '{}'")
            conn.commit()
        except Exception:
            pass
        conn.commit()

_init_identity_db()

def _init_caldav_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS caldav_config (
                account_id   INTEGER PRIMARY KEY,
                caldav_url   TEXT NOT NULL,
                calendar_url TEXT DEFAULT '',
                enabled      INTEGER DEFAULT 1,
                updated_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()

_init_caldav_db()


def get_caldav_config(account_id: int) -> Optional[Dict]:
    """Ritorna config CalDAV per un account, o None se non configurato."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            'SELECT * FROM caldav_config WHERE account_id=? AND enabled=1',
            (account_id,)
        ).fetchone()
        return dict(row) if row else None


def set_caldav_config(account_id: int, caldav_url: str, calendar_url: str = '') -> Dict:
    """Salva/aggiorna config CalDAV per un account."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO caldav_config (account_id, caldav_url, calendar_url, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(account_id) DO UPDATE SET
                caldav_url   = excluded.caldav_url,
                calendar_url = excluded.calendar_url,
                enabled      = 1,
                updated_at   = CURRENT_TIMESTAMP
        """, (account_id, caldav_url, calendar_url or ''))
        conn.commit()
    return get_caldav_config(account_id)


def delete_caldav_config(account_id: int):
    """Disabilita CalDAV per un account."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            'UPDATE caldav_config SET enabled=0 WHERE account_id=?',
            (account_id,)
        )
        conn.commit()


def get_identity(account_id: int) -> dict:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            'SELECT * FROM account_identity WHERE account_id=?', (account_id,)
        ).fetchone()
        if not row:
            return {
                'account_id': account_id,
                'who_am_i': '', 'what_i_do': '',
                'tone': '', 'key_info': '', 'file_paths': [],
                'folder_identities': {},
            }
        d = dict(row)
        try:
            d['file_paths'] = json.loads(d.get('file_paths') or '[]')
        except Exception:
            d['file_paths'] = []
        try:
            d['folder_identities'] = json.loads(d.get('folder_identities') or '{}')
        except Exception:
            d['folder_identities'] = {}
        return d


def set_identity(account_id: int, who_am_i: str = '', what_i_do: str = '',
                 tone: str = '', key_info: str = '', file_paths=None) -> dict:
    fp_json = json.dumps(file_paths or [], ensure_ascii=False)
    # Copia di cio' che c'e' ADESSO, prima di sovrascriverlo: e' l'unico
    # istante in cui la versione precedente esiste ancora. Le copie
    # restano in %APPDATA%, mai nel repository, che e' pubblico.
    try:
        from gigamail.core import identity_backup
        identity_backup.snapshot(account_id, get_identity(account_id))
    except Exception:
        pass  # una copia mancata non deve impedire la modifica
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO account_identity
                (account_id, who_am_i, what_i_do, tone, key_info, file_paths, updated_at)
            VALUES (?,?,?,?,?,?, CURRENT_TIMESTAMP)
            ON CONFLICT(account_id) DO UPDATE SET
                who_am_i   = excluded.who_am_i,
                what_i_do  = excluded.what_i_do,
                tone       = excluded.tone,
                key_info   = excluded.key_info,
                file_paths = excluded.file_paths,
                updated_at = CURRENT_TIMESTAMP
        """, (account_id, who_am_i, what_i_do, tone, key_info, fp_json))
        conn.commit()
    return get_identity(account_id)


def get_folder_identity(account_id: int, folder_id: str) -> dict:
    """Restituisce l'identity specifica per una cartella."""
    identity = get_identity(account_id)
    folder_identities = identity.get('folder_identities') or {}
    return folder_identities.get(folder_id, {})


def set_folder_identity(account_id: int, folder_id: str,
                        who_am_i: str = '', what_i_do: str = '',
                        tone: str = '', key_info: str = '',
                        file_paths=None) -> dict:
    """Salva identity specifica per una cartella."""
    identity = get_identity(account_id)
    folder_identities = identity.get('folder_identities') or {}
    folder_identities[folder_id] = {
        'who_am_i': who_am_i,
        'what_i_do': what_i_do,
        'tone': tone,
        'key_info': key_info,
        'file_paths': file_paths or [],
    }
    fi_json = json.dumps(folder_identities, ensure_ascii=False)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO account_identity (account_id, folder_identities, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(account_id) DO UPDATE SET
                folder_identities = excluded.folder_identities,
                updated_at = CURRENT_TIMESTAMP
        """, (account_id, fi_json))
        conn.commit()
    return get_identity(account_id)


def delete_folder_identity(account_id: int, folder_id: str) -> dict:
    """Rimuove identity specifica per una cartella."""
    identity = get_identity(account_id)
    folder_identities = identity.get('folder_identities') or {}
    folder_identities.pop(folder_id, None)
    fi_json = json.dumps(folder_identities, ensure_ascii=False)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            UPDATE account_identity SET folder_identities=?, updated_at=CURRENT_TIMESTAMP
            WHERE account_id=?
        """, (fi_json, account_id))
        conn.commit()
    return get_identity(account_id)

# ── CALENDARIO PRINCIPALE ─────────────────────────────────────────────────────

def _init_calendar_primary_db():
    with sqlite3.connect(DB_PATH) as conn:
        try:
            conn.execute("ALTER TABLE accounts ADD COLUMN calendar_primary INTEGER DEFAULT 0")
            conn.commit()
        except Exception:
            pass

_init_calendar_primary_db()


def set_calendar_primary(account_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("UPDATE accounts SET calendar_primary=0")
        conn.execute("UPDATE accounts SET calendar_primary=1 WHERE id=?", (account_id,))
        conn.commit()


def get_calendar_primary() -> Optional[int]:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT id FROM accounts WHERE calendar_primary=1 LIMIT 1"
        ).fetchone()
        if row:
            return row[0]
        row = conn.execute(
            "SELECT id FROM accounts WHERE type='microsoft' LIMIT 1"
        ).fetchone()
        return row[0] if row else None

# ── IDENTITA' GOOGLE (calendario + drive) ─────────────────────────────────────
# Volutamente FUORI dalla tabella accounts: quella governa la POSTA, dove
# ogni ramo di mail_router decide con `type == 'microsoft'` e in tutti gli
# altri casi cade su IMAP. Un type='google' finirebbe silenziosamente sul
# ramo IMAP. Calendario e Drive non passano dal router della posta, quindi
# vivono in una tabella propria e non toccano nulla di esistente.

def _init_google_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS google_identity (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                email            TEXT NOT NULL UNIQUE,
                name             TEXT DEFAULT '',
                data_enc         TEXT NOT NULL,
                calendar_primary INTEGER DEFAULT 0,
                created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()

_init_google_db()


def _google_row_to_dict(row, with_secrets: bool = False) -> Dict:
    g = dict(row)
    enc = g.pop('data_enc', None)
    if with_secrets and enc:
        try:
            g['data'] = json.loads(_decrypt(enc))
        except Exception:
            g['data'] = {}
    return g


def list_google_identities() -> List[Dict]:
    """Identita' Google salvate, SENZA segreti: [{id, email, name,
    calendar_primary, created_at}]."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            'SELECT id, email, name, calendar_primary, created_at '
            'FROM google_identity ORDER BY id'
        ).fetchall()
        return [dict(r) for r in rows]


def get_google_identity(email: str = None) -> Optional[Dict]:
    """Identita' Google con i segreti decifrati. Senza email ritorna quella
    marcata come primaria per il calendario, altrimenti la prima."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        if email:
            row = conn.execute(
                'SELECT * FROM google_identity WHERE lower(email)=lower(?)',
                (email,)
            ).fetchone()
        else:
            row = conn.execute(
                'SELECT * FROM google_identity WHERE calendar_primary=1 LIMIT 1'
            ).fetchone()
            if not row:
                row = conn.execute(
                    'SELECT * FROM google_identity ORDER BY id LIMIT 1'
                ).fetchone()
        return _google_row_to_dict(row, with_secrets=True) if row else None


def save_google_identity(email: str, name: str, data: Dict) -> int:
    """Salva o aggiorna l'identita' Google. `data` contiene refresh_token e
    scope concessi, cifrati con la stessa chiave Fernet degli account (su
    Windows protetta con DPAPI). Se e' la prima identita' diventa primaria."""
    email = (email or '').strip().lower()
    if not email:
        raise ValueError('save_google_identity: email mancante')
    data_enc = _encrypt(json.dumps(data))
    with sqlite3.connect(DB_PATH) as conn:
        first = conn.execute('SELECT COUNT(*) FROM google_identity').fetchone()[0] == 0
        conn.execute("""
            INSERT INTO google_identity (email, name, data_enc, calendar_primary)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(email) DO UPDATE SET
                name     = excluded.name,
                data_enc = excluded.data_enc
        """, (email, name or '', data_enc, 1 if first else 0))
        conn.commit()
        row = conn.execute(
            'SELECT id FROM google_identity WHERE lower(email)=lower(?)', (email,)
        ).fetchone()
        return row[0] if row else 0


def delete_google_identity(email: str) -> bool:
    """Rimuove un'identita' Google (revoca locale: il refresh token sparisce)."""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            'DELETE FROM google_identity WHERE lower(email)=lower(?)', (email,)
        )
        conn.commit()
        return cur.rowcount > 0


def set_google_calendar_primary(email: str):
    """Marca quale identita' Google serve il calendario."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('UPDATE google_identity SET calendar_primary=0')
        conn.execute(
            'UPDATE google_identity SET calendar_primary=1 WHERE lower(email)=lower(?)',
            (email,)
        )
        conn.commit()

# -- PROVIDER DEL CALENDARIO --------------------------------------------------
# Con Google collegato ci sono due backend possibili. La scelta e' esplicita
# e persistente: NON si deduce dall'ultimo login, altrimenti collegare Drive
# sposterebbe di nascosto il calendario di chi usa Microsoft da anni.

def _init_settings_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS app_setting (
                key   TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        conn.commit()

_init_settings_db()


def get_setting(key: str, default: str = '') -> str:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute('SELECT value FROM app_setting WHERE key=?', (key,)).fetchone()
        return row[0] if row else default


def set_setting(key: str, value: str):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO app_setting (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """, (key, str(value)))
        conn.commit()


def get_calendar_provider() -> str:
    """'google' o 'microsoft'. Scelta esplicita se c'e'; altrimenti Google
    solo quando e' l'unica strada possibile, cioe' nessun account Microsoft
    configurato. Il default resta 'microsoft': un'installazione esistente
    non cambia comportamento per il solo fatto di aver collegato Google."""
    scelta = (get_setting('calendar_provider') or '').strip().lower()
    if scelta in ('google', 'microsoft'):
        return scelta
    ha_google = bool(list_google_identities())
    with sqlite3.connect(DB_PATH) as conn:
        ha_ms = conn.execute(
            "SELECT 1 FROM accounts WHERE type='microsoft' LIMIT 1"
        ).fetchone() is not None
    if ha_google and not ha_ms:
        return 'google'
    return 'microsoft'


def set_calendar_provider(provider: str):
    provider = (provider or '').strip().lower()
    if provider not in ('google', 'microsoft'):
        raise ValueError("provider deve essere 'google' o 'microsoft'")
    set_setting('calendar_provider', provider)
