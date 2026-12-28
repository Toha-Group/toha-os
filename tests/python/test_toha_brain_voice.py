"""Group Brain writes down the voice messages of a group the owner ticked (2026-12-27).

Real inbox database, worker, notes and app bridge; the AI, the download and the ear are fakes.

    python tests/run.py toha_brain_voice
"""
from _paths import ROOT  # noqa: E402,F401
import asyncio
import json
import os
import tempfile
import threading
import time
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="toha-brain-voice-"))
os.environ.update({"TOHA_STATE_DIR": str(_TMP / "state"), "BRAINS_DIR": str(_TMP / "brains")})
VAULT = _TMP / "brains" / "Brain Default"
VAULT.mkdir(parents=True)

import conversations  # noqa: E402
import group_brain_bridge  # noqa: E402
import localefmt  # noqa: E402
import plugins_host  # noqa: E402
import zalo_attachments  # noqa: E402
import zalo_voice_history  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{str(extra)[:700]}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


localefmt.dat_ngon_ngu_yeu_cau("vi")
plugins_host.ensure_shared_loaded()
import plugin as tb_plugin  # noqa: E402
import tb_runtime  # noqa: E402
import tb_vault  # noqa: E402

words, heard = {}, []       # words: voice name -> what the ear answers


async def fetch_file(info, folder, max_bytes=0):
    path = Path(folder) / info["name"]
    path.write_bytes(info["name"].encode())
    return path, ""


async def ear(data, _name):
    name = data.decode()
    heard.append(name)
    said = words.get(name, "")
    if callable(said):
        said = said()
    return said if isinstance(said, dict) else {"ok": True, "text": said}


async def no_ai(_system, _prompt):
    raise AssertionError("the fake model is asked directly")


zalo_attachments.fetch_file = fetch_file
zalo_voice_history.HEAR = ear
loop = asyncio.new_event_loop()
threading.Thread(target=loop.run_forever, daemon=True).start()
group_brain_bridge.wire(ask=no_ai, paused=lambda: "", loop=loop)
rt = tb_runtime.shared()
rt.stop()
asked, answer, seq = [], [{"summary": "ok"}], [0]
rt.engine.complete_fn = lambda _s, prompt: (asked.append(prompt), json.dumps(answer[0], ensure_ascii=False))[1]
clock = [0.0]
rt.engine.clock = lambda: time.time() + clock[0]
KEY = "zalo_personal:a:g1"
RAW = tb_vault.LABELS["vi"]["dirs"]["raw"]


def say(text="", voice=None, who="Lan", at=None, channel="zalo_personal", host="voice-aac-dl.zdn.vn", account="a", chat="g1"):
    seq[0] += 1
    mid = f"m{seq[0]}"
    url = f"https://{host}/v{seq[0]}.aac"
    if voice is not None:
        words[f"v{seq[0]}.aac"] = voice
    conversations.ghi_su_kien({
        "channel": channel, "account_id": account, "account_name": "a", "external_chat_id": chat, "chat_type": "group", "chat_title": "Kho",
        "external_message_id": mid, "sender_type": "customer", "sender_id": who, "sender_name": who, "text": text or url,
        "message_type": "text" if voice is None else "audio", "created_at": at or time.time(),
        "metadata": {} if voice is None else {"audio_url": url}})
    return mid


def distill(**reply):
    answer[0] = {"summary": "ok", **reply}
    rt.engine.tick(force_distill=True)
    return asked[-1] if asked else ""


def pages(raw):
    return "\n".join(p.read_text(encoding="utf-8") for p in VAULT.rglob("*.md") if p.relative_to(VAULT).as_posix().startswith(RAW) == raw).replace("\\", "")


class Request:
    def __init__(self, body):
        self.body = body

    async def json(self):
        return self.body


def switch(on, key=KEY):
    return asyncio.run(tb_plugin._http_hear_voice(Request({"key": key, "on": on}), None))["ok"]


def state():
    return rt.store.state["groups"][KEY]


def group():
    rt.store.set_group_config("zalo_personal", "a", "g1", enabled=True, brain="Brain Default", name="Kho")


def everything():
    return pages(True) + pages(False) + json.dumps(rt.store.state, ensure_ascii=False) + "\n".join(asked)


group()
say("Chào cả nhà")
say(voice="Đừng nghe câu này")
distill()
check("not ticked: nothing is heard", not heard and "(tin thoại)" in pages(True) and "Đừng nghe" not in everything())
say(voice="Gửi trước lúc bật")
time.sleep(0.02)
check("the switch is for a known group only", switch(True) and not switch(True, "zalo_personal:a:other"))
since = rt.store.get_group_config(KEY)["hear_from"]
group()
check("the tick survives other changes of the group, and pressing it again keeps its start",
      switch(True) and rt.store.get_group_config(KEY)["hear_from"] == since > 0)
say(voice="Chiều mai anh Tú giao 20 thùng cho kho Hà Đông nhé")
prompt = distill(tasks=[{"text": "Giao 20 thùng cho kho Hà Đông", "owner": "Tú", "source": [2]}])
rows = [json.loads(ln) for ln in prompt.splitlines() if ln.startswith('{"num"')]
check("ticked: the AI reads what was said and is told that it was spoken", rows[-1]["text"].endswith("Chiều mai anh Tú giao 20 thùng cho kho Hà Đông nhé")
      and rows[-1]["voice"] is True and "voice" not in rows[0], rows)
check("...a message sent before the tick is left alone", "Gửi trước lúc bật" not in everything() and len(heard) == 1, heard)
check("...the task is in the notes and the source line shows the words", "Giao 20 thùng cho kho Hà Đông" in pages(False)
      and "(tin thoại) Chiều mai anh Tú giao 20 thùng" in pages(True), pages(True))
distill()
rt.store.state = None
rt.store.reload_state()
distill()
check("nothing is heard twice, not after a restart either", len(heard) == 1, heard)

# ---- the AI fails after the message was heard ----
complete = rt.engine.complete_fn


def ai_down(_system, _prompt):
    raise RuntimeError("no connection")


say(voice="Nhập thêm mười bao xi măng")
rt.engine.complete_fn = ai_down
rt.engine.tick(force_distill=True)
rt.engine.complete_fn = complete
calls = len(heard)
prompt = distill()
check("the AI fails: the next try does not pay for hearing again", "Nhập thêm mười bao xi măng" in prompt and len(heard) == calls, heard)

# ---- recalled ----
gone = say(voice="Lương tháng này của cả phòng")
distill(knowledge=[{"topic": "Lương", "text": "Lương cả phòng", "source": [1]}])
seq[0] += 1
conversations.ghi_su_kien({"channel": "zalo_personal", "account_id": "a", "external_chat_id": "g1", "chat_type": "group", "external_message_id": f"r{seq[0]}",
                           "sender_type": "system", "text": "thu hồi", "message_type": "text", "created_at": time.time(),
                           "metadata": {"zalo_event": "recall", "targets": [gone]}})
distill()
check("a recalled voice message leaves the archive, the notes and the state", "Lương" not in pages(True) + pages(False) + json.dumps(rt.store.state, ensure_ascii=False))

# ---- secrets, spoken and typed next to a voice message ----
say(voice="Mật khẩu két sắt là hoa hồng chín chín")
prompt = distill()
check("a voice message that speaks of a password is not written down anywhere", "hoa hồng chín chín" not in everything(), prompt[-300:])
check("...and the owner is told", "Không ghi lại tin thoại của Lan" in pages(False), pages(False)[-500:])
say(voice="Em báo lại chuyện mật khẩu két sắt, hôm qua anh Tú đổi rồi, số mới là ba chín năm năm")
distill()
check("...also when the value comes long after the word", "ba chín năm năm" not in everything())
say("Cho chị xin mã OTP với", who="Mai")
say(voice="bốn bảy sáu một hai tám nhé chị")
distill()
check("a code spelled out after somebody asked for it", "bốn bảy sáu" not in everything())
say(voice="476128")
say("mã OTP đó nhé")
distill()
check("a code spoken before it is named", "476128" not in everything())
say(voice="Em gửi mật khẩu wifi kho nhé")
say("Trang2024!x")
distill()
check("a password typed after a voice message that names it", "Trang2024!x" not in everything(), pages(True)[-400:])
say("hoahong99!kz", who="Hùng")
say(voice="mật khẩu đó nhé", who="Hùng")
distill()
check("a password typed before a voice message that names it", "hoahong99" not in everything(), pages(True)[-400:])
say("Cho anh xin mật khẩu phần mềm", who="Mai")
say(voice="Chị ơi chiều nay xe về trễ, khách ở Long Biên hẹn lại chín giờ sáng mai, chị báo kho giúp em")
prompt = distill()
check("a longer message near such a question is still kept", "khách ở Long Biên hẹn lại chín giờ sáng mai" in prompt, prompt[-400:])

# ---- not heard ----
n = len(heard)
down = [True]
say(voice=lambda: {"ok": False, "ly_do": "loi"} if down[0] else "Khách đổi sang màu xanh")
say("Tin chữ đi kèm")
calls = len(asked)
rt.engine.tick(force_distill=True)
check("the ear is down: the messages wait", len(asked) == calls and len(heard) == n + 1 and state()["retry_at"] > time.time())
rt.engine.tick()
check("...and are not tried again at once", len(heard) == n + 1)
down[0] = False
prompt = distill()
check("...then nothing is missing", "Khách đổi sang màu xanh" in prompt and "Tin chữ đi kèm" in prompt)
down[0], n = True, len(heard)
say(voice={"ok": False, "ly_do": "loi"}, who="Phúc")
say("Vẫn phải ghi câu này")
for _ in range(4):
    rt.engine.tick(force_distill=True)
check("never heard: after three tries the other messages go on, and the owner is told", len(heard) == n + 3 and "Vẫn phải ghi câu này" in asked[-1]
      and "Chưa nghe được tin thoại của Phúc" in pages(False), (len(heard) - n, pages(False)[-300:]))
calls = len(asked)
say(voice={"ok": False, "ly_do": "khong_nghe_ro"}, who="Vy")
distill()
check("no words in it: no fuss", len(asked) == calls + 1 and "của Vy" not in pages(False))
say(voice={"ok": False, "ly_do": "thieu_key"}, who="Vy")
distill()
row = [g for g in tb_plugin._http_status(None, None)["groups"] if g["key"] == KEY][0]
check("no ear in this install: the page says so, the notes do not", row["hear_voice"] and row["voice_problem"] == "no_ear" and "của Vy" not in pages(False))
say(voice="Mai nghỉ lễ")
distill()
check("...until one is there", [g for g in tb_plugin._http_status(None, None)["groups"] if g["key"] == KEY][0]["voice_problem"] == "")
n = len(heard)
say(voice="Địa chỉ lạ", host="example.com")
for _ in range(3):
    rt.engine.tick(force_distill=True)
check("a link that is not Zalo's is never fetched", len(heard) == n and "Địa chỉ lạ" not in everything())

# ---- many, long, switched off ----
n = len(heard)
for k in range(12):
    say(voice=f"Câu số {k} trong ngày")
distill()
check("many voice messages at once: each heard once, all sent", len(heard) == n + 12 and all(f"Câu số {k} trong ngày" in asked[-1] for k in range(12)))
say(voice="dài " * 2500 + "CUỐI TIN")
check("a five-minute message reaches the AI whole", "CUỐI TIN" in distill())
check("switched off", switch(False))
n = len(heard)
say(voice="Tắt rồi thì thôi")
distill()
check("...nothing more is heard", len(heard) == n and "Tắt rồi" not in everything())
html = tb_plugin._http_page(None, None)
check("the page offers it and says where the voice goes", "hear-voice" in html and "Groq, OpenAI, Gemini" in html)

loop.call_soon_threadsafe(loop.stop)
if fails:
    raise SystemExit(f"{len(fails)} failed: {fails}")
print("all ok")
