"""Tasks that are nearly due, told to the OWNER only: once the day before, once on the day, once when it has passed.

The date is the AI's reading of what the group said, so the notice quotes the group's own words beside it. Nothing is ever
sent into a group.
"""
from __future__ import annotations

import datetime

FROM_HOUR = "08:00"
MAX_LINES = 15          # tasks in one notice; more of them make more notices
MAX_LINE = 185          # 15 such lines fit in one item of the bell (server/inbox.py MAX_BODY_OF)
FAR_DAYS = 400


def clean_date(value: object) -> str:
    """"YYYY-MM-DD" when it is a real date, else ""."""
    try:
        return datetime.date.fromisoformat(str(value or "").strip()).isoformat()
    except ValueError:
        return ""


def believable(due_date: str, said_on: str) -> bool:
    """A deadline before the day it was said, or years away, is a misread one."""
    due, said = datetime.date.fromisoformat(due_date), datetime.date.fromisoformat(said_on)
    return 0 <= (due - said).days <= FAR_DAYS


def stage(task: dict, today: str) -> str:
    """"soon", "today", "late" or "" for one open task on the day `today`."""
    if task.get("done") or not task.get("due_date"):
        return ""
    days = (datetime.date.fromisoformat(task["due_date"]) - datetime.date.fromisoformat(today)).days
    return "late" if days < 0 else "today" if days == 0 else "soon" if days == 1 else ""


def is_told(task: dict, now: str) -> bool:
    """Whether the owner was told that this task is "soon", "today" or "late" for the day it is due now."""
    return task.get("told") == now and task.get("told_due", task["due_date"]) == task["due_date"]


def mark_told(task: dict, now: str) -> None:
    task.update(told=now, told_due=task["due_date"])


def line(when: str, task: dict, note: str, said: str) -> str:
    """One task in a notice. A long text is cut, so that its group and the ones below it still show."""
    def short(value: object, most: int) -> str:
        text = " ".join(str(value or "").split())
        return text if len(text) <= most else text[:most - 1].rstrip() + "…"
    owner = f" ({short(task['owner'], 30)})" if task.get("owner") else ""
    due = f" · {said}: {short(task['due'], 30)}" if task.get("due") else ""
    head, tail = f"- {when}: ", f"{owner} · {short(note, 40)}{due}"
    return head + short(task["text"], MAX_LINE - len(head) - len(tail)) + tail


def collect(groups: list[dict], today: str) -> list[tuple[str, dict, dict]]:
    """[(stage, group, task)] not told yet, the most urgent first. Marks nothing."""
    found = [(now, g, t) for g in groups for t in g.get("tasks") or [] if (now := stage(t, today)) and not is_told(t, now)]
    order = ("late", "today", "soon")
    return sorted(found, key=lambda x: (order.index(x[0]), x[2]["due_date"]))
