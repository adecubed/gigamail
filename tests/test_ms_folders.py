"""The folders of a Microsoft account: subfolders too.

Graph's /me/mailFolders lists the top level only. A folder made inside
another one never reached the console or the archive.
"""
import pytest

from gigamail.core import mail as ms_mail

G = ms_mail.GRAPH_URL


class Answer:
    def __init__(self, body, status=200):
        self._body, self.status_code = body, status

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f"{self.status_code}")


def folder(fid, name, children=0, parent=None):
    return {"id": fid, "displayName": name, "childFolderCount": children,
            "parentFolderId": parent, "totalItemCount": 1, "unreadItemCount": 0}


def names(folders):
    return [(f["depth"], f["path"]) for f in folders]


def test_a_mailbox_with_no_subfolders_is_one_request_as_before(monkeypatch):
    asked = []
    monkeypatch.setattr(ms_mail, "_headers", lambda: {})
    monkeypatch.setattr(ms_mail.requests, "get", lambda url, headers=None, params=None: (
        asked.append(url) or Answer({"value": [folder("in", "Inbox"), folder("p", "Progetti")]})))
    out = ms_mail.list_folders()
    assert names(out) == [(0, "Inbox"), (0, "Progetti")]
    assert asked == [f"{G}/me/mailFolders"]
    assert out[0]["displayName"] == "Inbox" and out[0]["id"] == "in"


def test_subfolders_are_listed_after_their_parent_at_every_depth(monkeypatch):
    pages = {
        f"{G}/me/mailFolders": {"value": [folder("in", "Inbox", 2), folder("p", "Progetti", 1)]},
        f"{G}/me/mailFolders/in/childFolders": {"value": [folder("c", "Clienti", 1, "in"), folder("f", "Fornitori", 0, "in")]},
        f"{G}/me/mailFolders/c/childFolders": {"value": [folder("r", "Via Roma 10", 0, "c")]},
        f"{G}/me/mailFolders/p/childFolders": {"value": [folder("a", "Archivio 2025", 0, "p")]},
    }
    monkeypatch.setattr(ms_mail, "_headers", lambda: {})
    monkeypatch.setattr(ms_mail.requests, "get",
                        lambda url, headers=None, params=None: Answer(pages[url]) if url in pages else Answer({}, 404))
    out = ms_mail.list_folders()
    assert names(out) == [
        (0, "Inbox"), (1, "Inbox / Clienti"), (2, "Inbox / Clienti / Via Roma 10"),
        (1, "Inbox / Fornitori"), (0, "Progetti"), (1, "Progetti / Archivio 2025")]
    # the name stays the folder's own, and the id is what the mail is read by
    deep = out[2]
    assert (deep["displayName"], deep["id"], deep["parentFolderId"]) == ("Via Roma 10", "r", "c")


def test_more_folders_than_one_page_holds_are_all_listed(monkeypatch):
    more = f"{G}/me/mailFolders?$skip=200"
    pages = {
        f"{G}/me/mailFolders": {"value": [folder("a", "A")], "@odata.nextLink": more},
        more: {"value": [folder("b", "B")]},
    }
    monkeypatch.setattr(ms_mail, "_headers", lambda: {})
    seen = []

    def get(url, headers=None, params=None):
        seen.append((url, params))
        return Answer(pages[url])

    monkeypatch.setattr(ms_mail.requests, "get", get)
    assert names(ms_mail.list_folders()) == [(0, "A"), (0, "B")]
    assert seen[1] == (more, None)        # the next link carries its own query


def test_what_is_inside_deleted_items_and_junk_is_not_listed(monkeypatch):
    """Whatever those two are called in the mailbox's language."""
    pages = {
        f"{G}/me/mailFolders": {"value": [
            folder("in", "Posta in arrivo", 1), folder("del", "Posta eliminata", 1), folder("junk", "Posta indesiderata", 1)]},
        f"{G}/me/mailFolders/deleteditems": {"id": "del"},
        f"{G}/me/mailFolders/junkemail": {"id": "junk"},
        f"{G}/me/mailFolders/in/childFolders": {"value": [folder("c", "Clienti", 0, "in")]},
        f"{G}/me/mailFolders/del/childFolders": {"value": [folder("x", "Vecchie", 0, "del")]},
        f"{G}/me/mailFolders/junk/childFolders": {"value": [folder("y", "Filtrate", 0, "junk")]},
    }
    monkeypatch.setattr(ms_mail, "_headers", lambda: {})
    asked = []
    monkeypatch.setattr(ms_mail.requests, "get", lambda url, headers=None, params=None: (
        asked.append(url) or (Answer(pages[url]) if url in pages else Answer({}, 404))))
    assert names(ms_mail.list_folders()) == [
        (0, "Posta in arrivo"), (1, "Posta in arrivo / Clienti"),
        (0, "Posta eliminata"), (0, "Posta indesiderata")]
    assert f"{G}/me/mailFolders/del/childFolders" not in asked


def test_a_branch_that_cannot_be_read_does_not_lose_the_rest(monkeypatch):
    import requests
    pages = {
        f"{G}/me/mailFolders": {"value": [folder("in", "Inbox", 1), folder("p", "Progetti", 1)]},
        f"{G}/me/mailFolders/p/childFolders": {"value": [folder("a", "Archivio", 0, "p")]},
    }
    monkeypatch.setattr(ms_mail, "_headers", lambda: {})

    def get(url, headers=None, params=None):
        if url.endswith("/in/childFolders"):
            raise requests.ConnectionError("reset")
        return Answer(pages[url]) if url in pages else Answer({}, 404)

    monkeypatch.setattr(ms_mail.requests, "get", get)
    assert names(ms_mail.list_folders()) == [(0, "Inbox"), (0, "Progetti"), (1, "Progetti / Archivio")]


def test_the_top_level_failing_is_still_an_error(monkeypatch):
    import requests
    monkeypatch.setattr(ms_mail, "_headers", lambda: {})
    monkeypatch.setattr(ms_mail.requests, "get", lambda url, headers=None, params=None: Answer({}, 503))
    with pytest.raises(requests.HTTPError):
        ms_mail.list_folders()


def test_a_tree_deeper_than_the_limit_stops_and_does_not_loop(monkeypatch):
    monkeypatch.setattr(ms_mail, "_headers", lambda: {})
    monkeypatch.setattr(ms_mail, "MAX_FOLDER_DEPTH", 3)

    def get(url, headers=None, params=None):
        if url.endswith("/deleteditems") or url.endswith("/junkemail"):
            return Answer({}, 404)
        return Answer({"value": [folder("loop", "Dentro", 1)]})     # every folder contains itself

    monkeypatch.setattr(ms_mail.requests, "get", get)
    assert names(ms_mail.list_folders()) == [(0, "Dentro"), (1, "Dentro / Dentro"), (2, "Dentro / Dentro / Dentro")]


# ── the name of a folder in the preview of a move ────────────────────

def test_a_move_preview_names_a_subfolder_by_its_path(monkeypatch):
    """Two subfolders with the same name under different parents: the
    person approving the move (on Telegram, in a notification) must see
    which one the mail goes to."""
    from gigamail import server
    folders = [
        {"id": "c", "displayName": "Clienti", "depth": 0, "path": "Clienti"},
        {"id": "cf", "displayName": "Fatture", "depth": 1, "path": "Clienti / Fatture"},
        {"id": "s", "displayName": "Fornitori", "depth": 0, "path": "Fornitori"},
        {"id": "sf", "displayName": "Fatture", "depth": 1, "path": "Fornitori / Fatture"},
    ]
    monkeypatch.setattr(server.mail_router, "list_folders", lambda account_id=None: folders)
    assert server._folder_label(1, "cf") == "Clienti / Fatture"
    assert server._folder_label(1, "sf") == "Fornitori / Fatture"
    assert server._folder_label(1, "c") == "Clienti"
    assert server._folder_label(1, "Fornitori / Fatture") == "Fornitori / Fatture"


def test_a_folder_with_no_path_is_named_as_before(monkeypatch):
    from gigamail import server
    monkeypatch.setattr(server.mail_router, "list_folders", lambda account_id=None: [
        {"id": "INBOX.Clienti", "displayName": "Clienti"}, {"name": "Archivio"}])
    assert server._folder_label(1, "INBOX.Clienti") == "Clienti"
    assert server._folder_label(1, "Archivio") == "Archivio"
    assert server._folder_label(1, "unknown-id") == "unknown-id"
