"""The bell for a customer nobody has answered for too long (2026-12-27).

The inbox already shows who waits ("Needs you"), but only to an owner who looks at it, and the bots ring only for their
own chats. This looks once a minute at every channel account, with or without a bot, and rings the owner's bell. It
never writes to the customer.

Rules: one bell per wait (a customer who writes three more lines does not ring again; one who writes again after the
owner opened the chat does), several customers share one bell, at least QUIET_S between two bells, none while the owner
rests (the hours of the Stats tab: 21:00 to 07:00, what waited overnight rings in the morning), nobody who has been
silent for a day. Off until the owner picks a number of minutes on the Stats tab.
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
from datetime import datetime
from typing import Awaitable, Callable, Dict, List, Optional

import conversations
import localefmt

MINUTES = (0, 5, 10, 15, 30, 60, 120)      # the choices of the Stats tab, 0 = off
TICK_S = 60.0
QUIET_S = 600.0
OLDEST_S = 86400.0
NAMES = 5               # names written out in one bell, the rest are counted
_SETTING, _RUNG = "wait_bell_minutes", "wait_bell_rung"

# `rows(since) -> [{"id", "title", "since", "last"}]`: the chats that wait for the owner (routes/conversations.py).
_rows: Optional[Callable[[float], List[dict]]] = None
# `notify(text, channel)`: the bell of the chatbot group; a falsy answer means that it could not be written.
_notify: Optional[Callable[[str, str], Awaitable]] = None
_task: Optional[asyncio.Task] = None


def wire(rows=None, notify=None) -> None:
    global _rows, _notify
    _rows, _notify = rows or _rows, notify or _notify


def minutes() -> int:
    try:
        n = int(conversations.doc_trang_thai(_SETTING, "0") or 0)
    except ValueError:
        return 0
    return n if n in MINUTES else 0


def set_minutes(n: int) -> bool:
    if n not in MINUTES:
        return False
    conversations.ghi_trang_thai(_SETTING, str(n))
    return True


def _rung() -> dict:
    """{"at": time of the last bell, "chats": {conversation id: time of the last message it rang for}}"""
    try:
        d = json.loads(conversations.doc_trang_thai(_RUNG) or "{}")
        return {"at": float(d.get("at") or 0), "chats": {str(k): float(v) for k, v in (d.get("chats") or {}).items()}}
    except (ValueError, TypeError, AttributeError):
        return {"at": 0.0, "chats": {}}


def resting(now: float) -> bool:
    hour = datetime.fromtimestamp(now, localefmt.tz()).hour
    return hour >= conversations.NGHI_TU or hour < conversations.NGHI_DEN


def _long(seconds: float) -> str:
    m = max(1, int(seconds // 60))
    if m < 60:
        return localefmt.chu(f"{m} phút", f"{m} min")
    h, m = divmod(m, 60)
    return localefmt.chu(f"{h} giờ {m} phút", f"{h} h {m} min") if m else localefmt.chu(f"{h} giờ", f"{h} h")


def message(due: List[dict], now: float) -> str:
    """The words of one bell: names and minutes, never what the customers wrote (a bell shows on a locked phone)."""
    def name(r: dict) -> str:
        return " ".join(str(r.get("title") or "").split())[:60] or localefmt.chu("Khách chưa rõ tên", "Unnamed customer")
    if len(due) == 1:
        return localefmt.chu(f"{name(due[0])} đã chờ {_long(now - due[0]['since'])} chưa có ai trả lời.",
                             f"{name(due[0])} has waited {_long(now - due[0]['since'])} for an answer.")
    lines = [f"- {name(r)}: {_long(now - r['since'])}" for r in due[:NAMES]]
    if len(due) > NAMES:
        lines.append(localefmt.chu(f"- và {len(due) - NAMES} khách khác", f"- and {len(due) - NAMES} more"))
    head = localefmt.chu(f"{len(due)} khách đang chờ trả lời.", f"{len(due)} customers are waiting for an answer.")
    return head + "\n\n" + "\n".join(lines)


def due(now: float) -> List[dict]:
    """The chats to ring for now, the longest wait first. Blocking (reads the inbox)."""
    limit = minutes() * 60
    if not limit or _rows is None or resting(now):
        return []
    rung, rows, more = _rung(), [], []
    for r in _rows(now - OLDEST_S):
        told = rung["chats"].get(str(r["id"]), 0)
        if r["since"] <= told:
            if r["last"] > told:
                more.append(r)      # the wait it rang for goes on: what the customer added belongs to it
        elif now - r["since"] >= limit:
            rows.append(r)
    if more:
        _remember(more, now, rung["at"])
    if 0 <= now - rung["at"] < QUIET_S:
        return []
    return sorted(rows, key=lambda r: r["since"])


def _remember(rows: List[dict], now: float, at: float) -> None:
    # Kept after the chat is answered or opened, for as long as its messages can still ring.
    chats: Dict[str, float] = {k: v for k, v in _rung()["chats"].items() if now - v < 2 * OLDEST_S}
    chats.update({str(r["id"]): float(r["last"]) for r in rows})
    conversations.ghi_trang_thai(_RUNG, json.dumps({"at": at, "chats": chats}))


async def tick(now: Optional[float] = None) -> int:
    """One look at the inbox. Returns how many customers it rang for."""
    now = time.time() if now is None else now
    rows = await asyncio.to_thread(due, now)
    if not rows or _notify is None:
        return 0
    if not await _notify(message(rows, now), f"chatbot-chat:{rows[0]['id']}"):
        return 0            # not written: the next look tries again
    await asyncio.to_thread(_remember, rows, now, now)
    return len(rows)


async def _loop() -> None:
    while True:
        await asyncio.sleep(TICK_S)
        try:
            await tick()
        except asyncio.CancelledError:
            raise
        except Exception as e:      # noqa: BLE001 - the loop must outlive one bad look
            print(f"[customer wait] {type(e).__name__}: {e}", file=sys.stderr)


def start() -> None:
    """Start the loop on the running event loop (once). Called at server startup."""
    global _task
    if _task is None or _task.done():
        _task = asyncio.get_running_loop().create_task(_loop())
