"""The agent reads what the user said after an appointment."""
from datetime import datetime, timedelta

import pytest

from gigamail import tools_appointments
from gigamail.core import appointments, attachment_mask

SUBJECT = "visit to the flat in via roma 10"


def _iso(days_ago: int, hour: int = 17) -> str:
    day = datetime.now() - timedelta(days=days_ago)
    return day.replace(hour=hour, minute=0, second=0, microsecond=0).isoformat(
        timespec="minutes")


def _outcome(store, address, start, person="", account_id=2, outcome="",
             notes="", followup="", video=False):
    thread = f"{address}|{SUBJECT}"
    key = f"{account_id}-{address}-{start}"
    store.outcome_new(account_id, thread, start, person, video, key)
    store.outcome_update(key, outcome=outcome, notes=notes,
                         followup_state=followup)


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_EXTENSIONS", "appointments")
    monkeypatch.setattr(attachment_mask, "enabled", lambda account_id: False)
    st = appointments.AppointmentStore(tmp_path / "app.db")
    appointments.set_store(st)
    yield st
    appointments.set_store(None)


def test_notes_come_back_newest_first_with_who_and_how_it_went(store):
    _outcome(store, "mario.rossi@example.com", _iso(10), "Mario Rossi",
             outcome="showed_up", notes="Liked the two-room flat on the first floor",
             followup="sent")
    _outcome(store, "anna.bianchi@example.com", _iso(3), "Anna Bianchi",
             outcome="no_show", video=True)
    got = tools_appointments.list_appointment_notes()
    assert [g["person"] for g in got] == ["Anna Bianchi", "Mario Rossi"]
    assert got[1] == {
        "account_id": 2, "person": "Mario Rossi",
        "email": "mario.rossi@example.com", "subject": SUBJECT,
        "start": _iso(10), "video": False, "outcome": "showed_up",
        "notes": "Liked the two-room flat on the first floor",
        "follow_up": "sent"}
    assert got[0]["video"] is True and got[0]["notes"] == ""
    assert got[0]["follow_up"] == "none"


def test_an_appointment_the_user_never_answered_about_says_so(store):
    _outcome(store, "mario.rossi@example.com", _iso(2))
    got = tools_appointments.list_appointment_notes()
    assert got[0]["outcome"] == "unanswered"
    # no name was read from the mail: the address stands in for it
    assert got[0]["person"] == "mario.rossi@example.com"


def test_person_matches_part_of_the_name_or_of_the_address(store):
    _outcome(store, "mario.rossi@example.com", _iso(5), "Mario Rossi")
    _outcome(store, "a.bianchi@example.com", _iso(4), "Anna")
    names = lambda **kw: [g["person"] for g in  # noqa: E731
                          tools_appointments.list_appointment_notes(**kw)]
    assert names(person="ROSSI") == ["Mario Rossi"]
    assert names(person="bianchi") == ["Anna"]
    assert names(person="verdi") == []


def test_account_days_back_notes_only_and_top_narrow_the_list(store):
    _outcome(store, "mario.rossi@example.com", _iso(5), "Mario Rossi",
             account_id=1, notes="Wants the garage too")
    _outcome(store, "anna.bianchi@example.com", _iso(4), "Anna Bianchi")
    _outcome(store, "luca.verdi@example.com", _iso(200), "Luca Verdi",
             notes="Will call back in spring")
    names = lambda **kw: [g["person"] for g in  # noqa: E731
                          tools_appointments.list_appointment_notes(**kw)]
    assert names() == ["Anna Bianchi", "Mario Rossi"]
    assert names(days_back=365) == ["Anna Bianchi", "Mario Rossi", "Luca Verdi"]
    assert names(account_id=1) == ["Mario Rossi"]
    assert names(only_with_notes=True) == ["Mario Rossi"]
    assert names(days_back=365, top=1) == ["Anna Bianchi"]


def test_extension_off_gives_nothing(store, monkeypatch):
    _outcome(store, "mario.rossi@example.com", _iso(1), notes="Came with his wife")
    monkeypatch.setenv("GIGAMAIL_EXTENSIONS", "")
    assert tools_appointments.list_appointment_notes() == []


def test_reading_never_creates_the_store(tmp_path, monkeypatch):
    monkeypatch.setenv("GIGAMAIL_EXTENSIONS", "appointments")
    appointments.set_store(None)
    path = tmp_path / "never.db"
    monkeypatch.setattr(appointments, "_db_path", lambda: path)
    assert tools_appointments.list_appointment_notes() == []
    assert not path.exists()
    assert appointments._store is None


def test_a_masking_account_gets_notes_and_subject_masked(store, monkeypatch):
    _outcome(store, "mario.rossi@example.com", _iso(1), "Mario Rossi",
             account_id=1, notes="Call him on 333 1234567")
    _outcome(store, "anna.bianchi@example.com", _iso(2), "Anna Bianchi",
             account_id=2, notes="Budget 300k")
    monkeypatch.setattr(attachment_mask, "enabled", lambda aid: aid == 1)
    monkeypatch.setattr(
        attachment_mask, "apply",
        lambda aid, text: attachment_mask.Masked(f"<masked {len(text)}>", 1, False, []))
    masked, clear = tools_appointments.list_appointment_notes()
    assert masked["notes"] == f"<masked {len('Call him on 333 1234567')}>"
    assert masked["subject"] == f"<masked {len(SUBJECT)}>"
    assert "333" not in str(masked)
    # the other account does not mask: its notes are as written
    assert clear["notes"] == "Budget 300k" and clear["subject"] == SUBJECT


def test_a_masking_that_fails_withholds_the_text(store, monkeypatch):
    _outcome(store, "mario.rossi@example.com", _iso(1), "Mario Rossi",
             notes="Call him on 333 1234567")
    monkeypatch.setattr(attachment_mask, "enabled", lambda aid: True)

    def broken(aid, text):
        raise RuntimeError("rules unreadable")
    monkeypatch.setattr(attachment_mask, "apply", broken)
    got = tools_appointments.list_appointment_notes()[0]
    assert got["notes"] == "" and got["subject"] == ""
    assert got["person"] == "Mario Rossi"


def test_invisible_characters_in_name_and_subject_are_left_out(store):
    hidden = chr(0x200B) + chr(0xE0041)
    store.outcome_new(2, f"mario.rossi@example.com|vis{hidden}it", _iso(1),
                      f"Mario{hidden} Rossi", False, "k-invisible")
    got = tools_appointments.list_appointment_notes()[0]
    assert got["person"] == "Mario Rossi" and got["subject"] == "visit"
