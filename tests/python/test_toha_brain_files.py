"""Group Brain reads documents only in a group the owner ticked, and tells the owner about tasks nearly due (2026-12-27).

Real inbox database, worker, notes, document reader and app bridge; the AI, the download and the bell are fakes.

    python tests/run.py toha_brain_files
"""
from _paths import ROOT  # noqa: E402,F401
import asyncio
import datetime
import json
import os
import shutil
import tempfile
import threading
import time
import zipfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="toha-brain-files-"))
os.environ.update({"TOHA_STATE_DIR": str(_TMP / "state"), "BRAINS_DIR": str(_TMP / "brains")})
VAULT = _TMP / "brains" / "Brain Default"
VAULT.mkdir(parents=True)

import conversations  # noqa: E402
import group_brain_bridge  # noqa: E402
import localefmt  # noqa: E402
import plugins_host  # noqa: E402
import zalo_attachments  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{str(extra)[:600]}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


localefmt.dat_ngon_ngu_yeu_cau("vi")
plugins_host.ensure_shared_loaded()
import tb_due  # noqa: E402
import tb_runtime  # noqa: E402
import tb_text  # noqa: E402
import plugin as tb_plugin  # noqa: E402

DOCS = _TMP / "docs"
DOCS.mkdir()


def docx(name, *lines):
    body = "".join(f"<w:p><w:r><w:t>{x}</w:t></w:r></w:p>" for x in lines)
    with zipfile.ZipFile(DOCS / name, "w") as z:
        z.writestr("word/document.xml", '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/'
                                        f'wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>')


docx("bao-gia.docx", "Báo giá tháng 1", "Thùng lớn 250 nghìn", "mk wifi kho abc12345")
docx("tai-khoan.docx", "Tên, Mật khẩu", "kho, hoahong")
(DOCS / "la.exe").write_bytes(b"MZ")
fetched, folders, bell = [], [], []


async def fetch_file(info, inbox, max_bytes=0):
    fetched.append(info["name"])
    folders.append(Path(inbox))
    return Path(shutil.copy(DOCS / info["name"], inbox)), ""


async def notify(text):
    bell.append(text)


async def no_ai(_system, _prompt):
    raise AssertionError("the fake model is asked directly")


zalo_attachments.fetch_file = fetch_file
loop = asyncio.new_event_loop()
threading.Thread(target=loop.run_forever, daemon=True).start()
rt = tb_runtime.shared()
rt.stop()
asked, answer, seq = [], [{"summary": "ok"}], [0]
rt.engine.complete_fn = lambda _s, prompt: (asked.append(prompt), json.dumps(answer[0], ensure_ascii=False))[1]
DAY = datetime.datetime(2026, 12, 28, 7, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=7)))
clock = [time.time()]
rt.engine.clock = lambda: clock[0]


def say(text, name="", chat="g1", channel="zalo_personal", at=None):
    seq[0] += 1
    conversations.ghi_su_kien({
        "channel": channel, "account_id": "a", "account_name": "a", "external_chat_id": chat, "chat_type": "group", "chat_title": "Kho",
        "external_message_id": f"m{seq[0]}", "sender_type": "customer", "sender_id": "u1", "sender_name": "Lan", "text": text or name,
        "message_type": "file" if name else "text", "created_at": at or time.time(),
        "metadata": {"attachment": {"url": f"https://f.zdn.vn/{name}", "name": name, "size": 9}} if name else {}})
    return f"m{seq[0]}"


def distill(**reply):
    answer[0] = {"summary": "ok", **reply}
    rt.engine.tick(force_distill=True)
    return asked[-1]


group = lambda **kw: rt.store.set_group_config("zalo_personal", "a", "g1", enabled=True, brain="Brain Default", name="Kho", **kw)      # noqa: E731
group()
say("", "bao-gia.docx")
check("not ticked: nothing is downloaded, only the name is known", "250 nghìn" not in distill() and not fetched and "bao-gia.docx" in asked[-1])
KEY = "zalo_personal:a:g1"


class Request:
    def __init__(self, body):
        self.body = body

    async def json(self):
        return self.body


def switch(**body):
    return asyncio.run(tb_plugin._http_read_files(Request(body), None))["ok"]


check("the switch works without a Zalo connection, for a known group only", switch(key=KEY, on=False)
      and not switch(key="zalo_personal:a:other", on=True) and switch(key=KEY, on=True))
group()
check("the tick survives other changes of the group", rt.store.get_group_config("zalo_personal:a:g1")["read_files"] is True)
say("", "bao-gia.docx")
distill()
check("ticked, outside the running app: nothing is read", not fetched)
group_brain_bridge.wire(ask=no_ai, paused=lambda: "", loop=loop, notify=notify)
say("Báo giá mới đây")
say("", "bao-gia.docx")
prompt = distill(knowledge=[{"topic": "Giá", "text": "Thùng lớn 250 nghìn", "source": [2]}])
check("ticked: the AI gets the document's text", "Thùng lớn 250 nghìn" in prompt and '"file"' in prompt and fetched == ["bao-gia.docx"], prompt[-600:])
check("...without the password in it", "abc12345" not in prompt)
check("the download is gone, the text is kept nowhere but in the notes the AI wrote", not folders[-1].exists()
      and "Báo giá tháng 1" not in json.dumps(rt.store.state, ensure_ascii=False)
      and not any("Báo giá tháng 1" in p.read_text(encoding="utf-8") for p in VAULT.rglob("*.md")))
say("", "tai-khoan.docx")
prompt = distill()
check("a document that speaks of passwords is not read at all", "hoahong" not in prompt and '"file"' not in prompt)
say("", "la.exe")
distill()
check("other kinds of files are not downloaded", "la.exe" not in fetched)
gone = say("", "bao-gia.docx")
conversations.empty_recalled("zalo_personal", "a", "g1", [gone])
before = len(fetched)
rt.engine.tick(force_distill=True)
check("a recalled document is not fetched", len(fetched) == before)
for _ in range(5):
    say("", "bao-gia.docx")
distill()
check("three documents at most in one call", len(fetched) == before + 3, len(fetched) - before)
check("words that name a secret, and ones that do not", all(map(tb_text.speaks_of_secrets, ("Mật khẩu", "x\nPassword | y", "mã OTP", "API key")))
      and not any(map(tb_text.speaks_of_secrets, ("Báo giá tháng 1", "khẩu trang", "mk đi nhé", "mã hàng 12"))))

# ---- the bot's own words prove nothing ----
clock[0] = time.time()
say("Thùng nhỏ bao nhiêu?")
conversations.ghi_su_kien({
    "channel": "zalo_personal", "account_id": "a", "account_name": "a", "external_chat_id": "g1", "chat_type": "group",
    "chat_title": "Kho", "external_message_id": "bot1", "sender_type": "ai", "sender_id": "a", "sender_name": "Trợ lý",
    "text": "Dạ thùng nhỏ 99 nghìn ạ", "message_type": "text", "created_at": time.time()})
say("Thùng nhỏ 120 nghìn nhé, bot nói sai")
calls = len(asked)
prompt = distill(knowledge=[{"topic": "Giá sai", "text": "Thùng nhỏ 99 nghìn", "source": [2]},
                            {"topic": "Giá đúng", "text": "Thùng nhỏ 120 nghìn", "source": [2, 3]}],
                 people=[{"who": "P1", "role": "hỏi giá", "sure": True, "source": [1]}])
notes = "\n".join(p.read_text(encoding="utf-8") for p in VAULT.rglob("*.md") if "Bản gốc" not in str(p))
check("the AI is told which message is the bot's, and it is nobody in the group", '"from_bot": true' in prompt
      and "Trợ lý" not in prompt.split("People: ")[1].split("\n")[0], prompt[-900:])
check("what rests on the bot's words alone is not noted; the rest is, in one call", "Giá sai" not in notes and "Giá đúng" in notes
      and len(asked) == calls + 1)

# ---- due tasks ----
check("dates that are not dates", [tb_due.clean_date(x) for x in ("2026-12-29", "29/12", "2026-02-30", None, 5)] == ["2026-12-29", "", "", "", ""])
noon = DAY.timestamp()
clock[0] = noon
say("Lan gửi báo cáo mai nhé", at=noon - 60)
distill(tasks=[{"text": "Gửi báo cáo", "owner": "Lan", "due": "mai", "due_date": "2026-12-29", "source": [1]},
               {"text": "Trả hàng lỗi", "owner": "", "due": "hôm kia", "due_date": "2026-12-20", "source": [1]},
               {"text": "Không hạn", "owner": "", "due": "", "due_date": "", "source": [1]}])
tasks = {t["text"]: t for t in rt.store.state["groups"]["zalo_personal:a:g1"]["tasks"]}
check("the day is kept; a deadline before the day it was said is not", tasks["Gửi báo cáo"]["due_date"] == "2026-12-29"
      and tasks["Trả hàng lỗi"]["due_date"] == "" and not bell, tasks)
clock[0] = noon + 2 * 3600
rt.engine.tick()
rt.engine.tick()
check("the day before, after 8, one notice to the owner", len(bell) == 1 and "Ngày mai: Gửi báo cáo (Lan) · Kho · nhóm nói: mai" in bell[0]
      and "Không hạn" not in bell[0], bell)
clock[0] = noon + 86400 + 2 * 3600
tb_plugin.tb_runtime.shared().store.config["remind"] = False
rt.store.save_config()
rt.engine.tick()
check("switched off: silent", len(bell) == 1)
rt.store.config["remind"] = True
rt.store.save_config()
rt.engine.tick()
check("on the day, once more", len(bell) == 2 and "Hôm nay: Gửi báo cáo" in bell[1], bell)
clock[0] += 86400
work = next(p for p in VAULT.rglob("*.md") if "- [ ] Gửi báo cáo" in p.read_text(encoding="utf-8"))
kept = work.read_text(encoding="utf-8")
work.write_text(kept.replace("- [ ] Gửi báo cáo", "- [x] Gửi báo cáo"), encoding="utf-8")
rt.engine.tick()
check("ticked in Obsidian: no more notices", len(bell) == 2, bell)
work.write_text(kept, encoding="utf-8")
task = tasks["Gửi báo cáo"]
rt.store.state["groups"]["zalo_personal:a:g1"]["tasks"][0]["done"] = False
rt.engine.tick()
clock[0] += 86400
rt.engine.tick()
check("overdue: once, not every day", len(bell) == 3 and "Quá hạn: Gửi báo cáo" in bell[2], bell)
rows = conversations.tin_gan_day("zalo_personal", "a", "g1", 100)
check("nothing was ever written into the group", [r["external_message_id"] for r in rows if r["sender_type"] != "customer"] == ["bot1"])
loop.call_soon_threadsafe(loop.stop)
print("\n" + (f"{len(fails)} FAILED" if fails else "all passed"))
raise SystemExit(1 if fails else 0)
