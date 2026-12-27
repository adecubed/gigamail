"""
auth.py — Microsoft Graph OAuth2 via MSAL.
Gestisce login, token refresh, persistenza token in locale.
"""

import json
import os
import threading
import time
from contextvars import ContextVar
from typing import NamedTuple, Optional

from dotenv import load_dotenv

from .data_paths import token_path as _token_path

load_dotenv()
try:
    from .data_paths import env_path as _user_env_path
    load_dotenv(str(_user_env_path()))
except Exception:
    pass


def _load_ms_config() -> dict:
    """
    Legge ms_config.json accanto a questo file. Contiene SOLO identificatori
    pubblici dell'app Azure (client_id, tenant_id, redirect_uri) - nessun segreto.
    Serve come fallback in produzione, dove il .env (con i segreti dev) non viene
    spedito. In sviluppo le variabili del .env hanno comunque la precedenza.
    """
    try:
        cfg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ms_config.json')
        if os.path.exists(cfg_path):
            with open(cfg_path, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print(f"[AUTH] ms_config.json non leggibile: {e}")
    return {}


_MS_CFG = _load_ms_config()

# Precedenza: variabile d'ambiente (.env, dev) -> ms_config.json (prod) -> default
CLIENT_ID     = os.getenv('MS_CLIENT_ID')     or _MS_CFG.get('client_id')
CLIENT_SECRET = os.getenv('MS_CLIENT_SECRET')  # solo dev/confidential; device flow non lo usa
TENANT_ID     = os.getenv('MS_TENANT_ID')     or _MS_CFG.get('tenant_id')    or 'common'
REDIRECT_URI  = os.getenv('MS_REDIRECT_URI')  or _MS_CFG.get('redirect_uri') or 'http://localhost'

if not CLIENT_ID:
    print("[AUTH] ATTENZIONE: CLIENT_ID assente (né MS_CLIENT_ID né ms_config.json) — il login Microsoft fallira con 400")
TOKEN_PATH = str(_token_path('.token_cache.json'))

SCOPES = [
    'Mail.Read',
    'Mail.Send',
    'Mail.ReadWrite',
    'Calendars.ReadWrite',
    'Files.ReadWrite',
    'User.Read',
]

AUTHORITY = f'https://login.microsoftonline.com/{TENANT_ID}'


class LoginUnavailable(Exception):
    """Microsoft did not give a device code: a sign-in cannot be started
    now. The message is Microsoft's reason."""


class AuthRequired(Exception):
    """Nessun token valido per l'account richiesto: serve un login esplicito
    (CLI `gigamail login` o console). get_token NON avvia mai flussi
    interattivi da solo: dentro un server bloccherebbe la richiesta."""


# Contesto account corrente: impostato da mail_router quando l'account
# risolto e' Microsoft. email seleziona l'identita' msal giusta nella cache
# (fix multi-account: prima si prendeva sempre accounts[0], "l'ultimo login
# vince"); seed e' il token_cache serializzato salvato nel DB account, usato
# se l'identita' non e' (piu') nella cache globale.
class _AccountContext(NamedTuple):
    email: Optional[str] = None
    account_id: Optional[int] = None
    seed: Optional[str] = None


# Each request/thread gets its own immutable value; never mutate a shared dict.
_EMPTY_CONTEXT = _AccountContext()
_current: ContextVar[_AccountContext] = ContextVar(
    'microsoft_account', default=_EMPTY_CONTEXT)


def set_current_account(email: str, account_id=None, token_cache_json: str = None):
    _current.set(_AccountContext(
        (email or '').strip().lower() or None, account_id, token_cache_json or None))


def clear_current_account():
    set_current_account('', None, None)


def _msal():
    """msal, loaded at the first Microsoft sign-in or token refresh and not
    when this module is imported: the backend and the watcher start without
    it, and an install with no Microsoft account never loads it. Kept in the
    module's globals as `msal`, where tests replace it."""
    lib = globals().get('msal')
    if lib is None:
        import msal as lib
        globals()['msal'] = lib
    return lib


def __getattr__(name):
    # `auth.msal` from outside still gives the library (and loads it).
    if name == 'msal':
        return _msal()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _build_app(cache_json: str = ''):
    lib = _msal()
    cache = lib.SerializableTokenCache()
    if cache_json:
        cache.deserialize(cache_json)
    app = lib.PublicClientApplication(
        CLIENT_ID,
        authority=AUTHORITY,
        token_cache=cache,
    )
    return app, cache


# One at a time on the shared token file, within this process: read it,
# use it, write it back. Without it a request that had read the file
# before an account was deleted wrote the deleted identity back after.
# (The watcher and the MCP server are other processes: for those see
# _write_token_file.)
_token_file_lock = threading.RLock()


def _get_app():
    cache_json = ''
    if os.path.exists(TOKEN_PATH):
        with open(TOKEN_PATH, 'r') as f:
            cache_json = f.read()
    return _build_app(cache_json)


def _save_cache(cache):
    if cache.has_state_changed:
        _write_token_file(cache.serialize())


def _write_token_file(text: str) -> None:
    """Write the shared token file, without the identities of deleted
    accounts. Whoever writes it (this backend, the watcher, the MCP
    server) may have read it before an account was deleted: the list of
    forgotten sign-in names is read at the moment of writing, and once
    more after, so a deletion that lands in between is not undone."""
    seen = forgotten_identities()
    with open(TOKEN_PATH, 'w') as f:
        f.write(_without_identities(text, seen))
    again = forgotten_identities()
    if again != seen:
        with open(TOKEN_PATH, 'w') as f:
            f.write(_without_identities(text, again))


# Sign-in names of deleted Microsoft accounts. A name comes off the list
# when that identity signs in again.
def _forgotten_path() -> str:
    return str(_token_path('.ms_forgotten.json'))


def forgotten_identities() -> frozenset:
    try:
        with open(_forgotten_path(), 'r', encoding='utf-8') as f:
            return frozenset(str(n).strip().lower() for n in json.load(f) if str(n).strip())
    except FileNotFoundError:
        return frozenset()
    except Exception as e:
        print(f"[AUTH] forgotten identities not read: {type(e).__name__}: {e}")
        return frozenset()


def _set_forgotten(names) -> None:
    path = _forgotten_path()
    names = sorted({str(n).strip().lower() for n in names if str(n).strip()})
    if not names:
        if os.path.exists(path):
            os.remove(path)
        return
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(names, f)


def _without_identities(text: str, names) -> str:
    for name in names:
        text = without_identity(text, name)
    return text


def signed_in_username(result: dict, fallback: str = '') -> str:
    """The name msal files an identity under, from the answer to a sign-in:
    the sign-in name in the id token, which is not always the address of
    the mailbox. Same order as msal's own."""
    claims = (result or {}).get('id_token_claims') or {}
    return str(claims.get('preferred_username') or claims.get('upn') or fallback or '').strip()


def _match_account(app, context=None):
    """Seleziona l'identita' msal del contesto corrente. Con un'email
    impostata NON si ripiega mai su un'altra identita'."""
    accounts = app.get_accounts()
    email = (context or _current.get()).email
    if email:
        for a in accounts:
            if str(a.get('username', '')).strip().lower() == email:
                return a
        return None
    return accounts[0] if accounts else None


def _persist_seed(cache, context=None):
    """Riporta nel DB account il token cache aggiornato (refresh compresi)."""
    context = context or _current.get()
    if context.account_id is None or not cache.has_state_changed:
        return
    try:
        from . import accounts as _acc
        _acc.update_microsoft_token(context.account_id, cache.serialize())
    except Exception as e:
        print(f'[AUTH] persistenza token account {context.account_id}: {e}')


def get_token() -> str:
    """Access token valido per l'account del contesto corrente (o l'unico
    disponibile). Solo acquisizione silenziosa: mai flussi interattivi."""
    context = _current.get()
    with _token_file_lock:
        return _get_token(context)


def _get_token(context) -> str:
    app, cache = _get_app()
    acct = _match_account(app, context)
    from_seed = False

    if acct is None and context.seed:
        # l'identita' non e' nella cache globale: usa la copia per-account
        app, cache = _build_app(context.seed)
        acct = _match_account(app, context)
        from_seed = True

    if acct is not None:
        result = app.acquire_token_silent(SCOPES, account=acct)
        if from_seed:
            _persist_seed(cache, context)
        else:
            _save_cache(cache)
        if result and 'access_token' in result:
            return result['access_token']

    who = context.email or 'account Microsoft'
    raise AuthRequired(
        f"Nessun token valido per {who}: esegui il login "
        f"(CLI: gigamail login, oppure dalla console)."
    )


def get_login_url() -> dict:
    """Ritorna url e user_code per il device flow — usato dalla console."""
    app, _ = _get_app()
    flow = app.initiate_device_flow(scopes=SCOPES)
    if not flow.get('user_code') or not flow.get('device_code'):
        # Microsoft answered with an error and no code: there is no
        # sign-in to keep, and nothing to show.
        raise LoginUnavailable(str(
            flow.get('error_description') or flow.get('error') or 'no device code')[:300])
    flow[_LAST_CHECK] = time.time()   # the first check is one interval from now
    return {
        'verification_uri': flow.get('verification_uri'),
        'user_code': flow.get('user_code'),
        'message': flow.get('message'),
        'flow': flow,
    }


# How an attempt to finish a device-code sign-in ended.
LOGIN_DONE = 'done'          # signed in
LOGIN_PENDING = 'pending'    # the code has not been entered (or approved) yet
LOGIN_EXPIRED = 'expired'    # the code ran out: a new one is needed
LOGIN_FAILED = 'failed'      # Microsoft refused it, or the request failed

_PENDING_ERRORS = ('authorization_pending', 'slow_down')
_EXPIRED_ERRORS = ('expired_token', 'code_expired')


def login_flow_expired(flow: dict) -> bool:
    """True when the device code of this flow has run out. A flow with no
    expiry recorded is taken as still good: Microsoft says if it is not."""
    expires_at = (flow or {}).get('expires_at')
    if expires_at is None:
        return False
    try:
        return float(expires_at) <= time.time()
    except (TypeError, ValueError):
        return True


def complete_login_status(flow: dict):
    """One non-blocking check of a device-code sign-in: (result, status).

    result is msal's answer when status is LOGIN_DONE (it holds the access
    token and the id token claims of the account that just signed in: the
    caller uses those, and does not fetch a token with no context, which
    with several accounts could belong to another identity); None otherwise.

    One check and not msal's own polling loop: the user has already been
    told to enter the code, and polling would hold the worker and hammer
    Microsoft. LOGIN_PENDING means "ask again": the flow is still good.

    The flow is updated in place (when it was last checked, a longer
    interval after "slow_down"): the caller keeps it and stores it.
    """
    if login_flow_expired(flow):
        return None, LOGIN_EXPIRED

    # Microsoft sets how often the code may be checked (RFC 8628: at least
    # `interval` seconds apart, five more after each "slow_down"). The flow
    # carries when it was last checked, so a click that comes later than
    # that waits for nothing, and one that comes early waits only the rest.
    wait = _seconds_until_next_check(flow)
    if wait > 0:
        time.sleep(wait)
    flow[_LAST_CHECK] = time.time()

    with _token_file_lock:
        app, cache = _get_app()
        try:
            result = app.acquire_token_by_device_flow(
                flow,
                exit_condition=lambda f: True,   # one check, no polling loop
            )
        except Exception as e:
            print(f"[AUTH] complete_login: {type(e).__name__}: {e}")
            return None, LOGIN_FAILED
        if 'access_token' in result:
            # Signed in again: this identity is no longer one to keep out
            # of the file (before the file is written, or it would be).
            name = signed_in_username(result).lower()
            if name:
                _set_forgotten(forgotten_identities() - {name})
            # The tokens of this sign-in, as this process holds them now.
            # Taken here and not read back from the file later: another
            # process (the watcher refreshing another account) can write
            # the file in between from what it read before this sign-in,
            # and the file would then hold the other account and not
            # this one.
            # Serializing marks the cache as saved, so the text is written
            # here and not left to _save_cache.
            own = cache.serialize()
            result[_OWN_CACHE] = own
            _write_token_file(own)
        else:
            _save_cache(cache)

    if 'access_token' in result:
        return result, LOGIN_DONE
    error = result.get('error')
    # After "slow_down" the next checks are five seconds further apart
    # (RFC 8628): msal itself adds them to flow["interval"], which is why
    # the flow, and not a copy, is given to it and then stored.
    if error in _PENDING_ERRORS:
        return None, LOGIN_PENDING
    print(f"[AUTH] complete_login: {error} - {result.get('error_description')}")
    return None, LOGIN_EXPIRED if error in _EXPIRED_ERRORS else LOGIN_FAILED


_OWN_CACHE = 'gm_token_cache'    # in a completed sign-in's result: its own token cache
_LAST_CHECK = 'gm_last_check'    # when the code was last checked (time.time)
_DEFAULT_INTERVAL = 5


def _interval(flow: dict) -> int:
    try:
        return max(1, int(flow.get('interval', _DEFAULT_INTERVAL)))
    except (TypeError, ValueError):
        return _DEFAULT_INTERVAL


def _seconds_until_next_check(flow: dict) -> float:
    """How long before this flow's code may be checked again. A flow never
    checked counts from when the code was issued (`gm_last_check` is set
    then); one with no record at all waits a whole interval."""
    interval = _interval(flow)
    try:
        last = float(flow[_LAST_CHECK])
    except (KeyError, TypeError, ValueError):
        return float(interval)
    return max(0.0, min(float(interval), last + interval - time.time()))


def complete_login(flow: dict):
    """msal's result when the sign-in is done, False otherwise. See
    complete_login_status for why it does not block."""
    result, status = complete_login_status(flow)
    return result if status == LOGIN_DONE else False


def _split_identities(cache_json: str, email: str, keep: bool) -> str:
    """The token cache with `email`'s identity alone (keep=True) or taken
    out (keep=False).

    Done on the saved text, not through the msal application: building
    one asks Microsoft for its configuration, and removing a deleted
    account's tokens must work offline too. The format is msal's own:
    sections of entries, each entry of an identity carrying its
    `home_account_id`; the Account entry carries the sign-in name.
    Asked to take an identity out, anything that cannot be read or that
    does not hold it comes back unchanged. Asked for one identity alone,
    the same cases give '': other accounts' tokens are never handed back
    as this account's.
    """
    wanted = (email or '').strip().lower()
    if not cache_json or not wanted:
        return '' if keep else (cache_json or '')
    try:
        data = json.loads(cache_json)
        accounts = data.get('Account') or {}
        mine = {entry.get('home_account_id') for entry in accounts.values()
                if isinstance(entry, dict)
                and str(entry.get('username', '')).strip().lower() == wanted}
        mine.discard(None)
        if not mine:
            return '' if keep else cache_json
        for section, entries in data.items():
            if not isinstance(entries, dict):
                continue
            data[section] = {
                key: entry for key, entry in entries.items()
                if not (isinstance(entry, dict) and 'home_account_id' in entry)
                or (entry['home_account_id'] in mine) == keep}
        return json.dumps(data)
    except Exception as e:
        print(f"[AUTH] token cache not split: {type(e).__name__}: {e}")
        return '' if keep else cache_json


def only_identity(cache_json: str, email: str) -> str:
    """This token cache with every identity but `email`'s taken out.

    The copy kept with each account used to be the whole shared file: an
    account signed in after another carried the other's tokens too, and
    they stayed there after that other account was deleted.
    """
    return _split_identities(cache_json, email, keep=True)


def without_identity(cache_json: str, email: str) -> str:
    """This token cache with `email`'s identity taken out."""
    return _split_identities(cache_json, email, keep=False)


def signed_in_account(result: dict):
    """(name, mailbox address, sign-in name, tokens) of the account a
    sign-in just completed for, from msal's result: asked of Microsoft
    with the token of that very sign-in, so with several accounts it
    cannot be another identity's. The tokens are that identity's only,
    not the other Microsoft accounts' that share the file."""
    import requests
    claims = result.get('id_token_claims', {}) if isinstance(result, dict) else {}
    me = requests.get(
        'https://graph.microsoft.com/v1.0/me',
        headers={'Authorization': f"Bearer {result['access_token']}"}, timeout=15,
    ).json()
    email_addr = (me.get('mail') or me.get('userPrincipalName')
                  or claims.get('preferred_username') or 'microsoft_user')
    name = me.get('displayName') or claims.get('name') or 'Account Microsoft'
    username = signed_in_username(result, fallback=email_addr)
    own = result.get(_OWN_CACHE) if isinstance(result, dict) else None
    if own is None:
        # A result that does not carry its cache: the file, as before.
        with _token_file_lock:
            with open(TOKEN_PATH, 'r', encoding='utf-8') as f:
                own = f.read()
    return name, email_addr, username, only_identity(own, username)


def forget_identities(names, others_remain: bool) -> None:
    """Drop a deleted Microsoft account from the shared token file.

    `names` are the sign-in names it may be filed under (its address, and
    the sign-in name when that differs). Deleting an account left its
    tokens on disk: the file went on being read at every start and at
    every "is someone signed in?", for an account that was no longer
    there. With no Microsoft account left the whole file goes; otherwise
    only these identities, so the other accounts keep theirs.

    The names are first written to the list every writer of the file
    honours (_write_token_file): the watcher and the MCP server are other
    processes, and one that had read the file before the deletion would
    otherwise write the identity back after it.

    Never raises: the account is deleted whether or not its tokens could
    be removed.
    """
    names = {str(n).strip().lower() for n in names if str(n or '').strip()}
    try:
        with _token_file_lock:
            if names:
                _set_forgotten(forgotten_identities() | names)
            if not os.path.isfile(TOKEN_PATH):
                return
            if not others_remain:
                os.remove(TOKEN_PATH)
                return
            with open(TOKEN_PATH, 'r') as f:
                before = f.read()
            after = _without_identities(before, names)
            if after != before:
                with open(TOKEN_PATH, 'w') as f:
                    f.write(after)
    except Exception as e:
        print(f"[AUTH] forget_identities: {type(e).__name__}: {e}")


def identity_names(cache_json: str) -> list:
    """The sign-in names a saved token cache holds, lower case."""
    try:
        entries = (json.loads(cache_json or '{}').get('Account') or {}).values()
        return sorted({str(e.get('username', '')).strip().lower()
                       for e in entries if isinstance(e, dict) and e.get('username')})
    except Exception:
        return []


def is_logged_in() -> bool:
    """Verifica se c'è un token valido in cache."""
    # No token file, nobody signed in: answer without loading msal. The
    # console asks this every 30 seconds, also with IMAP accounts only.
    if not os.path.isfile(TOKEN_PATH):
        return False
    try:
        app, cache = _get_app()
        accounts = app.get_accounts()
        if not accounts:
            return False
        result = app.acquire_token_silent(SCOPES, account=accounts[0])
        return result is not None and 'access_token' in result
    except Exception:
        return False


def logout():
    """Rimuove il token cache."""
    if os.path.exists(TOKEN_PATH):
        os.remove(TOKEN_PATH)
        print('[AUTH] Logout completato.')

def store_login_flow(flow: dict) -> None:
    """Salva il device flow in corso su disco. Serve a /auth/complete:
    tra start e complete il backend può riavviarsi o cambiare worker."""
    try:
        path = str(_token_path('.ms_login_flow.json'))
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(flow, f)
    except Exception as e:
        print(f"[AUTH] store_login_flow error: {e}")

def load_login_flow() -> dict:
    try:
        path = str(_token_path('.ms_login_flow.json'))
        if not os.path.exists(path):
            return {}
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"[AUTH] load_login_flow error: {e}")
        return {}

def clear_login_flow() -> None:
    try:
        path = str(_token_path('.ms_login_flow.json'))
        if os.path.exists(path):
            os.remove(path)
    except Exception as e:
        print(f"[AUTH] clear_login_flow error: {e}")
