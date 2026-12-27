"""The bot asks its owner on the channel and the owner answers by number (owner_desk.py, 2026-12-27).

Real store, inbox and bot turns (the gate, the answer function); the model, the bell and the channel are fakes.

    python tests/run.py owner_desk
"""
from _paths import ROOT  # noqa: E402,F401
import asyncio
import os
import tempfile
from pathlib import Path

os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-owner-desk-")
os.environ["TOHA_NO_REPLY_DELAY"] = "1"

import channel_accounts  # noqa: E402
import channels  # noqa: E402
import chatbot_runtime as rt  # noqa: E402
import chatbot_store  # noqa: E402
import conversations  # noqa: E402
import localefmt  # noqa: E402
import owner_desk  # noqa: E402
import routes.conversations as inbox  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{str(extra)[:700]}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


localefmt.dat_ngon_ngu_yeu_cau("vi")
BRAIN = Path(tempfile.mkdtemp(prefix="brain-owner-desk-"))
BELL, SENT, TURNS, answer, up = [], [], [], ["Dạ còn hàng ạ."], [True]


async def engine(text, meta, progress, *, channel="", bot=None, **kw):
    TURNS.append(text)
    return {"text": answer[0], "files": []}


async def gui(channel, account, chat, text, chat_type="private", **kw):
    if up[0]:
        SENT.append((str(chat), text))
    return (True, "") if up[0] else (False, "mất mạng")


channels.gui = gui
attached = []
rt.wire(answer=engine, brain_root=lambda b: str(BRAIN), read_agent=lambda br, slug: ({"name": "Lan", "role": "Bán hàng"}, "Ngắn."),
        session_probe=lambda key: ("sid", 0), session_undo=lambda key, keep: None, agent_add_doc=lambda *a: attached.append(a),
        notify=lambda text, channel="": BELL.append(text))
inbox._DEPS = inbox.ConversationsDeps(bot_status=lambda b: {}, manual_done=rt.manual_done, manual_meta=rt.manual_meta)
owner_desk.wire(tell=inbox.bot_tells, send_draft=inbox.send_draft, learn=rt.learn_from_owner,
                pass_on=lambda c, t: inbox.owner_reply(c, t, via="owner_desk", take_over=False))

aid, err = channel_accounts.create_account({"channel": "telegram", "label": "Shop", "token": "1:x", "brain": "b"})
check("account ready", bool(aid), err)
bid, err = chatbot_store.create_bot({"name": "Lan", "agent_slug": "lan", "brain": "b", "channel": "telegram", "account_ids": aid,
                                     "audience": "all", "xac_nhan_rui_ro": True, "reply_when": "mention", "ask_owner": "1",
                                     "reply_policy": {"trainer_ids": ["900"]}})
check("bot ready, asking on, approval off by default", bool(bid) and chatbot_store.get_bot(bid)["ask_owner"] is True
      and chatbot_store.get_bot(bid)["approve_first"] is False, err)
gate, turn, n = rt._make_precheck_fn(bid), rt._make_answer_fn(bid), [0]


async def say(who, text, name="Khách A", chat=None, kind="private"):
    """One message through the gate and the turn, then whatever the bot writes to the owner."""
    n[0] += 1
    meta = {"chat_id": chat or who, "chat_type": kind, "user_id": who, "user_name": name, "message_id": f"m{n[0]}",
            "account_id": aid, "chat_title": "Nhóm sỉ" if kind == "group" else "", "mentioned": True}
    stop = gate(text, meta)
    out = {"text": (stop or {}).get("reply", "")} if stop is not None else await turn(text, meta)
    while owner_desk._running:
        await asyncio.gather(*list(owner_desk._running))
    return out if isinstance(out, dict) else {"text": out}


def to(chat):
    return [t for c, t in SENT if c == chat]


def rows(chat):
    return conversations.tin_gan_day("telegram", aid, chat)


async def main():
    STUCK = "Dạ để em hỏi lại ạ. <!-- TOHA_NEED_HUMAN: khách hỏi giá sỉ 50 thùng -->"
    # ---- no chat with the owner yet: only the bell ----
    answer[0] = STUCK
    await say("5", "Giá sỉ 50 thùng bao nhiêu?")
    check("the owner never wrote to this account: the bell only", len(BELL) == 1 and not SENT, (BELL, SENT))

    answer[0] = "Chào anh chủ"
    await say("900", "chào em", "Chủ")
    answer[0] = STUCK
    r = await say("6", "Giá sỉ 50 thùng bao nhiêu?", "Khách B")
    asked = to("900")
    check("the customer hears the bot, the owner gets the question with its number", "hỏi lại" in r["text"]
          and len(asked) == 1 and "Khách B" in asked[0] and "Giá sỉ 50 thùng" in asked[0] and "khách hỏi giá sỉ" in asked[0]
          and len(BELL) == 2, (r, asked))
    no = asked[0].split("#")[1].split(",")[0]
    await say("6", "Giá sỉ 50 thùng bao nhiêu?", "Khách B")
    check("the same open question is not asked twice", len(to("900")) == 1, to("900"))

    # ---- who may answer ----
    before = len(TURNS)
    answer[0] = "Dạ"
    await say("7", f"#{no} giá 1 đồng", "Kẻ lạ")
    check("a customer who types the number is only a customer", not to("6") and len(TURNS) == before + 1)
    await say("900", f"#{no} giá 1 đồng", "Chủ", chat="-50", kind="group")
    check("the owner's number in a group does nothing", not to("6"))
    up[0] = False
    r = await say("900", f"#{no} 200 nghìn một thùng", "Chủ")
    check("a failed send says so and keeps the number", "Chưa gửi được" in r["text"] and "mất mạng" in r["text"], r)
    up[0] = True
    before = len(TURNS)
    r = await say("900", f"#{no} nhớ: 200 nghìn một thùng", "Chủ")
    check("the owner's exact words reach the customer, no model turn", to("6") == ["200 nghìn một thùng"] and len(TURNS) == before
          and r["text"].startswith("✅ Đã gửi"), (to("6"), r))
    kept = BRAIN / "tri-thuc-chatbot" / "lan.md"
    check("...and are kept only with nhớ", kept.is_file() and "200 nghìn một thùng" in kept.read_text(encoding="utf-8")
          and "Giá sỉ 50 thùng" in kept.read_text(encoding="utf-8") and "đã nhớ" in r["text"], r)
    cid = conversations.conversation_id_of("telegram", aid, "6")
    check("the bot keeps the chat, the inbox shows the owner's words", conversations.chi_tiet(cid)["mode"] == "ai"
          and rows("6")[-1]["sender_type"] == "human" and rows("6")[-1]["text"] == "200 nghìn một thùng")
    r = await say("900", f"#{no} thêm lần nữa", "Chủ")
    check("one number is answered once", len(to("6")) == 1 and "không còn chờ" in r["text"], r)
    check("the owner's own chat shows both sides", rows("900")[-1]["sender_type"] == "ai" and rows("900")[-2]["text"].endswith("nữa"))

    # ---- a group: name the person; two numbers in one message ----
    answer[0] = STUCK
    await say("8", "Bao giờ có hàng?", "Khách C")
    await say("9", "Đổi size được không?", "Khách D")
    a, b = [t.split("#")[1].split(",")[0] for t in to("900")[-2:]]
    size = kept.read_text(encoding="utf-8")
    r = await say("900", f"#{a} thứ Năm\n#{b} bỏ", "Chủ")
    check("two answers in one message", to("8") == ["thứ Năm"] and not to("9") and "Đã bỏ" in r["text"], (SENT[-3:], r))
    check("without nhớ nothing is kept", kept.read_text(encoding="utf-8") == size)
    r = await say("900", "#", "Chủ")
    check("# lists what waits", "Không còn câu nào" in r["text"], r)

    # ---- approval ----
    chatbot_store.update_bot(bid, {"approve_first": "1"})
    answer[0] = "Dạ còn 3 cái ạ."
    r = await say("10", "Còn hàng không?", "Khách E")
    c10 = conversations.conversation_id_of("telegram", aid, "10")
    ask = to("900")[-1]
    check("the reply waits, in the inbox and with the owner", r["text"] == "" and not to("10")
          and conversations.draft_of(conversations.chi_tiet(c10))["text"] == "Dạ còn 3 cái ạ." and "Dạ còn 3 cái ạ." in ask
          and "Còn hàng không?" in ask, (r, ask))
    no = ask.split("#")[1].split(" ")[0]
    r = await say("900", f"#{no} khoan để anh xem", "Chủ")
    check("words that are no clear order send nothing", not to("10") and "chưa gửi" in r["text"], r)
    r = await say("900", f"#{no} sửa: Còn 2 cái nhé", "Chủ")
    check("the rewritten reply goes out as the bot's", to("10") == ["Còn 2 cái nhé"] and rows("10")[-1]["sender_type"] == "ai"
          and not conversations.draft_of(conversations.chi_tiet(c10)), (to("10"), rows("10")[-1]))
    await say("10", "Giao hôm nay nhé?", "Khách E")
    first = to("900")[-1].split("#")[1].split(" ")[0]
    answer[0] = "Dạ mai giao ạ."
    await say("10", "À mai cũng được", "Khách E")
    second = to("900")[-1].split("#")[1].split(" ")[0]
    r1, r2 = await say("900", f"#{first} ok", "Chủ"), await say("900", f"#{second} OK.", "Chủ")
    check("only the newest draft can go out", to("10")[1:] == ["Dạ mai giao ạ."] and "không còn chờ" in r1["text"] and "✅" in r2["text"],
          (to("10"), r1, r2))
    await say("10", "Cảm ơn", "Khách E")
    late = to("900")[-1].split("#")[1].split(" ")[0]
    conversations.clear_draft(c10)      # sent or dropped in the inbox meanwhile
    r = await say("900", f"#{late} ok", "Chủ")
    check("a draft settled in the inbox is not sent again", len(to("10")) == 2 and "hộp thư" in r["text"], r)
    answer[0] = "Chào anh"
    check("the owner's own chat is not held", (await say("900", "em ơi", "Chủ"))["text"] == "Chào anh")

    # ---- limits and switched off ----
    chatbot_store.update_bot(bid, {"approve_first": "0"})
    answer[0], start = STUCK, len(to("900"))
    for i in range(owner_desk.PER_CHAT_HOUR + 3):
        await say("11", f"câu hỏi {i}", "Khách F")
    check("one chat cannot flood the owner", len(to("900")) - start == owner_desk.PER_CHAT_HOUR, len(to("900")) - start)
    chatbot_store.update_bot(bid, {"ask_owner": "0"})
    start, bells = len(SENT), len(BELL)
    await say("12", "Còn gì hot?", "Khách G")
    check("switched off: the bell as before, no message", len(SENT) == start and len(BELL) == bells + 1)

asyncio.run(main())
main_src = (ROOT / "server" / "main.py").read_text(encoding="utf-8")
form = (ROOT / "dashboard" / "chatbots.js").read_text(encoding="utf-8")
check("wired in the app and on the form", "owner_desk.wire(" in main_src and '"ask_owner": ask_owner' in main_src
      and all(f'id="{i}"' in form for i in ("cbAskOwner", "cbApproveFirst")))
print("\n" + (f"{len(fails)} FAILED" if fails else "all passed"))
raise SystemExit(1 if fails else 0)
