"""The bot sends a real Zalo sticker (personal Zalo).

The Agent writes one line, `[STICKER:<mood>]`, the way it writes a reaction (`bot_reaction`). TOHA takes the line out of
the answer and sends the sticker itself, into the chat of this turn only: the model never names a chat, so no message
can talk it into sending a sticker somewhere else. toha-zalo (`zalo_send_sticker`) turns the mood into a picture.

A sticker is a message the customer sees, so it follows the rules of one: none while the owner holds the bot's replies
for approval, none in a chat a person took over. At most one per chat in `GAP_S` seconds, failed tries included, so a
bot in a lively group does not flood it and a Zalo that refuses stickers is not asked at every message.

The moods and the 3-minute gap come from the TOHA owner's earlier OpenClaw bot.
"""
from __future__ import annotations

import re
import time
from typing import Any, Dict, Optional, Tuple

CHANNELS = ("zalo_personal",)       # channels whose transport can send one (`channels.zalo_personal.Transport._send_sticker`)
# Offered to the bot: the friendly ones of toha-zalo `STICKER_MOODS` (src/mcp/send-sticker.js). A sad, sorry or angry
# customer gets words, never a cartoon.
MOODS = ("hello", "goodbye", "thanks", "agree", "happy", "laugh", "love", "cute", "wow", "celebrate", "encouragement")
GAP_S = 180
MAX_CHATS = 500
_MARK_RE = re.compile(r"\[\s*sticker\s*:([^\]\n]{0,30})\]", re.I)
_LAST: Dict[tuple, float] = {}      # (account, chat) -> when the last sticker was tried

PROMPT_HINT = f"""
## Gửi sticker Zalo

Bạn gửi được sticker Zalo thật vào cuộc chat này: thêm một dòng `[STICKER:<kiểu>]`, kiểu là một trong
{", ".join(MOODS)}. TOHA chọn hình hợp kiểu đó và gửi ngay sau câu trả lời; đừng tả hình hay nhắc tới dòng này.
Được nhờ gửi sticker thì gửi, đừng nói là không làm được. Ngoài ra chỉ dùng khi không khí đang vui hoặc thân (chào
hỏi, cảm ơn, chúc mừng) và hướng dẫn vai không cấm. Không dùng khi khách phàn nàn, buồn, đang bàn tiền bạc hay
chuyện nghiêm túc, và đừng dùng cho mọi tin. Khách đang hỏi thì phải trả lời bằng chữ, sticker chỉ đi kèm.
"""
WAIT_HINT = """
## Gửi sticker Zalo

Bạn vừa gửi một sticker vào cuộc chat này nên lượt này chưa gửi thêm được. Được nhờ thì hẹn vài phút nữa.
"""


def pick(text: Any) -> Tuple[str, Optional[str], bool]:
    """(answer without the marker, the mood or None, was there a marker). Every marker is removed so none reaches a
    customer; the first one naming a mood the bot may use wins."""
    s = str(text or "")
    found = [m.group(1).strip().lower() for m in _MARK_RE.finditer(s)]
    if not found:
        return s, None, False
    clean = _MARK_RE.sub("", s)
    clean = re.sub(r"[ \t]+\n", "\n", clean)
    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
    return clean, next((name for name in found if name in MOODS), None), True


def waiting(account: Any, chat: Any, now: Optional[float] = None) -> bool:
    """True while this chat had a sticker less than `GAP_S` seconds ago."""
    at = _LAST.get((str(account), str(chat)))
    return at is not None and (time.time() if now is None else now) - at < GAP_S


def claim(account: Any, chat: Any, now: Optional[float] = None) -> bool:
    """Take this chat's turn to get a sticker, just before sending it. False when it had one too recently."""
    now = time.time() if now is None else now
    if waiting(account, chat, now):
        return False
    if len(_LAST) >= MAX_CHATS:
        for k in [k for k, at in _LAST.items() if now - at >= GAP_S]:
            del _LAST[k]
    _LAST[(str(account), str(chat))] = now
    return True


def prompt_hint(account: Any, chat: Any) -> str:
    return WAIT_HINT if waiting(account, chat) else PROMPT_HINT
