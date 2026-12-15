"""Console API: the search box, on the mail server or on the archive."""

import pytest
from fastapi.testclient import TestClient

from gigamail.http_api import mail as mail_api


@pytest.fixture()
def client():
    from gigamail import http_api
    with TestClient(http_api.app) as c:
        yield c


@pytest.fixture()
def searches(monkeypatch):
    done = []
    from gigamail.core import archivio

    def _server(account_id=None, query="", top=10):
        done.append(("server", account_id, query, top))
        return [{"id": "7", "subject": "from the server"}]

    def _archive(account_id, query, top=20):
        done.append(("archive", account_id, query, top))
        return [{"id": "arch-3", "subject": "from the archive"}]
    monkeypatch.setattr(mail_api.mail_router, "search_messages", _server)
    monkeypatch.setattr(archivio, "cerca", _archive)
    return done


def test_the_search_box_asks_the_mail_server_by_default(client, searches):
    r = client.get("/mail/search/offer", params={"account_id": 4})
    assert r.status_code == 200
    assert r.json() == [{"id": "7", "subject": "from the server"}]
    assert searches == [("server", 4, "offer", 10)]


def test_the_search_box_can_search_the_archive_instead(client, searches):
    r = client.get("/mail/search/offer",
                   params={"account_id": 4, "source": "archive", "top": 50})
    assert r.status_code == 200
    assert r.json() == [{"id": "arch-3", "subject": "from the archive"}]
    assert searches == [("archive", 4, "offer", 50)]
