"""The bot asks its owner on the chat channel itself, and the owner answers there (2026-12-27).

Two ticks on a bot, both off by default:

  - `ask_owner`: when the bot needs a person it also writes to the owner, with a number. The owner answers `#12 the
    answer` in that private chat and TOHA passes those very words to the customer. `#12 nhớ: the answer` also keeps them
    for next time (`chatbot_runtime.learn_from_owner`).
  - `approve_first`: every reply waits as the conversation's draft (`conversations.save_draft`, the same draft the inbox
    shows) until the owner answers `#12 ok`, `#12 sửa: new text` or `#12 bỏ`.

No model reads the owner's answer: this file does, so a wrong guess cannot reach a customer. Only a person on the bot's
owner list, writing in a private chat with this very bot, is heard. The owner's chat must already exist on the account
the customer wrote to: the bot never opens a chat with a stranger. Without one, the bell and the inbox work as before.

The numbered question comes from Lucas Zalo Agent (MIT), written anew.
"""
from __future__ import annotations

import asyncio
import re
import sqlite3
import sys
import time
import unicodedata
from contextlib import closing
from pathlib import Path
from typing import Awaitable, Callable, Optional

import chatbot_reply_policy
import config
import conversations
import localefmt

PER_CHAT_HOUR = 10          # questions about one chat; above that only the bell rings
WAITING_MAX = 20            # open numbers of one bot
MAX_AGE_S = 3 * 86400       # an older number is no longer answered from the chat: the inbox shows what happened since
ONE_MESSAGE_MAX = 1500

_NUMBER = re.compile(r"(?m)^[ \t]*#[ \t]*(\d{1,9})\b[ \t]*[:.,-]?[ \t]*")
_REMEMBER = re.compile(r"^(?:nhớ|lưu|remember)\s*:\s*", re.I)
_EDIT = re.compile(r"^(?:sửa|edit)\s*:\s*", re.I)
_YES = {"ok", "oke", "okay", "gửi", "gửi đi", "duyệt", "yes", "send"}
_NO = {"bỏ", "bỏ qua", "huỷ", "hủy", "không gửi", "no", "skip", "drop"}
_SCHEMA = """CREATE TABLE IF NOT EXISTS tickets (
  no INTEGER PRIMARY KEY AUTOINCREMENT, bot_id TEXT NOT NULL, conv_id INTEGER NOT NULL, kind TEXT NOT NULL,
  asked TEXT NOT NULL, asker TEXT NOT NULL, draft TEXT NOT NULL, status TEXT NOT NULL, at REAL NOT NULL)"""

_deps: dict = {"tell": None, "pass_on": None, "send_draft": None, "learn": None}
_running: set = set()


def wire(*, tell: Callable[[int, str], Awaitable[dict]], pass_on: Callable[[int, str], Awaitable[dict]],
         send_draft: Callable[[int, str], Awaitable[dict]], learn: Callable[..., dict]) -> None:
    """`tell(conv, text)`: the bot writes to the owner. `pass_on(conv, text)`: the owner's words go to a customer.
    `send_draft(conv, text)`: the waiting draft goes out as the bot's reply. Each answers {"ok", "error"}."""
    _deps.update(tell=tell, pass_on=pass_on, send_draft=send_draft, learn=learn)


def _db() -> sqlite3.Connection:
    path = Path(config.STATE_DIR) / "owner_desk.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), timeout=10)
    con.row_factory = sqlite3.Row
    con.execute(_SCHEMA)
    return con


def _rows(sql: str, *args) -> list:
    with closing(_db()) as con, con:
        return con.execute(sql, args).fetchall()


def _move(no: int, before: str, after: str) -> bool:
    """Change a ticket's status only from `before`, so one number is never answered twice."""
    with closing(_db()) as con, con:
        return con.execute("UPDATE tickets SET status=? WHERE no=? AND status=?", (after, no, before)).rowcount == 1


def _owners(cfg: dict) -> list:
    return [str(x) for x in chatbot_reply_policy.normalize_config((cfg or {}).get("reply_policy"))["trainer_ids"]]


def owner_chat(cfg: dict, conv: dict) -> int:
    """The private chat of the first listed owner on the account of conversation `conv`, 0 when there is none."""
    channel, account = str(conv.get("channel") or ""), str(conv.get("channel_account_id") or "").split(":", 1)[-1]
    for owner in _owners(cfg):
        cid = conversations.conversation_id_of(channel, account, owner)
        if cid and cid != int(conv["id"]) and conversations.chat_type_of(channel, account, owner) == "private":
            return cid
    return 0


def holds(cfg: dict, meta: dict) -> bool:
    """Must the reply of this turn wait for the owner? Not the reply to the owner themself."""
    import bot_owner_identity
    return (cfg or {}).get("approve_first") is True and not bot_owner_identity.sender_is_owner(cfg, meta or {})


def _where(conv: dict, asker: str) -> str:
    name = " ".join(str(conv.get("title") or "").split())[:80]
    if conv.get("chat_type") == "group":
        return localefmt.chu(f"nhóm {name}" + (f", {asker} hỏi" if asker else ""), f"group {name}" + (f", asked by {asker}" if asker else ""))
    return asker or name or localefmt.chu("một khách", "a customer")


def _new_ticket(bot_id: str, conv_id: int, kind: str, asked: str, asker: str, draft: str) -> int:
    """Take the next number, 0 when this question must not be asked (too many, or already waiting). Runs in a thread."""
    now = time.time()
    with closing(_db()) as con, con:
        # The first UPDATE takes the write lock, so two questions at once are counted one after the other.
        con.execute("UPDATE tickets SET status='old' WHERE status='waiting' AND at<?", (now - MAX_AGE_S,))
        if kind == "approve":       # the newest draft is the only one the inbox keeps
            con.execute("UPDATE tickets SET status='replaced' WHERE conv_id=? AND kind='approve' AND status='waiting'", (conv_id,))
        count = lambda where, *a: con.execute(f"SELECT COUNT(*) FROM tickets WHERE {where}", a).fetchone()[0]      # noqa: E731
        if (count("bot_id=? AND status='waiting'", bot_id) >= WAITING_MAX
                or kind == "ask" and count("conv_id=? AND kind='ask' AND at>?", conv_id, now - 3600) >= PER_CHAT_HOUR
                or kind == "ask" and count("conv_id=? AND kind='ask' AND status='waiting' AND asked=?", conv_id, asked)):
            return 0
        return con.execute("INSERT INTO tickets(bot_id,conv_id,kind,asked,asker,draft,status,at) VALUES(?,?,?,?,?,?,'waiting',?)",
                           (bot_id, conv_id, kind, asked, asker, draft, now)).lastrowid


async def _open(cfg: dict, conv_id: int, kind: str, note: str, draft: str = "") -> bool:
    """Write one numbered message to the owner. False when it did not go out."""
    conv = conversations.chi_tiet(int(conv_id or 0))
    if not conv or not _deps["tell"]:
        return False
    to = owner_chat(cfg, conv)
    if not to:
        return False
    last = next((m for m in reversed(conversations.tin_nhan(conv_id, limit=30)) if m.get("sender_type") == "customer"), {})
    asked, asker = str(last.get("text") or "").strip()[:ONE_MESSAGE_MAX], " ".join(str(last.get("sender_name") or "").split())[:60]
    no = await asyncio.to_thread(_new_ticket, str(cfg.get("id") or ""), int(conv_id), kind, asked, asker, draft)
    if not no:
        return False
    where = _where(conv, asker)
    if kind == "ask":
        text = localefmt.chu(
            f"❓ Câu #{no}, từ {where}:\n{asked}" + (f"\n\nBot ghi: {note}" if note else "")
            + f"\n\nTrả lời ngay ở đây, bắt đầu bằng số câu, em gửi nguyên văn cho khách:\n#{no} câu trả lời\n"
              f"#{no} nhớ: câu trả lời (gửi và nhớ cho lần sau)\n#{no} bỏ",
            f"❓ Question #{no}, from {where}:\n{asked}" + (f"\n\nThe bot notes: {note}" if note else "")
            + f"\n\nAnswer right here, starting with the number. The customer gets your exact words:\n#{no} your answer\n"
              f"#{no} remember: your answer (send it and keep it for next time)\n#{no} skip")
    else:
        text = localefmt.chu(
            f"✍ Câu #{no} chờ bạn duyệt, gửi cho {where}.\nKhách nhắn: {asked}\n\nBot soạn:\n{draft}"
            + (f"\n\nBot ghi: {note}" if note else "") + f"\n\n#{no} ok\n#{no} sửa: câu bạn muốn gửi\n#{no} bỏ",
            f"✍ Reply #{no} waits for you, to {where}.\nCustomer wrote: {asked}\n\nThe bot's draft:\n{draft}"
            + (f"\n\nThe bot notes: {note}" if note else "") + f"\n\n#{no} ok\n#{no} edit: the text to send\n#{no} skip")
    try:
        sent = (await _deps["tell"](to, text) or {}).get("ok") is True
    except Exception as e:      # noqa: BLE001 - the bell already rang; this message is extra
        print(f"[owner desk] {type(e).__name__}: {e}", file=sys.stderr)
        sent = False
    if not sent:
        await asyncio.to_thread(_move, no, "waiting", "unsent")
    return sent


def _later(work) -> None:
    try:
        task = asyncio.get_running_loop().create_task(work)
    except RuntimeError:        # no event loop: a script or a test of the bell alone
        work.close()
        return
    _running.add(task)
    task.add_done_callback(_running.discard)


def ask(cfg: dict, conv_id: int, note: str) -> None:
    """The bot needs its owner for this chat. Returns at once; never raises."""
    if (cfg or {}).get("ask_owner") is True and conv_id:
        _later(_open(cfg, conv_id, "ask", str(note or "").strip()[:600]))


def ask_approval(cfg: dict, conv_id: int, draft: str, note: str = "") -> None:
    """A reply waits in the inbox as this chat's draft: tell the owner. Returns at once; never raises."""
    if conv_id and ((cfg or {}).get("approve_first") is True or (cfg or {}).get("ask_owner") is True):
        _later(_open(cfg, conv_id, "approve", str(note or "").strip()[:600], draft))


def is_answer(cfg: dict, meta: dict, text: str) -> bool:
    """Is this message the owner's answer to a number? Only the listed owner, in private, on a bot that uses this."""
    import bot_owner_identity
    m = meta or {}
    return bool(((cfg or {}).get("ask_owner") is True or (cfg or {}).get("approve_first") is True)
                and str(m.get("chat_type") or "private") == "private"
                and (_NUMBER.search(str(text or "")) or str(text or "").strip() == "#")
                and bot_owner_identity.sender_is_owner(cfg, m))


async def answer(cfg: dict, text: str) -> str:
    """Do what the owner's message says, one number after another. The machine-written report for the owner."""
    bot_id = str(cfg.get("id") or "")
    if str(text).strip() == "#":
        rows = await asyncio.to_thread(_rows, "SELECT * FROM tickets WHERE bot_id=? AND status='waiting' AND at>? ORDER BY no", bot_id, time.time() - MAX_AGE_S)
        return "\n".join(f"#{r['no']} {r['asker']}: {(r['draft'] or r['asked'])[:120]}" for r in rows) or localefmt.chu(
            "Không còn câu nào chờ bạn.", "Nothing is waiting for you.")
    parts = _NUMBER.split(unicodedata.normalize("NFC", str(text)))[1:]
    return "\n".join([await _one(cfg, int(no), said.strip()) for no, said in zip(parts[::2], parts[1::2])])


async def _one(cfg: dict, no: int, said: str) -> str:
    say = localefmt.chu
    row = next(iter(await asyncio.to_thread(_rows, "SELECT * FROM tickets WHERE no=? AND bot_id=?", no, str(cfg.get("id") or ""))), None)
    if not row or row["status"] != "waiting" or row["at"] < time.time() - MAX_AGE_S:
        return say(f"⚠️ #{no} không còn chờ trả lời, em chưa gửi gì.", f"⚠️ #{no} is no longer waiting. Nothing was sent.")
    plain, name = said.lower().rstrip(".! "), row["asker"] or say("khách", "the customer")
    conv, draft, keep = conversations.chi_tiet(row["conv_id"]), row["kind"] == "approve", False
    if plain in _NO:
        if await asyncio.to_thread(_move, no, "waiting", "dropped") and draft and _draft_is(conv, row["draft"]):
            conversations.clear_draft(row["conv_id"])
        return say(f"Đã bỏ #{no}, không gửi gì cho {name}.", f"Dropped #{no}. Nothing was sent to {name}.")
    if draft:
        if not _draft_is(conv, row["draft"]):
            await asyncio.to_thread(_move, no, "waiting", "replaced")
            return say(f"⚠️ #{no} đã được xử lý trong hộp thư hoặc có bản mới, em chưa gửi gì.",
                       f"⚠️ #{no} was handled in the inbox or has a newer draft. Nothing was sent.")
        out = row["draft"] if plain in _YES else _EDIT.sub("", said, count=1) if _EDIT.match(said) else ""
        if not out:
            return say(f"Em chưa gửi #{no}. Nhắn: #{no} ok, #{no} sửa: câu mới, hoặc #{no} bỏ.",
                       f"#{no} was not sent. Write: #{no} ok, #{no} edit: new text, or #{no} skip.")
    else:
        keep = bool(_REMEMBER.match(said))
        out = _REMEMBER.sub("", said, count=1)
        if not out:
            return say(f"#{no} chưa có câu trả lời, em chưa gửi gì.", f"#{no} has no answer yet. Nothing was sent.")
    if not conv or not await asyncio.to_thread(_move, no, "waiting", "sending"):
        return say(f"⚠️ #{no} không còn chờ trả lời, em chưa gửi gì.", f"⚠️ #{no} is no longer waiting. Nothing was sent.")
    words = f"@{row['asker']} {out}" if not draft and conv.get("chat_type") == "group" and row["asker"] else out
    try:
        res = await (_deps["send_draft"] if draft else _deps["pass_on"])(row["conv_id"], words) or {}
    except Exception as e:      # noqa: BLE001 - told to the owner below
        res = {"ok": False, "error": type(e).__name__}
    if res.get("ok") is not True:
        await asyncio.to_thread(_move, no, "sending", "waiting")
        return say(f"⚠️ Chưa gửi được #{no}: {res.get('error') or 'kênh từ chối'}. Số này vẫn chờ.",
                   f"⚠️ #{no} could not be sent: {res.get('error') or 'refused by the channel'}. It still waits.")
    await asyncio.to_thread(_move, no, "sending", "done")
    done = say(f"✅ Đã gửi #{no} cho {name}: {out[:200]}", f"✅ Sent #{no} to {name}: {out[:200]}")
    if keep:
        kept = await asyncio.to_thread(_deps["learn"], conv, [{"sender_type": "customer", "text": row["asked"]}], out, out)
        done += "\n" + (say("📚 Em đã nhớ, lần sau tự trả lời theo ý này. Mọi khách của bot đều có thể nghe câu này.",
                            "📚 Kept for next time. Any customer of this bot may hear it.")
                        if (kept or {}).get("learned") else
                        say("⚠️ Đã gửi nhưng chưa lưu lại được.", "⚠️ Sent, but it could not be kept."))
    return done


def _draft_is(conv: Optional[dict], text: str) -> bool:
    return (conversations.draft_of(conv or {}) or {}).get("text") == text
