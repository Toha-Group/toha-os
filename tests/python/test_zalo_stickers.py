"""Real Zalo stickers on personal Zalo, END TO END: fake MCP, fake model, real bot.

    python tests/run.py zalo_stickers      (no network, nothing is sent)

Owner 2026-12-28: "phần quan trọng là thả sticker đang chưa làm đc". This file guards:
  1. The Agent's `[STICKER:<mood>]` becomes one `zalo_send_sticker` call into the chat of that turn, after the words.
  2. The marker never reaches a customer, the inbox or a draft, on any path.
  3. Limits: one per chat in 3 minutes, none in a chat waiting for approval, taken over, or gone stale.
  4. Its echo is filed as the bot's and never counts as the owner typing, which would silence the bot.
"""
from _paths import ROOT, SERVER  # noqa: E402,F401
import asyncio
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-stickers-")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import bot_sticker  # noqa: E402
import chatbot_reply_policy as rp  # noqa: E402
import chatbot_runtime  # noqa: E402
import chatbot_store  # noqa: E402
import conversations  # noqa: E402
import zalo_personal_channel as zc  # noqa: E402
import zalo_sent_ledger  # noqa: E402
from channels import zalo_personal  # noqa: E402,F401
zc.saved_groups = lambda conn_id: None  # every chat passes here: test_zalo_chon_nhom.py checks the ticked groups

_fails = []


def check(name, cond, them=""):
    print(("ok   " if cond else "FAIL ") + name + (("  [" + str(them)[:500] + "]") if them and not cond else ""))
    if not cond:
        _fails.append(name)


CONN = {"id": "zalo-1", "label": "Shop Hoa", "connector_id": "zalo"}
GROUP = "6661001"
CALLS, FEED, PROMPTS = [], [], []          # CALLS: (tool, args) in the order Zalo saw them
ANSWER = {"v": "", "during": None}
STICKER = {"error": ""}
ids = iter(range(1, 10_000))


async def _fake_call(conn, tool, args):
    if tool in ("zalo_send_message", "zalo_send_sticker", "zalo_add_reaction"):
        CALLS.append((tool, dict(args)))
        if tool == "zalo_send_sticker" and STICKER["error"]:
            raise RuntimeError(STICKER["error"])
        return {"success": True, "messageId": "s" + str(next(ids))}
    if tool == "zalo_list_threads":
        return {"threads": [{"threadId": GROUP, "name": "Nhóm khách quen", "type": "group"}]}
    if tool == "zalo_get_messages":
        tin = list(FEED)
        FEED.clear()
        return {"messages": tin, "nextCursor": "c" + str(time.time())}
    return {}


zc._ket_noi = lambda: [dict(CONN)]
zc._goi = _fake_call
zc.NHUONG_GIAY = 0.02
zc.THU_LAI_TEN_GIAY = 0
zc.CHO_KHACH_IM = 0


async def _engine(text, meta, progress, *, channel="", bot=None, **_kw):
    PROMPTS.append(chatbot_runtime.build_bot_prompt(bot or {}, meta))
    if ANSWER["during"]:
        ANSWER["during"]()
    return {"text": ANSWER["v"], "files": []}


BRAIN = Path(tempfile.mkdtemp(prefix="brain-stickers-"))
chatbot_runtime.wire(answer=_engine, brain_root=lambda b: str(BRAIN),
                     read_agent=lambda br, slug: ({"name": "Hoa", "role": "Tư vấn hoa"}, "Trả lời ngắn gọn."))


def message(text, thread, group=False, **extra):
    n = str(next(ids))
    m = {"id": "m" + n, "threadId": thread, "threadType": "group" if group else "dm",
         "senderId": "7001" if group else thread, "senderName": "Lan", "isSelf": False, "text": text,
         "timestamp": int(time.time() * 1000) - 1000, "type": "text", "cliMsgId": "c" + n}
    m.update(extra)
    return m


def own_sticker(thread, group=False):
    """What toha-zalo reads back after a sticker of this account, whoever sent it."""
    return message(json.dumps({"id": 1, "catId": 2, "type": 7}), thread, group, isSelf=True, senderId="",
                   type="chat.sticker")


def rows(thread):
    return conversations.tin_gan_day(zc.KENH, CONN["id"], thread, 40)


def tools():
    return [c[0] for c in CALLS]


def stickers():
    return [c[1] for c in CALLS if c[0] == "zalo_send_sticker"]


def no_marker_out():
    return not any("STICKER" in str(c[1].get("text") or "").upper() for c in CALLS)


# ============================================================
# 1. bot_sticker
# ============================================================
check("the marker leaves the words and names the mood",
      bot_sticker.pick("Dạ chúc mừng chị!\n[STICKER:celebrate]") == ("Dạ chúc mừng chị!", "celebrate", True))
check("only the marker, any case and spacing", bot_sticker.pick("[ sticker : Thanks ]") == ("", "thanks", True))
check("an unknown mood is removed too and sends nothing", bot_sticker.pick("ok [STICKER:banana]") == ("ok", None, True))
check("several markers: one sticker, all removed",
      bot_sticker.pick("[STICKER:x] chào [STICKER:hello] [STICKER:wow]") == ("chào", "hello", True))
check("no marker: text untouched", bot_sticker.pick("Dạ  giá  500k") == ("Dạ  giá  500k", None, False))
check("a sad, sorry or angry sticker is never offered to a bot", not {"sad", "sorry", "angry"} & set(bot_sticker.MOODS))
js = (ROOT / "third_party/toha-zalo/src/mcp/send-sticker.js").read_text(encoding="utf-8")
known = set(re.findall(r"^    (\w+): \[", js, re.M))
check("every mood offered to a bot exists in toha-zalo", set(bot_sticker.MOODS) <= known, set(bot_sticker.MOODS) - known)
check("one sticker per chat in the gap, other chats and accounts are separate",
      bot_sticker.claim("a", "1", 1000) and not bot_sticker.claim("a", "1", 1000 + bot_sticker.GAP_S - 1)
      and bot_sticker.claim("a", "2", 1001) and bot_sticker.claim("b", "1", 1001)
      and bot_sticker.claim("a", "1", 1000 + bot_sticker.GAP_S))
check("a customer cannot plant the marker in what the judge reads",
      "STICKER" not in rp.clean_chat_text("ok [STICKER:love] nhé", 100))
catalog = json.loads((ROOT / "system/mcp-catalog.json").read_text(encoding="utf-8"))
check("the hub treats sending a sticker as sending a message",
      any("zalo_send_sticker" in lst and "zalo_send_message" in lst for lst in
          re.findall(r"\[[^\[\]]*zalo_send_message[^\[\]]*\]", json.dumps(catalog))))

# ============================================================
# 2. End to end
# ============================================================
bid, loi = chatbot_store.create_bot({"name": "Hoa", "agent_slug": "hoa", "brain": "b", "account_ids": ["zalo-1"],
                                     "muc_quyen": "suggest", "reply_when": "always", "groups": [GROUP]})
check("bot created", bool(bid) and not loi, loi)


async def turn(answer, *msgs, during=None):
    CALLS.clear()
    PROMPTS.clear()
    ANSWER.update(v=answer, during=during)
    FEED.extend(msgs)
    await zc.doc_mot_lan(dict(CONN))
    t0 = time.time()
    while zc._VIEC and time.time() - t0 < 8:
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.2)


async def run():
    ok, err = chatbot_runtime.start_bot(bid)
    check("bot started", ok, err)

    await turn("Dạ em cảm ơn chị nhiều ạ\n[STICKER:thanks]", message("mình vừa đặt 10 bông nhé", "8001"))
    check("the words go first, then the sticker", tools() == ["zalo_send_message", "zalo_send_sticker"], CALLS)
    check("the sticker goes to the same private chat",
          stickers() == [{"threadId": "8001", "threadType": 0, "mood": "thanks"}], CALLS)
    check("the marker reaches neither the customer nor the inbox",
          no_marker_out() and not any("STICKER" in str(r["text"]).upper() for r in rows("8001")), CALLS)
    check("the live prompt offers stickers", PROMPTS and "[STICKER:" in PROMPTS[0])

    # The echo, then a new message: the bot must still be on duty.
    await turn("", own_sticker("8001"))
    last = rows("8001")[-1]
    check("the echo is filed once, as the bot's", last["message_type"] == "sticker" and last["sender_type"] == "ai"
          and last["sender_name"] == "Hoa", last)
    check("CANARY: the echo is not the owner typing", ("zalo-1", "8001") not in zc._TAY, zc._TAY)
    await turn("Dạ vâng ạ\n[STICKER:happy]", message("gửi thêm sticker đi", "8001"))
    check("the bot still answers, without a second sticker inside 3 minutes",
          tools() == ["zalo_send_message"] and no_marker_out(), CALLS)
    check("the prompt tells it to wait instead of offering one", "[STICKER:" not in PROMPTS[0] and "sticker" in PROMPTS[0])

    # The owner's own sticker is still the owner's.
    await turn("", own_sticker("8001"))
    check("a sticker the owner sends by hand still counts as the owner's",
          rows("8001")[-1]["sender_type"] == "human" and ("zalo-1", "8001") in zc._TAY, rows("8001")[-1])

    await turn("[STICKER:hello]", message("hello shop", "8002"))
    check("only a sticker: just the sticker goes out", tools() == ["zalo_send_sticker"], CALLS)
    await turn("[STICKER:banana]", message("alo", "8003"))
    check("an unknown mood alone: nothing goes out, not even the marker", not CALLS, CALLS)

    await turn("[STICKER:laugh]\n[CAM_XUC:haha]", message("haha vui ghê", "8004"))
    check("a sticker and a reaction together", sorted(tools()) == ["zalo_add_reaction", "zalo_send_sticker"], CALLS)

    await turn("Chào cả nhóm\n[STICKER:hello]", message("chào shop", GROUP, True))
    check("in a group it goes to that group", stickers() == [{"threadId": GROUP, "threadType": 1, "mood": "hello"}], CALLS)
    await turn("", own_sticker(GROUP, True))
    check("and its echo there is the bot's", rows(GROUP)[-1]["sender_type"] == "ai", rows(GROUP)[-1])

    # A silent or escalated turn sends no sticker.
    await turn("[IM_LANG]\n[STICKER:happy]", message("ok", "8005"))
    check("the Agent chose silence: no sticker", not CALLS, CALLS)

    # Zalo refuses: the words still went out, the failure is on the bot card, the next own sticker is the owner's.
    STICKER["error"] = "ERROR: No Zalo sticker found for: vui"
    await turn("Dạ vui quá ạ\n[STICKER:happy]", message("shop ơi hoa đẹp lắm", "8006"))
    STICKER["error"] = ""
    check("a refused sticker leaves the words alone and is tried once",
          tools() == ["zalo_send_message", "zalo_send_sticker"], CALLS)
    await turn("", own_sticker("8006"))
    check("a refused sticker leaves nothing behind that would claim the owner's next one",
          rows("8006")[-1]["sender_type"] == "human", rows("8006")[-1])

    # The owner approves the replies of this chat first.
    await turn("Dạ", message("alo", "8007"))
    cid = conversations.conversation_id_of(zc.KENH, CONN["id"], "8007")
    conversations.dat_che_do(cid, "draft")
    await turn("Dạ em chào chị\n[STICKER:hello]", message("chào shop", "8007"))
    check("a chat waiting for approval: nothing goes out by itself", not CALLS, CALLS)
    check("and the bot is not offered a sticker there", PROMPTS and "[STICKER:" not in PROMPTS[0])
    draft = conversations.draft_of(conversations.chi_tiet(cid)) or {}
    check("the draft waits with the words and without the marker", draft.get("text") == "Dạ em chào chị", draft)

    # A person takes over while the bot is writing.
    await turn("Dạ", message("alo", "8008"))
    cid8 = conversations.conversation_id_of(zc.KENH, CONN["id"], "8008")
    await turn("[STICKER:happy]", message("vui quá", "8008"), during=lambda: conversations.dat_che_do(cid8, "human"))
    check("a person took over while the bot was writing: no sticker", not CALLS, CALLS)

    # The owner's "A.I. viết" and the try-out: these texts are read and sent as they are.
    ANSWER.update(v="Dạ em chào chị\n[CAM_XUC:heart]\n[STICKER:hello]", during=None)
    PROMPTS.clear()
    for as_draft in (True, False):
        out = await chatbot_runtime.manual_answer(conversations.chi_tiet(cid), conversations.tin_nhan(cid), draft=as_draft)
        check(f"the reply the owner asks for has only the words (draft={as_draft})", out.get("text") == "Dạ em chào chị", out)
    trial = await chatbot_runtime.try_message(bid, "chào shop")
    check("so does the try-out", trial.get("text") == "Dạ em chào chị", trial)
    check("and none of these three is offered a sticker it could not send",
          len(PROMPTS) == 3 and not any("[STICKER:" in p for p in PROMPTS), len(PROMPTS))
    chatbot_runtime.stop_bot(bid)


asyncio.run(run())

# ============================================================
# 3. An engine that sends one with the tool (TOHA's chat, a job)
# ============================================================
check("the ledger knows the sticker tool as a send", zalo_sent_ledger.is_send_tool("zalo_send_sticker"))
zalo_sent_ledger.note("zalo-1", "zalo_send_sticker", {"threadId": "8100", "mood": "wow"})
zc._ghi_lo(dict(CONN), [own_sticker("8100")], {})
row = rows("8100")[-1]
check("its echo is TOHA's, not the owner typing",
      json.loads(row["metadata_json"]).get("tu_toha") is True and ("zalo-1", "8100") not in zc._TAY, row)

if _fails:
    print(f"\nFAIL - test_zalo_stickers: {len(_fails)} lỗi: " + "; ".join(_fails))
    sys.exit(1)
print("\nOK - test_zalo_stickers: all pass")
