"""
mail.py — Lettura, invio e gestione mail via Microsoft Graph API.
"""
from typing import Dict, List, Optional

import requests

from .addresses import split_addresses
from .auth import get_token

GRAPH_URL = 'https://graph.microsoft.com/v1.0'
def _headers() -> dict:
    return {'Authorization': f'Bearer {get_token()}', 'Content-Type': 'application/json'}
def get_messages(folder: str = 'inbox', top: int = 20, skip: int = 0) -> List[Dict]:
    url = f'{GRAPH_URL}/me/mailFolders/{folder}/messages'
    params = {
        '$top': top,
        '$skip': skip,
        '$select': 'id,subject,from,receivedDateTime,isRead,bodyPreview,hasAttachments',
        '$orderby': 'receivedDateTime desc',
    }
    res = requests.get(url, headers=_headers(), params=params, timeout=30)
    res.raise_for_status()
    return res.json().get('value', [])


def parent_folder_id(message_id: str) -> str:
    """The id of the folder this message is in."""
    res = requests.get(f'{GRAPH_URL}/me/messages/{message_id}', headers=_headers(),
                       params={'$select': 'parentFolderId'}, timeout=30)
    res.raise_for_status()
    return str(res.json().get('parentFolderId') or '')


def folder_id(folder: str) -> str:
    """The id of a folder named by its id or by one of Graph's own names
    ("inbox", "archive", "sentitems"): the same whatever the language of
    the mailbox, and never the id of another folder that only shares the
    name shown to the user. "" when there is no such folder."""
    res = requests.get(f'{GRAPH_URL}/me/mailFolders/{folder}', headers=_headers(),
                       params={'$select': 'id'}, timeout=30)
    if res.status_code in (400, 404):
        return ''
    res.raise_for_status()
    return str(res.json().get('id') or '')


def count_unread(folder: str = 'inbox', since_iso: str = '', cap: int = 99) -> int:
    """Unread mails received since `since_iso`, up to `cap`. Asks Graph for
    the ids only, filtered on its side: counting the badge used to download
    495 full messages, which Graph sometimes answered with 502."""
    url = f'{GRAPH_URL}/me/mailFolders/{folder}/messages'
    flt = 'isRead eq false'
    if since_iso:
        flt += f' and receivedDateTime ge {since_iso}'
    params = {'$filter': flt, '$select': 'id', '$top': int(cap)}
    res = requests.get(url, headers=_headers(), params=params, timeout=30)
    res.raise_for_status()
    return len(res.json().get('value', []))
def get_message(message_id: str) -> Dict:
    url = f'{GRAPH_URL}/me/messages/{message_id}'
    params = {'$select': 'id,subject,from,toRecipients,ccRecipients,receivedDateTime,body,bodyPreview,isRead,hasAttachments'}
    res = requests.get(url, headers=_headers(), params=params)
    if res.status_code == 404:
        # ID stale (mail spostata di cartella) o non trovata: segnala senza crashare
        raise ValueError(f"Messaggio Graph non trovato (404): {message_id}")
    res.raise_for_status()
    msg = res.json()

    # Allegati: su Graph sono una sotto-risorsa separata, non un campo $select
    if msg.get('hasAttachments'):
        try:
            att_url = f'{GRAPH_URL}/me/messages/{message_id}/attachments'
            att_params = {'$select': 'id,name,contentType,size,isInline'}
            att_res = requests.get(att_url, headers=_headers(), params=att_params)
            if att_res.ok:
                items = att_res.json().get('value', [])
                # Escludi gli allegati inline (loghi/firme nel corpo), tieni i veri allegati
                msg['attachments'] = [
                    {
                        'id': a.get('id'),
                        'name': a.get('name'),
                        'size': a.get('size'),
                        'type': a.get('contentType'),
                    }
                    for a in items
                    if not a.get('isInline', False)
                ]
        except Exception as e:
            print(f"[MAIL] attachments fetch error: {e}")
            msg['attachments'] = []

    try:
        mark_read(message_id)
    except Exception:
        pass
    return msg
def mark_read(message_id: str):
    url = f'{GRAPH_URL}/me/messages/{message_id}'
    requests.patch(url, headers=_headers(), json={'isRead': True})
def set_read_status(message_id: str, is_read: bool = True):
    url = f'{GRAPH_URL}/me/messages/{message_id}'
    requests.patch(url, headers=_headers(), json={'isRead': is_read})
def get_message_headers(message_id: str):
    """Intestazioni internet del messaggio come {nome-minuscolo: [valori]},
    per le barriere anti-spam delle regole (mail_guard). None = non
    recuperabili: il chiamante tratta fail-closed."""
    url = f'{GRAPH_URL}/me/messages/{message_id}'
    params = {'$select': 'internetMessageHeaders'}
    try:
        res = requests.get(url, headers=_headers(), params=params)
        res.raise_for_status()
        raw = res.json().get('internetMessageHeaders') or []
        out = {}
        for h in raw:
            name = str(h.get('name') or '').lower()
            if name:
                out.setdefault(name, []).append(str(h.get('value') or ''))
        return out or None
    except Exception as e:
        print(f'[MS get_message_headers] error: {e}')
        return None


def send_message(to: str, subject: str, body: str,
                 reply_to_id: str = None,
                 cc: list = None, bcc: list = None,
                 attachments: list = None, flower: bool = True) -> Dict:
    """Invia una mail. Supporta CC, BCC, reply e allegati (fileAttachment)."""
    def _recipients(addrs: list) -> list:
        return [{'emailAddress': {'address': a}} for a in (addrs or [])]

    def _graph_attachments(atts: list) -> list:
        """Converte [{name, data_b64, type}] in fileAttachment Graph."""
        out = []
        for a in (atts or []):
            b64 = a.get('data_b64') or a.get('contentBytes')
            if not b64:
                continue
            out.append({
                '@odata.type': '#microsoft.graph.fileAttachment',
                'name': a.get('name') or 'allegato',
                'contentType': a.get('type') or 'application/octet-stream',
                'contentBytes': b64,
            })
        return out

    graph_atts = _graph_attachments(attachments)

    if reply_to_id and not graph_atts:
        # Reply senza allegati: endpoint /reply (mantiene il thread)
        url = f'{GRAPH_URL}/me/messages/{reply_to_id}/reply'
        # Explicit recipients override Graph's default Reply-To routing and
        # preserve exactly the addresses approved by the user. Only the body
        # conflicts with comment; recipient properties are supported together.
        payload = {'comment': body, 'message': {
            'toRecipients': _recipients(split_addresses(to)),
            'ccRecipients': _recipients(split_addresses(cc)),
            'bccRecipients': _recipients(split_addresses(bcc)),
        }}
        res = requests.post(url, headers=_headers(), json=payload)
    else:
        # sendMail: invio nuovo o forward; supporta allegati inline (<~3MB totali)
        url = f'{GRAPH_URL}/me/sendMail'
        # A mail ending with "Sent via gigamail.ai" goes out as HTML, where
        # that line is a link; the reply above keeps Graph's own plain
        # comment, which carries the quoted thread.
        from .signature import html_body
        html = html_body(body, flower=flower)
        msg = {
            'subject': subject,
            'body': ({'contentType': 'HTML', 'content': html} if html
                     else {'contentType': 'Text', 'content': body}),
            'toRecipients': _recipients(split_addresses(to)),
        }
        if cc:
            msg['ccRecipients'] = _recipients(split_addresses(cc))
        if bcc:
            msg['bccRecipients'] = _recipients(split_addresses(bcc))
        if graph_atts:
            msg['attachments'] = graph_atts
        payload = {'message': msg}
        res = requests.post(url, headers=_headers(), json=payload)
    ok = res.status_code in (200, 202)
    requested = (len(split_addresses(to)) + len(split_addresses(cc))
                 + len(split_addresses(bcc)))
    # Graph risponde 202 Accepted senza corpo: non dice nulla per
    # destinatario, e l'espansione di gruppi/liste la fa lui dopo. Lo
    # dichiariamo invece di fingere un conteggio verificato.
    provider_result = {
        'provider': 'graph',
        'http_status': res.status_code,
        'request_id': res.headers.get('request-id') or res.headers.get('client-request-id'),
        'requested': requested,
        'accepted': None,  # non osservabile via sendMail
        'per_recipient_verified': False,
        'note': 'Graph sendMail returns 202 with no per-recipient result; '
                'group/alias expansion happens server-side after acceptance.',
    }
    if not ok:
        provider_result['error'] = f'HTTP {res.status_code}: {res.text[:300]}'
    return {
        'success': ok,
        'provider': 'microsoft',
        'sent_copy_saved': ok,
        'warning': None,
        'error': None if ok else f'HTTP {res.status_code}: {res.text[:300]}',
        'provider_result': provider_result,
    }
def attachment_listing(message_id: str) -> Dict:
    """Subject, sender and the attachments of a mail ({id, name, size,
    type}, inline images left out as in get_message), read without marking
    the mail as read and without downloading any content."""
    url = f'{GRAPH_URL}/me/messages/{message_id}'
    res = requests.get(url, headers=_headers(), params={'$select': 'id,subject,from'})
    if res.status_code == 404:
        raise ValueError(f"Messaggio Graph non trovato (404): {message_id}")
    res.raise_for_status()
    msg = res.json()
    att_res = requests.get(f'{url}/attachments', headers=_headers(),
                           params={'$select': 'id,name,contentType,size,isInline'})
    att_res.raise_for_status()
    msg['attachments'] = [
        {'id': a.get('id'), 'name': a.get('name'), 'size': a.get('size'),
         'type': a.get('contentType')}
        for a in att_res.json().get('value', [])
        if not a.get('isInline', False)
    ]
    return msg


def get_attachment_by_id(message_id: str, attachment_id: str) -> Dict:
    """Exactly that attachment: {name, inline, data, type}. Nothing else
    is returned in its place when it is not there any more."""
    import base64
    url = f'{GRAPH_URL}/me/messages/{message_id}/attachments/{attachment_id}'
    res = requests.get(url, headers=_headers())
    if res.status_code == 404:
        raise ValueError('Allegato non trovato nel messaggio')
    res.raise_for_status()
    att = res.json()
    content_b64 = att.get('contentBytes')
    if content_b64:
        data = base64.b64decode(content_b64)
    else:
        # itemAttachment / referenceAttachment
        vr = requests.get(f'{url}/$value', headers=_headers())
        vr.raise_for_status()
        data = vr.content
    return {'name': att.get('name') or '', 'inline': bool(att.get('isInline')),
            'data': data, 'type': att.get('contentType') or 'application/octet-stream'}


def get_attachment(message_id: str, filename: str = '') -> tuple:
    """
    Scarica un allegato via Graph. Ritorna (bytes, content_type) per coerenza
    con imap.get_attachment e con l'endpoint /mail/{id}/attachment.
    Cerca per nome esatto; se non trovato, prende il primo non-inline.
    """
    import base64
    # NB: 'contentBytes' NON è selezionabile nella lista /attachments (Graph 400).
    # Si recupera solo sul singolo allegato.
    list_url = f'{GRAPH_URL}/me/messages/{message_id}/attachments'
    res = requests.get(list_url, headers=_headers(),
                       params={'$select': 'id,name,contentType,size,isInline'})
    res.raise_for_status()
    items = res.json().get('value', [])
    if not items:
        raise ValueError('Nessun allegato nel messaggio')

    target = None
    if filename:
        target = next((a for a in items if (a.get('name') or '') == filename), None)
    if target is None:
        target = next((a for a in items if not a.get('isInline')), items[0])

    # Recupera il singolo allegato completo (include contentBytes per i fileAttachment)
    one_url = f'{GRAPH_URL}/me/messages/{message_id}/attachments/{target["id"]}'
    one_res = requests.get(one_url, headers=_headers())
    one_res.raise_for_status()
    att = one_res.json()

    content_b64 = att.get('contentBytes')
    if content_b64:
        data = base64.b64decode(content_b64)
    else:
        # itemAttachment / referenceAttachment: prova /$value
        val_url = f'{GRAPH_URL}/me/messages/{message_id}/attachments/{target["id"]}/$value'
        vr = requests.get(val_url, headers=_headers())
        vr.raise_for_status()
        data = vr.content

    return (data, att.get('contentType') or target.get('contentType') or 'application/octet-stream')


def get_priority_messages(top: int = 20) -> List[Dict]:
    url = f'{GRAPH_URL}/me/mailFolders/inbox/messages'
    params = {
        '$top': top,
        '$select': 'id,subject,from,receivedDateTime,isRead,bodyPreview,importance',
        '$orderby': 'receivedDateTime desc',
        '$filter': "importance eq 'high' or isRead eq false",
    }
    res = requests.get(url, headers=_headers(), params=params)
    res.raise_for_status()
    return res.json().get('value', [])
def search_messages(query: str, top: int = 10) -> List[Dict]:
    url = f'{GRAPH_URL}/me/messages'
    params = {
        '$search': f'"{query}"',
        '$top': top,
        '$select': 'id,subject,from,receivedDateTime,bodyPreview',
    }
    res = requests.get(url, headers=_headers(), params=params)
    res.raise_for_status()
    return res.json().get('value', [])
def move_to_folder(message_id: str, folder_id: str) -> bool:
    url = f'{GRAPH_URL}/me/messages/{message_id}/move'
    res = requests.post(url, headers=_headers(), json={'destinationId': folder_id})
    return res.status_code == 201

_FOLDER_FIELDS = 'id,displayName,parentFolderId,childFolderCount,totalItemCount,unreadItemCount'
# How deep, and how many in all: a mailbox is a tree someone made by hand,
# these only stop a walk that would never end.
MAX_FOLDER_DEPTH = 8
MAX_FOLDERS = 1000
# Folders whose subfolders are not listed: what was thrown away or
# filtered out is not a place to read mail from, or to index.
_NOT_WALKED = ('deleteditems', 'junkemail')


def _folder_page(url: str, params: Optional[dict]) -> tuple:
    """One page of folders and the address of the next, if any."""
    res = requests.get(url, headers=_headers(), params=params)
    res.raise_for_status()
    body = res.json()
    return body.get('value', []), body.get('@odata.nextLink')


def _folders_at(url: str) -> List[Dict]:
    """Every folder at one level, following Graph's pages."""
    found: List[Dict] = []
    params: Optional[dict] = {'$top': 200, '$select': _FOLDER_FIELDS}
    while url and len(found) < MAX_FOLDERS:
        page, url = _folder_page(url, params)
        found.extend(page)
        params = None      # the next link carries its own query
    return found


def _not_walked_ids() -> set:
    """The ids of the folders whose subfolders are left out. By their
    well-known names: the display name follows the mailbox's language.
    Best effort: when they cannot be asked, their subfolders are listed."""
    ids = set()
    for name in _NOT_WALKED:
        try:
            res = requests.get(f'{GRAPH_URL}/me/mailFolders/{name}',
                               headers=_headers(), params={'$select': 'id'})
            if res.status_code == 200:
                ids.add(res.json().get('id'))
        except Exception:
            pass
    ids.discard(None)
    return ids


def list_folders() -> List[Dict]:
    """Every mail folder of the account, subfolders included.

    Graph's /me/mailFolders gives the top level only: a folder made
    inside another (most are made inside the inbox) was never listed, so
    the console did not show it and the archive never read it. Each
    subfolder comes right after its parent, with `depth` (0 at the top)
    and `path`, the names from the top joined by " / ". displayName stays
    the folder's own name.
    """
    top = _folders_at(f'{GRAPH_URL}/me/mailFolders')
    if not any(f.get('childFolderCount') for f in top):
        return [{**f, 'depth': 0, 'path': f.get('displayName') or ''} for f in top]
    skip = _not_walked_ids()
    out: List[Dict] = []

    def walk(folders: List[Dict], depth: int, parent_path: str) -> None:
        for f in folders:
            if len(out) >= MAX_FOLDERS:
                return
            name = f.get('displayName') or ''
            path = f'{parent_path} / {name}' if parent_path else name
            out.append({**f, 'depth': depth, 'path': path})
            if not f.get('childFolderCount') or f.get('id') in skip or depth + 1 >= MAX_FOLDER_DEPTH:
                continue
            try:
                children = _folders_at(f"{GRAPH_URL}/me/mailFolders/{f['id']}/childFolders")
            except requests.RequestException:
                continue      # this branch is missing; the rest of the tree is still there
            walk(children, depth + 1, path)

    walk(top, 0, '')
    return out

def create_folder(name: str) -> Dict:
    url = f'{GRAPH_URL}/me/mailFolders'
    res = requests.post(url, headers=_headers(), json={'displayName': name})
    res.raise_for_status()
    return res.json()

def delete_folder(folder_id: str) -> bool:
    url = f'{GRAPH_URL}/me/mailFolders/{folder_id}'
    res = requests.delete(url, headers=_headers())
    return res.status_code in (200, 202, 204)

def delete_message(message_id: str) -> bool:
    url = f'{GRAPH_URL}/me/messages/{message_id}/move'
    res = requests.post(url, headers=_headers(), json={'destinationId': 'deleteditems'})
    return res.status_code == 201


# ── BOZZE NELLA CASELLA ──────────────────────────────────────────────
# Graph, a differenza di IMAP, modifica un messaggio sul posto: la bozza
# si crea una volta (POST /me/messages la mette in Bozze) e poi si
# aggiorna con PATCH, stesso id. Si tocca solo cio' che e' ancora bozza:
# un id sbagliato non puo' riscrivere o cancellare una mail vera.

def _draft_payload(draft: Dict) -> Dict:
    def _recipients(value: str) -> list:
        return [{'emailAddress': {'address': a}} for a in split_addresses(value or '')]
    return {
        'subject': draft.get('subject') or '',
        'body': {'contentType': 'Text', 'content': draft.get('body') or ''},
        'toRecipients': _recipients(draft.get('to')),
        'ccRecipients': _recipients(draft.get('cc')),
        'bccRecipients': _recipients(draft.get('bcc')),
    }


def _is_draft(message_id: str):
    """True/False, o None se il messaggio non esiste piu'."""
    res = requests.get(f'{GRAPH_URL}/me/messages/{message_id}',
                       headers=_headers(), params={'$select': 'id,isDraft'})
    if res.status_code == 404:
        return None
    res.raise_for_status()
    return bool(res.json().get('isDraft'))


def save_draft(draft: Dict, remote_id: str = None) -> Dict:
    """Crea o aggiorna la bozza. {success, id} oppure {success: False, error}."""
    try:
        payload = _draft_payload(draft)
        if remote_id:
            stato = _is_draft(remote_id)
            if stato is False:
                return {'success': False, 'error': 'Il messaggio non e\' piu\' una bozza'}
            if stato:
                res = requests.patch(f'{GRAPH_URL}/me/messages/{remote_id}',
                                     headers=_headers(), json=payload)
                if res.status_code == 200:
                    return {'success': True, 'id': remote_id}
                return {'success': False, 'error': f'HTTP {res.status_code}: {res.text[:300]}'}
            # sparita (cancellata da un altro client): se ne crea una nuova
        res = requests.post(f'{GRAPH_URL}/me/messages', headers=_headers(), json=payload)
        if res.status_code == 201:
            return {'success': True, 'id': res.json().get('id')}
        return {'success': False, 'error': f'HTTP {res.status_code}: {res.text[:300]}'}
    except Exception as e:
        return {'success': False, 'error': str(e)}


def delete_draft(remote_id: str) -> Dict:
    try:
        stato = _is_draft(remote_id)
        if stato is None:
            return {'success': True}
        if not stato:
            return {'success': False, 'error': 'Il messaggio non e\' una bozza: non lo tocco'}
        res = requests.delete(f'{GRAPH_URL}/me/messages/{remote_id}', headers=_headers())
        if res.status_code in (200, 204, 404):
            return {'success': True}
        return {'success': False, 'error': f'HTTP {res.status_code}: {res.text[:300]}'}
    except Exception as e:
        return {'success': False, 'error': str(e)}
