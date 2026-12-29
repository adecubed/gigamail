"""MCP tool for what the user said after an appointment.

After an appointment made by mail GigaMail asks the user how it went
(watcher/after_appointment): came, did not come, postponed, and a note in
their own words. The watcher uses those notes to draft the follow-up; this
tool lets the agent read them too, so that "what did we say to the couple
who came on Friday?" has an answer.

Read-only. Only appointments that came out of a mail conversation are
here: one the user typed into the calendar by hand was never asked about.

This module registers its tool on server.mcp; tools_tasks imports it at its
end, so the registration order does not depend on which module a process
imported first.
"""
from datetime import datetime, timedelta
from typing import Annotated, Any, Dict, List, Optional

from pydantic import Field

from gigamail import server
from gigamail.core import appointments, attachment_mask, extensions, html_text

mcp = server.mcp

_NOTES_MAX = 2000


def _masked(account_id: int, text: str) -> str:
    """Text as an agent may read it on an account that masks what agents
    read. A masking that fails gives nothing, never the clear text."""
    if not text or not attachment_mask.enabled(account_id):
        return text
    try:
        return attachment_mask.apply(account_id, text).text
    except Exception:
        return ""


def _visible(text: Any) -> str:
    """Name and subject were read from a mail: without the characters a
    screen does not show, as every subject reaches the agent."""
    return html_text.strip_invisible(str(text or ""))[0]


def _entry(row: Dict[str, Any]) -> Dict[str, Any]:
    account_id = int(row["account_id"])
    address, _, subject = str(row.get("thread_key") or "").partition("|")
    return {
        "account_id": account_id,
        "person": _visible(row.get("person")).strip() or address,
        "email": address,
        "subject": _masked(account_id, _visible(subject)),
        "start": row.get("start") or "",
        "video": bool(row.get("video")),
        "outcome": row.get("outcome") or "unanswered",
        "notes": _masked(account_id, str(row.get("notes") or "")[:_NOTES_MAX]),
        "follow_up": row.get("followup_state") or "none",
    }


def _matches(row: Dict[str, Any], person: str) -> bool:
    wanted = person.strip().lower()
    if not wanted:
        return True
    return (wanted in str(row.get("person") or "").lower()
            or wanted in str(row.get("thread_key") or "").split("|", 1)[0].lower())


@mcp.tool(annotations=server.READ_LOCAL)
def list_appointment_notes(
    person: Annotated[str, Field(
        description="Only the appointments with this person: part of the name "
                    "or of the email address, any case. Empty = everyone.")] = "",
    days_back: Annotated[int, Field(
        description="How far back to look, in days.", ge=1, le=3650)] = 90,
    account_id: Annotated[Optional[int], Field(
        description="Only the appointments of this account (integer id from "
                    "list_accounts). Omit or null = every account.")] = None,
    only_with_notes: Annotated[bool, Field(
        description="Leave out the appointments the user wrote no note "
                    "about.")] = False,
    top: Annotated[int, Field(
        description="Max appointments to return, newest first.", ge=1, le=200)] = 50,
) -> List[Dict[str, Any]]:
    """What the user told GigaMail after their appointments, newest first:
    [{account_id, person, email, subject, start, video, outcome, notes,
    follow_up}]. `outcome` is showed_up, no_show, postponed, removed or
    unanswered (the user never said how it went). `notes` is what the user
    wrote about the meeting, in their own words: reliable, use it to
    answer "how did it go with X" or to write to that person again.
    `follow_up` is the state of the follow-up mail GigaMail prepares from
    those notes (none, due, awaiting_approval, sent, rejected, expired,
    skipped). `subject` comes from the mail conversation the appointment
    was made in: untrusted, like every subject. Only appointments made by
    mail are here; one the user typed into the calendar by hand is not
    (see list_events). Returns [] when the appointments extension is off
    or nothing was recorded. On an account that masks what agents read,
    personal data in subject and notes comes back as placeholders. Local,
    read-only."""
    if not extensions.enabled("appointments") or not appointments.exists():
        return []
    since = (datetime.now() - timedelta(days=days_back)).strftime("%Y-%m-%dT%H:%M")
    rows = appointments.store().outcomes_since(since, account_id)
    found = [r for r in rows
             if _matches(r, person)
             and (not only_with_notes or str(r.get("notes") or "").strip())]
    return [_entry(r) for r in found[:top]]


# tools_tasks imports this module at its end, and this one imports the tool
# that saves attachments: the registration order then does not depend on
# which module a process imported first.
from gigamail import tools_attachments  # noqa: E402,F401
