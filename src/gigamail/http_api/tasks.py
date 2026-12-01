"""Today's board (core/tasks): the console's kanban, its reminders and
the "Add to today" button on a mail."""
import time
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from gigamail import policy
from gigamail.core import tasks

from .common import _active_id

router = APIRouter()


class NewTask(BaseModel):
    # Free text ("call Mario tomorrow at 10") is read by tasks.parse_text;
    # the explicit fields, when given, win over what the text says.
    text: str = ""
    title: Optional[str] = None
    notes: str = ""
    due_date: Optional[str] = None
    due_time: Optional[str] = None
    priority: Optional[int] = None
    # A card from a mail: it closes itself when a reply to it goes out.
    account_id: Optional[int] = None
    message_id: Optional[str] = None
    mail_from: Optional[str] = None
    mail_subject: Optional[str] = None


class TaskChanges(BaseModel):
    title: Optional[str] = None
    notes: Optional[str] = None
    due_date: Optional[str] = None
    due_time: Optional[str] = None
    clear_time: bool = False
    priority: Optional[int] = None
    status: Optional[str] = None
    position: Optional[float] = None


class Settings(BaseModel):
    enabled: Optional[bool] = None
    morning_time: Optional[str] = None
    evening_time: Optional[str] = None
    interval_minutes: Optional[int] = None
    telegram: Optional[bool] = None
    initiative: Optional[str] = None
    background: Optional[bool] = None
    followups: Optional[bool] = None


class FollowUp(BaseModel):
    # "Follow up in N hours", set on a mail being sent. `deadline` (epoch
    # seconds) is for a follow-up the console saved before it came here.
    subject: str = ""
    to_addr: str = ""
    hours: Optional[float] = None
    deadline: Optional[float] = None


def _bad(e: Exception) -> HTTPException:
    return HTTPException(400, str(e))


@router.get("/tasks")
def list_all(opened: bool = False):
    """`opened=1` when the user opens the board: from then on GigaMail
    keeps it (reply cards, morning popup). Without it, only a read."""
    if opened:
        tasks.touch()
    tasks.sync_reply_cards()
    return {"tasks": tasks.list_tasks(), "settings": tasks.settings()}


@router.post("/tasks")
def create(req: NewTask):
    # A mail opened before any account was picked in the console comes
    # without an account id: it is the active account's. Without one the
    # card could never be matched to the reply that closes it.
    account_id = req.account_id
    if req.message_id and account_id is None:
        account_id = _active_id()
    mail = {"account_id": account_id, "message_id": req.message_id,
            "mail_from": req.mail_from, "mail_subject": req.mail_subject}
    kind = "reply" if req.message_id and account_id is not None else "todo"
    try:
        if req.text.strip():
            parsed = tasks.parse_text(req.text)
        else:
            parsed = {"title": req.title or req.mail_subject or "", "due_date": None,
                      "due_time": None, "priority": 0}
        for key in ("title", "due_date", "due_time", "priority"):
            value = getattr(req, key)
            if value is not None and value != "":
                parsed[key] = value
        task = tasks.add(parsed["title"], notes=req.notes, due_date=parsed["due_date"],
                         due_time=parsed["due_time"], priority=parsed["priority"] or 0,
                         kind=kind, source="user", **mail)
    except ValueError as e:
        raise _bad(e) from e
    policy.audit("tasks", {"id": task["id"], "kind": kind}, "task_added", detail="console")
    return task


@router.patch("/tasks/{task_id}")
def change(task_id: int, req: TaskChanges):
    changes = req.model_dump(exclude={"clear_time"}, exclude_none=True)
    if req.clear_time:
        changes["due_time"] = None
    try:
        return tasks.update(task_id, **changes)
    except KeyError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise _bad(e) from e


@router.post("/tasks/followup")
def follow_up(req: FollowUp):
    """The console asks before keeping a follow-up itself: `on_board` false
    means "keep it as before" (the user turned this off, or never used the
    board)."""
    if req.deadline is None and req.hours is None:
        raise HTTPException(400, "hours or deadline is needed")
    deadline = req.deadline if req.deadline is not None else time.time() + req.hours * 3600
    try:
        task = tasks.add_followup(req.subject, req.to_addr, deadline)
    except (ValueError, OverflowError, OSError) as e:
        raise _bad(e) from e
    if task:
        policy.audit("tasks", {"id": task["id"], "kind": "followup"}, "task_added",
                     detail="console")
    return {"on_board": bool(task), "task": task}


@router.post("/tasks/{task_id}/confirm")
def keep(task_id: int):
    try:
        return tasks.confirm(task_id)
    except KeyError as e:
        raise HTTPException(404, str(e)) from e


@router.delete("/tasks/{task_id}")
def remove(task_id: int):
    if not tasks.delete(task_id):
        raise HTTPException(404, f"card {task_id} does not exist")
    return {"deleted": task_id}


@router.get("/tasks/settings")
def get_settings():
    return tasks.settings()


@router.post("/tasks/settings")
def set_settings(req: Settings):
    try:
        return tasks.save_settings(**req.model_dump(exclude_none=True))
    except ValueError as e:
        raise _bad(e) from e


@router.get("/tasks/tick")
def tick():
    """Called by the console every minute: what to show now, if anything.
    The same text goes to Telegram when the user turned it on."""
    tasks.console_seen()
    out = tasks.reminder_tick()
    if out.get("kind"):
        tasks.send_to_telegram(out)
    return out
