"""Group Brain: a wrong answer of the AI never counts as "distilled", and two accounts with one group id never read each
other's notes (Codex on 1.0.2: H4.1 and H5).

Fake people, the real inbox database, worker and search tool; only the AI is a fake.

    python tests/run.py toha_brain_answers
"""
from _paths import ROOT  # noqa: E402,F401
import asyncio
import json
import os
import tempfile
import time
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="toha-brain-answers-"))
os.environ["TOHA_STATE_DIR"] = str(_TMP / "state")
os.environ["BRAINS_DIR"] = str(_TMP / "brains")
VAULT = _TMP / "brains" / "Brain Default"
VAULT.mkdir(parents=True)

import chatbot_runtime  # noqa: E402
import conversations  # noqa: E402
import localefmt  # noqa: E402
import plugin_tool_calls  # noqa: E402
import plugins_host  # noqa: E402
import turn_context  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{str(extra)[:400]}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


localefmt.dat_ngon_ngu_yeu_cau("vi")
plugins_host.ensure_shared_loaded()
import tb_runtime  # noqa: E402

rt = tb_runtime.shared()
rt.stop()
clock = [time.time()]
rt.engine.clock = lambda: clock[0]
asked, answers, _seq = [], [], [0]


def ai(_system, prompt):
    asked.append(prompt)
    return answers.pop(0) if len(answers) > 1 else answers[0]


rt.engine.complete_fn = ai


def say(chat, text, acc="a"):
    _seq[0] += 1
    conversations.ghi_su_kien({
        "channel": "telegram", "account_id": acc, "account_name": acc, "external_chat_id": chat, "chat_type": "group",
        "chat_title": "T" + chat, "external_message_id": f"m{_seq[0]}", "sender_type": "customer", "sender_id": "u1",
        "sender_name": "Lan", "text": text, "created_at": time.time() - 3000 + _seq[0]})
    return f"m{_seq[0]}"


def on(chat, acc="a", enabled=True):
    rt.store.set_group_config("telegram", acc, chat, enabled=enabled, brain="Brain Default", name=f"T{chat}{acc}")


def tick(force=True):
    start = len(asked)
    rt.engine.tick(force_distill=force)
    return asked[start:]


def state(chat):
    return rt.store.state["groups"]["telegram:a:" + chat]


def tasks():
    p = VAULT / "03_Công việc" / "Việc cần làm.md"
    return p.read_text(encoding="utf-8") if p.exists() else ""


def restart():
    rt.store.state = None
    rt.store.reload_state()


SAID = "Lan sẽ gửi báo giá cho khách trước 17 giờ"
good = json.dumps({"summary": "Lan gửi báo giá", "tasks": [{"text": "Gửi báo giá", "source": [1]}]}, ensure_ascii=False)

# ---- H4.1 an answer that says nothing usable ----
bad = {
    "null instead of a list": '{"tasks": null}',
    "an empty item": '{"tasks": [{}]}',
    "a message that does not exist": '{"tasks": [{"text": "lost", "source": [9]}]}',
    "...with a summary": '{"summary": "Lan gửi báo giá", "tasks": [{"text": "lost", "source": [9]}]}',
    "a source that is no number": '{"tasks": [{"text": "lost", "source": ["x", true, 1.5, null]}]}',
    "no source": '{"tasks": [{"text": "lost"}]}',
    "no text": '{"tasks": [{"text": "  ", "source": [1]}]}',
    "a customer without a name": '{"customers": [{"text": "đang nợ", "source": [1]}]}',
    "a finished task nobody listed": '{"done_tasks": [{"id": "v-000000000f", "source": [1]}]}',
    "a list of strings": '{"decisions": ["chốt giá"]}',
    "no known field": '{"viec": []}',
    "null and nothing else": '{"summary": null}',
    "a text that is true": '{"tasks": [{"text": true, "source": [1]}]}',
    "a text that is a number": '{"decisions": [{"text": 12, "source": [1]}]}',
    "a customer's name that is a number": '{"customers": [{"name": 12, "text": "đang nợ", "source": [1]}]}',
}
for n, (name, reply) in enumerate(bad.items()):
    chat = f"-1{n:02d}"
    say(chat, SAID)
    on(chat)
    answers[:] = [reply]
    tick()
    g = state(chat)
    check(f"H4.1 {name}: not distilled, the message still waits",
          len(g["pending_messages"]) == 1 and not g.get("pending_batch") and g["last_error"] and not g.get("last_distilled_at"), g["last_error"])
    check(f"H4.1 {name}: the next try waits its time", g["retry_at"] > clock[0] and tick(force=False) == [])
    on(chat, enabled=False)
for name, reply in (("nothing worth noting", '{"summary": "", "decisions": []}'), ("only empty lists", '{"tasks": [], "done_tasks": []}'),
                    ("null beside an empty list", '{"summary": null, "tasks": []}')):
    chat = "-2" + str(len(name))
    say(chat, "Chào cả nhà")
    on(chat)
    answers[:] = [reply]
    tick()
    check(f"H4.1 {name}: a good answer", not state(chat)["pending_messages"] and not state(chat)["last_error"], state(chat)["last_error"])
    on(chat, enabled=False)

say("-30", SAID)
on("-30")
answers[:] = ['{"tasks": [{}]}'] * 5 + [good]
for n in range(5):
    tick()
    clock[0] += 5 * 3600
    if n == 2:
        restart()
g = state("-30")
check("H4.1 five bad answers: set aside, not thrown away", [len(f["messages"]) for f in g["failed_batches"]] == [1] and not g["pending_messages"], g["failed_batches"])
check("H4.1 ...and no note was made up", "Gửi báo giá" not in tasks())
clock[0] += 7 * 3600
restart()
tick()
for _ in range(3):
    tick()
check("H4.1 ...then a good one: the task is noted exactly once", tasks().count("Gửi báo giá") == 1 and not state("-30").get("failed_batches"), tasks())

say("-31", "Tin cũ của Lan")
on("-31")
answers[:] = ['{"tasks": null}']
for _ in range(5):
    tick()
    clock[0] += 5 * 3600
say("-31", "Nam đặt phòng họp")
answers[:] = [json.dumps({"summary": "Đặt phòng", "tasks": [{"text": "Đặt phòng họp", "source": [1]}]}, ensure_ascii=False)]
prompts = tick()
check("H4.1 a batch set aside does not hold up new messages", "Đặt phòng họp" in tasks() and any("Nam đặt phòng họp" in p for p in prompts))
gone = say("-32", "Gửi báo giá mật cho khách")
on("-32")
answers[:] = ['{"tasks": [{}]}']
tick()
conversations.empty_recalled("telegram", "a", "-32", [gone])
answers[:] = [good]
clock[0] += 5 * 3600
rt.engine._take_back(rt.store.config["groups"]["telegram:a:-32"], state("-32"), rt.engine._vault(VAULT), [gone])
prompts = tick()
check("H4.1 recalled while it waits for the next try: never sent again", not any("báo giá mật" in p for p in prompts))

mixed = json.dumps({"summary": "Lan nhận việc", "tasks": [{"text": "In hợp đồng", "source": [1]}, {"text": "Việc lạc", "source": [9]}]}, ensure_ascii=False)
say("-33", "Lan in hợp đồng")
on("-33")
answers[:] = [mixed]
tick()
check("H4.1 part of the answer is bad: asked once more first, nothing written yet", "In hợp đồng" not in tasks() and len(state("-33")["pending_messages"]) == 1)
clock[0] += 5 * 3600
tick()
calls = len(asked)
tick()
check("H4.1 ...bad again: the good part is noted once, the bad part never, and the AI is left alone",
      tasks().count("In hợp đồng") == 1 and "Việc lạc" not in tasks() and not state("-33")["pending_messages"] and len(asked) == calls)

say("-34", "Lan in hợp đồng, Nam gọi khách")
on("-34")
answers[:] = [json.dumps({"summary": "Chia việc", "tasks": [{"text": "In tờ rơi", "owner": True, "due": 3, "source": [1]}, {"text": True, "source": [1]}]})]
tick()
clock[0] += 5 * 3600
tick()
noted = {t["text"]: (t["owner"], t["due"]) for t in state("-34")["tasks"]}
check("H4.1 a right item beside one of the wrong kind: only the right one is noted, without the owner and day that are no text",
      noted == {"In tờ rơi": ("", "")} and "True" not in tasks(), noted)

# ---- H5 one group id under two accounts ----
answers[:] = ['{"summary": ""}']
BOT = {"id": "bot-x", "name": "Bot"}
for acc, word in (("first", "QAfirstONLY"), ("second", "QAsecondONLY")):
    say("-905", word, acc)
    on("-905", acc)
say("-906", "QAthirdONLY", "first")
say("-906", "QAfourthONLY", "second")
on("-906", "first")
tick()


def ask(query, chat="-905", account=None, owner=False, chat_type="group", channel="telegram"):
    turn = turn_context.make(channel, sender_id="u1", chat_type=chat_type, chat_id=chat, la_chu=owner)
    if account:         # as server/main.py fills it in, from the account that received the message
        turn["inbox_account"], turn["inbox_channel"] = chatbot_runtime.inbox_address(BOT, {"account_id": account, "_kenh": "telegram"})
    tok = turn_context.bind(turn)
    try:
        return asyncio.run(plugin_tool_calls.call("toha_brain_search", {"query": query}, str(VAULT)))
    finally:
        turn_context.reset(tok)


BOTH = "QAfirstONLY QAsecondONLY"


def sees(account, **more):
    return [w for w in BOTH.split() if w in ask(w, account=account, **more)]


check("H5 the first account reads its own notes only", sees("first") == ["QAfirstONLY"], sees("first"))
check("H5 the second account reads its own notes only", sees("second") == ["QAsecondONLY"], sees("second"))
check("H5 being the owner inside the group does not widen it", sees("second", owner=True) == ["QAsecondONLY"], sees("second", owner=True))
check("H5 no account and two groups fit: refused, not guessed", sees(None) == [], sees(None))
check("H5 an unknown account: refused", sees("third") == [], sees("third"))
check("H5 this group is not ticked for the second account: refused", "QAthirdONLY" not in ask("QAthirdONLY", "-906", "second")
      and "QAthirdONLY" in ask("QAthirdONLY", "-906", "first"))
check("H5 the owner's own dashboard still searches everything",
      sees(None, chat="s1", owner=True, chat_type="private", channel="dashboard") == BOTH.split())
on("-905", "second", enabled=False)
check("H5 the group switched off: refused, the other account's stays", sees("second") == [] and sees("first") == ["QAfirstONLY"])
meta = {"chat_id": "-777", "user_id": "u1", "chat_type": "group", "account_id": "first", "platform": "telegram", "message_id": 1}
chatbot_runtime.record_customer_message(BOT, meta, "xin chào")
row = conversations._conn().execute("SELECT a.channel, a.external_account_id FROM conversations c JOIN channel_accounts a"
                                    " ON a.id=c.channel_account_id WHERE c.external_chat_id='-777'").fetchone()
check("H5 the turn names the account exactly as the inbox does", chatbot_runtime.inbox_address(BOT, meta) == (row[1], row[0]), tuple(row))

print(f"FAILED ({len(fails)}): {fails}" if fails else "OK - test_toha_brain_answers")
raise SystemExit(1 if fails else 0)
