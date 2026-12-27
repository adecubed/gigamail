"""
auth.py — Microsoft Graph OAuth2 via MSAL.
Gestisce login, token refresh, persistenza token in locale.
"""

import json
import os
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


def _get_app():
    cache_json = ''
    if os.path.exists(TOKEN_PATH):
        with open(TOKEN_PATH, 'r') as f:
            cache_json = f.read()
    return _build_app(cache_json)


def _save_cache(cache):
    if cache.has_state_changed:
        with open(TOKEN_PATH, 'w') as f:
            f.write(cache.serialize())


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
    """
    if login_flow_expired(flow):
        return None, LOGIN_EXPIRED
    app, cache = _get_app()

    # Keep expires_in/interval in the flow: msal times its polling on them.
    # Wait the minimum interval Microsoft asks for before the check.
    try:
        interval = int(flow.get('interval', 5))
    except Exception:
        interval = 5
    time.sleep(min(interval, 5))

    # A copy goes to the library: whatever it does to it, the caller's
    # flow is the one that is tried again.
    try:
        result = app.acquire_token_by_device_flow(
            dict(flow),
            exit_condition=lambda f: True,
        )
    except Exception as e:
        print(f"[AUTH] complete_login: {type(e).__name__}: {e}")
        return None, LOGIN_FAILED

    _save_cache(cache)
    if 'access_token' in result:
        return result, LOGIN_DONE
    error = result.get('error')
    if error in _PENDING_ERRORS:
        return None, LOGIN_PENDING
    print(f"[AUTH] complete_login: {error} - {result.get('error_description')}")
    return None, LOGIN_EXPIRED if error in _EXPIRED_ERRORS else LOGIN_FAILED


def complete_login(flow: dict):
    """msal's result when the sign-in is done, False otherwise. See
    complete_login_status for why it does not block."""
    result, status = complete_login_status(flow)
    return result if status == LOGIN_DONE else False


def forget_identity(email: str, others_remain: bool) -> None:
    """Drop a deleted Microsoft account from the shared token file.

    Deleting an account left its tokens on disk: the file went on being
    read at every start and at every "is someone signed in?", for an
    account that was no longer there. With no Microsoft account left the
    whole file goes; otherwise only the identity with this address, so the
    other accounts keep theirs. Never raises: the account is deleted
    whether or not its tokens could be removed.
    """
    try:
        if not os.path.isfile(TOKEN_PATH):
            return
        if not others_remain:
            os.remove(TOKEN_PATH)
            return
        wanted = (email or '').strip().lower()
        if not wanted:
            return
        app, cache = _get_app()
        for identity in app.get_accounts():
            if str(identity.get('username', '')).strip().lower() == wanted:
                app.remove_account(identity)
        _save_cache(cache)
    except Exception as e:
        print(f"[AUTH] forget_identity: {type(e).__name__}: {e}")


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
