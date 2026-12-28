"""The watcher tells the user when mail arrives, for the accounts they
chose: console open or closed (core/new_mail_notice.py)."""
import email.utils
import time
from email.message import EmailMessage

import pytest

from gigamail.core import archivio, new_mail_notice
from gigamail.core import rules as rules_mod

ME = "mario.rossi@example.com"


def mail(sender="Anna Bianchi <anna.bianchi@example.com>", to=ME, subject="Preventivo",
         when=None, body="Buongiorno", mid=None) -> bytes:
    m = EmailMessage()
    m["Message-ID"] = mid or email.utils.make_msgid(domain="example.com")
    m["From"], m["To"], m["Subject"] = sender, to, subject
    m["Date"] = email.utils.formatdate(when if when is not None else time.time())
    m.set_content(body)
    return m.as_bytes()


class Accounts:
    """The accounts as core.accounts gives them."""
    def __init__(self, *accounts):
        self.by_id = {a["id"]: a for a in accounts}

    def get_account_by_id(self, account_id):
        return self.by_id.get(int(account_id))


ACCOUNTS = Accounts({"id": 1, "name": "Agenzia", "email": ME, "type": "imap", "data": {}},
                    {"id": 2, "name": "Privata", "email": "privata@example.com", "type": "imap", "data": {}})


@pytest.fixture()
def world(tmp_path, monkeypatch):
    st = archivio.ArchiveStore(tmp_path / "a.db", tmp_path / "mail")
    archivio.set_store(st)
    rs = rules_mod.RuleStore(tmp_path / "rules.db")
    rules_mod.set_store(rs)
    from gigamail.core import spam_filters
    monkeypatch.setattr(spam_filters, "list_all", lambda account_id=None: [])
    yield st, rs
    archivio.set_store(None)
    rules_mod.set_store(None)


def arrive(st, account_id=1, folder="INBOX", uid="10", **kw):
    st.salva(account_id, mail(**kw), folder=folder, provider_id=uid, source="imap")


def new(st, rs):
    return new_mail_notice.collect(rs=rs, st=st, accounts=ACCOUNTS)


# ── the choice ───────────────────────────────────────────────────────

def test_nothing_is_announced_until_an_account_is_switched_on(world):
    st, rs = world
    arrive(st)
    assert new_mail_notice.modes(rs) == {}
    assert new(st, rs) == []


def test_the_choice_is_per_account(world):
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    new_mail_notice.set_mode(2, "replied", rs=rs, st=st)
    assert new_mail_notice.modes(rs) == {1: "all", 2: "replied"}
    new_mail_notice.set_mode(1, "off", rs=rs, st=st)
    assert new_mail_notice.modes(rs) == {2: "replied"}
    with pytest.raises(ValueError):
        new_mail_notice.set_mode(1, "everything", rs=rs, st=st)


# ── what counts as new ───────────────────────────────────────────────

def test_mail_already_there_when_the_account_is_switched_on_is_not_announced(world):
    st, rs = world
    arrive(st, uid="1", subject="Vecchia")
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    assert new(st, rs) == []
    arrive(st, uid="2", subject="Nuova")
    assert [m["subject"] for m in new(st, rs)] == ["Nuova"]


def test_a_mail_is_announced_once(world):
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, uid="2")
    assert len(new(st, rs)) == 1
    assert new(st, rs) == []


def test_old_mail_the_archive_is_still_importing_is_not_announced(world):
    """A new account: the archive brings in its history two hundred mails
    a round, for a long while. Those are not arrivals."""
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, uid="3", subject="Di un anno fa", when=time.time() - 365 * 86400)
    arrive(st, uid="4", subject="Di ieri", when=time.time() - 86400)
    arrive(st, uid="5", subject="Di adesso")
    assert [m["subject"] for m in new(st, rs)] == ["Di adesso"]


def test_a_sender_whose_clock_is_a_little_behind_is_still_announced(world):
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, uid="6", subject="Orologio indietro", when=time.time() - 3600)
    assert [m["subject"] for m in new(st, rs)] == ["Orologio indietro"]


def test_another_account_s_mail_is_not_announced(world):
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, account_id=2, uid="7", to="privata@example.com")
    assert new(st, rs) == []


@pytest.mark.parametrize("folder", [
    "Junk Email", "INBOX.Spam", "Posta indesiderata", "Deleted Items", "Cestino",
    "Posta eliminata", "Sent Items", "INBOX.Sent", "Posta inviata", "Bozze", "Drafts", "Outbox"])
def test_what_is_not_incoming_mail_is_not_announced(world, folder):
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, folder=folder, uid="8")
    assert new(st, rs) == []


@pytest.mark.parametrize("folder", ["INBOX", "Posta in arrivo", "INBOX.Clienti", "Presentazioni", "Robin", "Assenti"])
def test_the_inbox_and_the_user_s_own_folders_are_announced(world, folder):
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, folder=folder, uid="9")
    assert len(new(st, rs)) == 1


def test_mail_the_user_sent_is_not_announced(world):
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, uid="11", sender=f"Mario Rossi <{ME}>", to="anna.bianchi@example.com")
    assert new(st, rs) == []


def test_mail_a_spam_filter_matches_is_not_announced(world, monkeypatch):
    st, rs = world
    from gigamail.core import spam_filters
    monkeypatch.setattr(spam_filters, "list_all", lambda account_id=None: [
        {"field": "subject", "contains": "offerta imperdibile"}])
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, uid="12", subject="OFFERTA IMPERDIBILE solo oggi")
    arrive(st, uid="13", subject="Preventivo")
    assert [m["subject"] for m in new(st, rs)] == ["Preventivo"]


def test_a_mail_a_rule_turned_into_a_request_is_not_announced_twice(world):
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, uid="14", subject="Richiesta dal portale")
    arrive(st, uid="15", subject="Altra mail")
    rs.record("rule-1", 1, "14", "anna.bianchi@example.com", "pending", request_id="req_abc123")
    assert [m["subject"] for m in new(st, rs)] == ["Altra mail"]


def test_a_mail_a_rule_looked_at_and_skipped_is_still_announced(world):
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, uid="16", subject="Fuori orario")
    rs.record("rule-1", 1, "16", "anna.bianchi@example.com", "skipped", "cooldown")
    assert [m["subject"] for m in new(st, rs)] == ["Fuori orario"]


def test_a_deleted_account_announces_nothing(world):
    st, rs = world
    new_mail_notice.set_mode(9, "all", rs=rs, st=st)
    arrive(st, account_id=9, uid="17")
    assert new(st, rs) == []


def test_a_request_for_the_same_number_in_another_folder_does_not_hide_a_mail(world):
    # IMAP numbers start again in every folder: a rule on the inbox made a
    # request for its mail 42, and mail 42 of "Clienti" was never announced.
    st, rs = world
    rule = rs.create(account_id=1, trigger_kind="senders", trigger_values=["anna.bianchi@example.com"],
                     reply_style="", doc_paths=[], mode="semi", hello_verified_at=time.time())
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, folder="INBOX", uid="42", subject="Nella posta in arrivo")
    arrive(st, folder="Clienti", uid="42", subject="Un'altra mail")
    rs.record(rule, 1, "42", "anna.bianchi@example.com", "pending", request_id="req_abc123")
    assert [m["subject"] for m in new(st, rs)] == ["Un'altra mail"]


def test_a_rule_on_a_folder_hides_that_folder_s_mail_only(world):
    st, rs = world
    rule = rs.create(account_id=1, trigger_kind="folder", trigger_values=["Clienti"],
                     reply_style="", doc_paths=[], mode="semi", hello_verified_at=time.time())
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, folder="INBOX", uid="42", subject="Nella posta in arrivo")
    arrive(st, folder="Clienti", uid="42", subject="Con la richiesta")
    rs.record(rule, 1, "42", "anna.bianchi@example.com", "pending", request_id="req_abc123")
    assert [m["subject"] for m in new(st, rs)] == ["Nella posta in arrivo"]


def test_moving_a_rule_to_another_folder_does_not_move_its_old_requests(world):
    # The rule read "Clienti" and made a request for its mail 42. Moved to
    # "Fornitori", the old request hid the new mail 42 of that folder.
    st, rs = world
    rule = rs.create(account_id=1, trigger_kind="folder", trigger_values=["Clienti"],
                     reply_style="", doc_paths=[], mode="semi", hello_verified_at=time.time())
    rs.record(rule, 1, "42", "anna.bianchi@example.com", "pending", request_id="req_abc123")
    with rs._conn() as conn:
        conn.execute("UPDATE rules SET trigger_values=? WHERE rule_id=?", ('["Fornitori"]', rule))
    rs.record(rule, 1, "42", "anna.bianchi@example.com", "sent", request_id="req_abc123")   # sent later
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, folder="Fornitori", uid="42", subject="Nuova, nella cartella di adesso")
    arrive(st, folder="Clienti", uid="42", subject="Quella della richiesta")
    assert [m["subject"] for m in new(st, rs)] == ["Nuova, nella cartella di adesso"]


def test_a_request_recorded_before_folders_were_kept_goes_by_its_rule(world):
    st, rs = world
    rule = rs.create(account_id=1, trigger_kind="folder", trigger_values=["Clienti"],
                     reply_style="", doc_paths=[], mode="semi", hello_verified_at=time.time())
    rs.record(rule, 1, "42", "anna.bianchi@example.com", "pending", request_id="req_abc123")
    with rs._conn() as conn:
        conn.execute("UPDATE handled SET folder=NULL")
    assert rs.has_request_for(1, "42", folder="Clienti") is True
    assert rs.has_request_for(1, "42", folder="INBOX") is False


# ── the choice and the watcher's place are kept apart ────────────────

def test_switching_off_during_a_round_is_not_undone_by_the_round(world, monkeypatch):
    # The watcher read the choice, the user switched the account off, the
    # watcher saved what it had read: the account was on again.
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, uid="30")
    real = st.arrived_after

    def while_the_round_runs(*a, **kw):
        new_mail_notice.set_mode(1, "off", rs=rs, st=st)
        return real(*a, **kw)
    monkeypatch.setattr(st, "arrived_after", while_the_round_runs)
    new(st, rs)
    assert new_mail_notice.modes(rs) == {}


def test_changing_the_mode_during_a_round_is_kept(world, monkeypatch):
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, uid="31")
    real = st.arrived_after

    def while_the_round_runs(*a, **kw):
        new_mail_notice.set_mode(1, "replied", rs=rs, st=st)
        return real(*a, **kw)
    monkeypatch.setattr(st, "arrived_after", while_the_round_runs)
    new(st, rs)
    assert new_mail_notice.modes(rs) == {1: "replied"}


def test_the_watcher_s_place_never_goes_back(world):
    st, rs = world
    rs.kv_raise("new_mail_cursor_1", 40)
    rs.kv_raise("new_mail_cursor_1", 12)
    assert rs.kv_get("new_mail_cursor_1") == "40"


def test_a_choice_saved_with_its_place_inside_still_works(world):
    # how the first version kept it: {"mode", "since", "cursor"} in one value
    import json
    st, rs = world
    arrive(st, uid="32", subject="Già lì")
    rs.kv_set(new_mail_notice.KV_KEY, json.dumps(
        {"1": {"mode": "all", "since": time.time() - 60, "cursor": st.last_id()}}))
    arrive(st, uid="33", subject="Nuova")
    assert [m["subject"] for m in new(st, rs)] == ["Nuova"]
    assert new(st, rs) == []


# ── only people the user has written to ──────────────────────────────

def test_only_people_written_to_before(world):
    st, rs = world
    arrive(st, folder="Sent Items", uid="20", sender=f"Mario Rossi <{ME}>",
           to="anna.bianchi@example.com", subject="Ciao Anna")
    new_mail_notice.set_mode(1, "replied", rs=rs, st=st)
    arrive(st, uid="21", sender="Anna Bianchi <anna.bianchi@example.com>", subject="Da Anna")
    arrive(st, uid="22", sender="Newsletter <news@example.com>", subject="Novità")
    assert [m["subject"] for m in new(st, rs)] == ["Da Anna"]


def test_an_address_that_contains_another_is_not_that_address(world):
    # written to joanna@…: mail from anna@… was announced as "someone I wrote to"
    st, rs = world
    arrive(st, folder="Sent Items", uid="25", sender=f"Mario Rossi <{ME}>",
           to="joanna@example.com, luca.verdi@example.com", subject="Ciao")
    new_mail_notice.set_mode(1, "replied", rs=rs, st=st)
    arrive(st, uid="26", sender="Anna <anna@example.com>", subject="Da Anna")
    arrive(st, uid="27", sender="Luca Verdi <luca.verdi@example.com>", subject="Da Luca")
    assert [m["subject"] for m in new(st, rs)] == ["Da Luca"]


def test_someone_who_only_wrote_to_the_user_does_not_count_as_written_to(world):
    st, rs = world
    arrive(st, uid="23", sender="Luca Verdi <luca.verdi@example.com>", subject="Prima")
    new_mail_notice.set_mode(1, "replied", rs=rs, st=st)
    arrive(st, uid="24", sender="Luca Verdi <luca.verdi@example.com>", subject="Seconda")
    assert new(st, rs) == []


def test_someone_a_rule_answered_counts_as_written_to(world):
    st, rs = world
    rs.record("rule-1", 1, "1", "luca.verdi@example.com", "sent")
    new_mail_notice.set_mode(1, "replied", rs=rs, st=st)
    arrive(st, uid="25", sender="Luca Verdi <luca.verdi@example.com>", subject="Ancora io")
    assert [m["subject"] for m in new(st, rs)] == ["Ancora io"]


# ── the notifications ────────────────────────────────────────────────

def item(n, **kw):
    return {"account_id": 1, "account_name": "Agenzia", "sender": f"Mittente {n}",
            "subject": f"Oggetto {n}", "provider_id": str(n), "folder": "INBOX", "source": "imap", **kw}


def shown(items):
    out = []
    new_mail_notice.notify(items, notifier=lambda title, body, actions=None, sticky=True: out.append(
        {"title": title, "body": body, "actions": actions}))
    return out


def test_up_to_three_mails_get_a_notification_each_with_who_and_what(world):
    out = shown([item(1), item(2), item(3)])
    assert len(out) == 3
    assert out[0]["title"] == "GigaMail — Agenzia"
    assert out[0]["body"] == "Mittente 1\nOggetto 1"
    assert out[0]["actions"][-1][1] == "gigamail://mail/1/1?folder=INBOX"


def test_a_mail_s_notification_has_a_reply_button_that_names_the_mail(world):
    from gigamail.watcher import tg_risposte
    st, rs = world
    [toast] = shown([item(5, sender_addr="anna.bianchi@example.com", sender_name="Anna Bianchi",
                          folder="Clienti")])
    label, url = toast["actions"][0]
    assert label in ("Rispondi", "Reply") and url.startswith("gigamail://reply/")
    ctx = tg_risposte.contesto(url.rsplit("/", 1)[1])
    assert ctx["account_id"] == 1 and ctx["message_id"] == "5"
    assert ctx["mittente"] == "anna.bianchi@example.com" and ctx["nome"] == "Anna Bianchi"
    assert ctx["folder"] == "Clienti"          # where the watcher will read it again
    assert ctx["where"] == ""
    assert ctx["subject"] == "Oggetto 5"


def test_what_the_watcher_found_carries_the_sender_s_address(world):
    st, rs = world
    new_mail_notice.set_mode(1, "all", rs=rs, st=st)
    arrive(st, uid="50")
    [found] = new(st, rs)
    assert found["sender_addr"] == "anna.bianchi@example.com" and found["sender_name"] == "Anna Bianchi"


def test_a_mail_with_no_sender_address_has_only_open(world):
    [toast] = shown([item(6)])
    assert [a[1] for a in toast["actions"]] == ["gigamail://mail/1/6?folder=INBOX"]


def test_a_notification_is_shown_even_when_the_reply_button_cannot_be_made(world):
    def broken(*a, **kw):
        raise RuntimeError("store locked")
    out = []
    new_mail_notice.notify([item(7, sender_addr="anna.bianchi@example.com")], register=broken,
                           notifier=lambda title, body, actions=None, sticky=True: out.append(actions))
    assert [a[1] for a in out[0]] == ["gigamail://mail/1/7?folder=INBOX"]


def test_reply_keys_older_than_a_week_are_dropped(world):
    from gigamail.watcher import tg_risposte
    st, rs = world
    it = item(8, sender_addr="anna.bianchi@example.com")
    old = new_mail_notice.reply_key(it, rs=rs, now=1_000_000.0)
    fresh = new_mail_notice.reply_key(it, rs=rs, now=1_000_000.0 + 6 * 24 * 3600)
    assert tg_risposte.contesto(old) and tg_risposte.contesto(fresh)
    newest = new_mail_notice.reply_key(it, rs=rs, now=1_000_000.0 + 8 * 24 * 3600)
    assert tg_risposte.contesto(old) is None
    assert tg_risposte.contesto(fresh) and tg_risposte.contesto(newest)


def test_a_microsoft_mail_is_looked_for_by_its_id(world):
    from gigamail.watcher import tg_risposte
    [toast] = shown([item(9, sender_addr="anna.bianchi@example.com", source="graph", folder="AAMkAD")])
    ctx = tg_risposte.contesto(toast["actions"][0][1].rsplit("/", 1)[1])
    assert ctx["folder"] == "INBOX"
    assert ctx["where"] == "AAMkAD"            # the folder it is in: decides the copies


def test_more_than_three_get_one_summary(world):
    out = shown([item(n) for n in range(1, 8)])
    assert len(out) == 1
    assert "7" in out[0]["body"] and "Mittente 7 — Oggetto 7" in out[0]["body"]
    assert out[0]["actions"][0][1] == "gigamail://mail/1/7?folder=INBOX"     # the newest


def test_nothing_arrived_nothing_is_shown(world):
    assert shown([]) == []


def test_the_link_is_one_the_console_can_read(world):
    """Graph ids carry characters that mean something in a URL."""
    url = new_mail_notice.mail_url(item(1, provider_id="AAMkAG/x+y=z&w?q", source="graph", folder="Posta in arrivo"))
    assert url == "gigamail://mail/1/AAMkAG%2Fx%2By%3Dz%26w%3Fq"
    url = new_mail_notice.mail_url(item(1, provider_id="77", folder="INBOX.Clienti & Fornitori"))
    assert url == "gigamail://mail/1/77?folder=INBOX.Clienti%20%26%20Fornitori"
    assert "'" not in new_mail_notice.mail_url(item(1, provider_id="a'b", folder="c'd"))


def test_a_mail_with_no_subject_says_so(world):
    out = shown([item(1, subject="")])
    assert out[0]["body"].splitlines()[1] in ("(senza oggetto)", "(no subject)")


def test_each_mail_has_its_own_toast_and_a_repeated_one_replaces_itself():
    from gigamail.core import desktop_notify
    a = desktop_notify._toast_tag([("Apri", "gigamail://mail/1/10?folder=INBOX")])
    b = desktop_notify._toast_tag([("Apri", "gigamail://mail/1/11?folder=INBOX")])
    assert a and b and a != b
    assert a == desktop_notify._toast_tag([("Open", "gigamail://mail/1/10?folder=INBOX")])
    assert len(a) <= 64


# ── the watcher's round, and the console's switch ────────────────────

def test_the_watcher_s_round_announces_and_survives_a_failure(world, monkeypatch):
    from gigamail.watcher.runner import Watcher
    w = Watcher.__new__(Watcher)
    w.verbose = False
    monkeypatch.setattr(new_mail_notice, "run", lambda notifier=None: 2)
    assert w.new_mail_notices() == 2

    def broken(notifier=None):
        raise RuntimeError("archive locked")

    monkeypatch.setattr(new_mail_notice, "run", broken)
    assert w.new_mail_notices() == 0


def test_the_console_reads_and_sets_the_choice(world, monkeypatch):
    from fastapi import HTTPException

    from gigamail.core import accounts as core_accounts
    from gigamail.http_api import rules as rules_api
    monkeypatch.setattr(core_accounts, "get_accounts", lambda: list(ACCOUNTS.by_id.values()))
    monkeypatch.setattr(core_accounts, "get_account_by_id", ACCOUNTS.get_account_by_id)
    monkeypatch.setattr(rules_api, "_watch_state", lambda: {"running": True})
    monkeypatch.setattr(rules_api, "_who", lambda: "test", raising=False)
    state = rules_api.watch_new_mail()
    assert [(a["id"], a["mode"]) for a in state["accounts"]] == [(1, "off"), (2, "off")]
    assert state["watcher_running"] is True
    state = rules_api.watch_new_mail_set(rules_api.NewMailNotice(account_id=2, mode="replied"))
    assert [(a["id"], a["mode"]) for a in state["accounts"]] == [(1, "off"), (2, "replied")]
    with pytest.raises(HTTPException) as bad:
        rules_api.watch_new_mail_set(rules_api.NewMailNotice(account_id=2, mode="loud"))
    assert bad.value.status_code == 400
    with pytest.raises(HTTPException) as gone:
        rules_api.watch_new_mail_set(rules_api.NewMailNotice(account_id=99, mode="all"))
    assert gone.value.status_code == 404
