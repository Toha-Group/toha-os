"""The bell for a customer nobody has answered for too long (2026-12-27): real inbox store, routes and loop step, a fake bell.

    python tests/run.py customer_wait
"""
from _paths import ROOT  # noqa: E402,F401
import asyncio
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="toha-wait-"))
os.environ.update({"TOHA_STATE_DIR": str(_TMP / "state"), "BRAINS_DIR": str(_TMP / "brains"), "TOHA_ALLOWED_HOSTS": "testserver"})

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import chatbot_store  # noqa: E402
import conversations  # noqa: E402
import customer_wait  # noqa: E402
import localefmt  # noqa: E402
import routes.conversations as rc  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{str(extra)[:500]}]" if extra != "" and not cond else ""))
    if not cond:
        fails.append(name)


localefmt.dat_ngon_ngu_yeu_cau("vi")
running, called = {"on": True}, []
app = FastAPI()
rc.register(app, rc.ConversationsDeps(bot_status=lambda b: {"running": running["on"]}, pending=lambda b: called))
web = TestClient(app)
bells, bell_ok = [], [True]


async def bell(text, channel):
    bells.append((text, channel))
    return {"id": "x"} if bell_ok[0] else None


customer_wait.wire(notify=bell)
# Yesterday noon in the owner's time zone: every message below is older than the real clock.
NOON = (datetime.now(localefmt.tz()) - timedelta(days=1)).replace(hour=12, minute=0, second=0, microsecond=0).timestamp()
MIN = 60
seq = [0]


def say(chat, at, who="customer", text="Còn hàng không ạ", name=None, **more):
    seq[0] += 1
    r = conversations.ghi_su_kien({"channel": "zalo_personal", "account_id": "nick", "account_name": "Nick", "external_chat_id": chat,
                                   "chat_type": "private", "external_message_id": f"m{seq[0]}", "sender_type": who, "sender_id": chat,
                                   "sender_name": name or chat, "text": text, "message_type": "text", "created_at": at, **more})
    return r["conversation_id"]


def look(at):
    n = len(bells)
    asyncio.run(customer_wait.tick(at))
    return [b[0] for b in bells[n:]]


def fresh():
    """A bell that has never rung."""
    conversations.ghi_trang_thai("wait_bell_rung", "")


lan = say("Lan", NOON)
check("off by default", customer_wait.minutes() == 0 and look(NOON + 60 * MIN) == [])
check("only the minutes of the list can be picked", web.post("/conversations/wait-bell", data={"minutes": 7}).status_code == 400 and customer_wait.minutes() == 0)
check("turned on from the Stats tab", web.post("/conversations/wait-bell", data={"minutes": 15}).json() == {"ok": True, "minutes": 15}
      and web.get("/conversations/insights?days=7").json()["wait_bell"] == 15)
check("not yet long enough", look(NOON + 14 * MIN) == [])
rang = look(NOON + 16 * MIN)
check("an account without a bot: the bell rings, with the name and the minutes", rang == ["Lan đã chờ 16 phút chưa có ai trả lời."], rang)
check("...it opens that chat and does not repeat what the customer wrote", bells[-1][1] == f"chatbot-chat:{lan}" and "Còn hàng" not in rang[0])
check("one bell per wait", look(NOON + 40 * MIN) == [])
say("Lan", NOON + 41 * MIN, text="Alo")
check("...also when the customer writes more", look(NOON + 70 * MIN) == [])
conversations.danh_dau_da_doc(lan)
check("the owner opened the chat: no longer waiting", look(NOON + 80 * MIN) == [])
conversations.mark_unread(lan)
check("marked unread by hand: the same messages do not ring again", look(NOON + 90 * MIN) == [])
conversations.danh_dau_da_doc(lan)
say("Lan", NOON + 100 * MIN)
check("the customer writes again: a new wait, counted from there", look(NOON + 110 * MIN) == [] and look(NOON + 116 * MIN) == ["Lan đã chờ 16 phút chưa có ai trả lời."])
say("Lan", NOON + 118 * MIN, who="human", text="Còn em nhé")
conversations.dat_che_do(lan, "human")
say("Lan", NOON + 120 * MIN, text="Cho em 2 cái")
check("the owner answers by hand and took the chat over: the next question rings too", look(NOON + 130 * MIN) == [] and len(look(NOON + 136 * MIN)) == 1)
say("Lan", NOON + 137 * MIN, who="human", text="Ok em")

# ---- who does not count ----
T = NOON + 200 * MIN
say("Ban moi", T, text="Bạn vừa kết bạn với Ban moi")
say("Nhom", T, chat_type="group", chat_title="Nhóm bán hàng")
hidden = say("An", T)
conversations.set_hidden(hidden, True)
react = say("Tim", T, who="human", text="Cảm ơn chị")
say("Tim", T + 1, text="❤️", message_type="reaction")
check("a friend notice, a group, a hidden chat and a reaction do not ring", look(T + 30 * MIN) == [], bells[-1:])

# ---- a bot on duty ----
chatbot_store.get_bot = lambda b: {"id": b, "name": "Bot", "reply_when": "always"} if b == "b1" else None
chatbot_store.chat_allowed = lambda *a, **k: True
T = NOON + 250 * MIN
say("Co bot", T, bot_id="b1")
check("a bot is on duty: it answers, no bell", look(T + 16 * MIN) == [], bells[-1:])
running["on"] = False
check("...the bot is switched off: the bell rings", look(T + 17 * MIN) == ["Co bot đã chờ 17 phút chưa có ai trả lời."], bells[-1:])
running["on"] = True

# ---- several customers ----
T = NOON + 300 * MIN
for k in range(7):
    say(f"Khach {k}", T + k * MIN)
rang = look(T + 30 * MIN)
check("several customers share one bell, the longest wait first, the rest counted", len(rang) == 1 and "7 khách đang chờ" in rang[0]
      and rang[0].index("Khach 0: 30 phút") < rang[0].index("Khach 4: 26 phút") and "Khach 5" not in rang[0] and "và 2 khách khác" in rang[0], rang)
say("Muon", T + 16 * MIN)
check("the next bell comes at least ten minutes later", look(T + 32 * MIN) == [] and len(look(T + 41 * MIN)) == 1)

# ---- the bell could not be written ----
say("Hong", T + 60 * MIN)
bell_ok[0] = False
look(T + 80 * MIN)
bell_ok[0] = True
check("the bell could not be written: it is tried again", len(look(T + 81 * MIN)) == 1 and look(T + 100 * MIN) == [])

# ---- the night, a day later ----
night = NOON + 10 * 3600
say("Dem", night)
check("no bell at night", look(night + 30 * MIN) == [] and look(NOON + 18.9 * 3600) == [])
rang = look(NOON + 19 * 3600)
check("...it rings in the morning", rang == ["Dem đã chờ 9 giờ chưa có ai trả lời."], rang)
fresh()
check("nothing older than a day", all("Khach" not in t and "Muon" not in t for t in look(NOON + 300 * MIN + 25 * 3600)))
say("Cu", NOON + 3 * 3600)
say("Cu", NOON + 26 * 3600, text="Có ai không")
rang = look(NOON + 3 * 3600 + 24 * 3600)
check("...but one who waits longer and has just asked again does ring", any("Cu đã chờ 24 giờ" in t or "Cu: 24 giờ" in t for t in rang), rang)
fresh()
web.post("/conversations/wait-bell", data={"minutes": 0})
check("turned off", look(NOON + 20 * 3600) == [])

# ---- names ----
now = NOON
check("a name cannot break the bell into lines, an unknown one is said so", "\n" not in customer_wait.message([{"title": "A\n# B", "since": now - 60 * MIN}], now)
      and customer_wait.message([{"title": "", "since": now - 95 * MIN}], now) == "Khách chưa rõ tên đã chờ 1 giờ 35 phút chưa có ai trả lời.")

if fails:
    raise SystemExit(f"{len(fails)} failed: {fails}")
print("all ok")
