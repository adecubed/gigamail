# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""Today's board, with the console closed.

The console shows the board's reminders while it runs (it asks
core/tasks.reminder_tick every minute). When it is closed nobody asks, so
the watcher does, once per tick: the reminder becomes a desktop
notification, and goes to Telegram when the user turned that on. The
user can turn this off in the board's reminders ("background").

Only reminders leave from here. The watcher writes no card and does
nothing for one: core/tasks decides what to say, and says nothing until
the user has used the board (the store is never created from here).
"""
from datetime import datetime
from typing import Optional

from gigamail import policy
from gigamail.core import desktop_notify, tasks


def tick(now: Optional[datetime] = None) -> int:
    """Send the reminder due now, if any. Returns how many were sent."""
    out = tasks.reminder_tick(now, background=True)
    if not out.get("kind"):
        return 0
    tasks.send_to_telegram(out)
    lines = tasks.reminder_text(out, policy.user_lang(), hint=False).split("\n")
    if len(lines) > 1:
        title, body = lines[0], "\n".join(lines[1:])
    else:
        title, body = "GigaMail", lines[0]
    # A click opens the board: before, the notification had nothing behind
    # it, and a click on the list of things to do opened nothing.
    label = "📋 Apri la bacheca" if policy.user_lang() == "it" else "📋 Open the board"
    desktop_notify.notify(title, body, actions=[(label, desktop_notify.BOARD_URL)],
                          sticky=False)
    policy.audit("tasks", {"kind": out["kind"]}, "task_reminder", detail="watcher")
    return 1
