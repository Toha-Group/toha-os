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
import tb_vault  # noqa: E402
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


trouble, rung = [""], []


async def notify(text, key, bell_only=False):
    """The app's bell: "" when it could not keep the notice, and one key rings once."""
    if trouble[0] == "error":
        raise RuntimeError("the bell is down")
    if trouble[0] == "refused":
        return ""
    if key not in rung:
        rung.append(key)
        bell.append(text)
    if trouble[0] == "slow":
        raise TimeoutError
    return "kept"


async def no_ai(_system, _prompt):
    raise AssertionError("the fake model is asked directly")


zalo_attachments.fetch_file = fetch_file
group_brain_bridge.notice_filed = lambda key: key in rung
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


def files_in(prompt):
    return [json.loads(ln)["file"].split("|")[0] for ln in prompt.splitlines() if ln.startswith('{"num"') and '"file"' in ln]


def notes():
    return "\n".join(p.read_text(encoding="utf-8") for p in VAULT.rglob("*.md") if not p.relative_to(VAULT).as_posix().startswith(tb_vault.LABELS["vi"]["dirs"]["raw"]))


def waiting():
    return len(rt.store.state["groups"][KEY]["pending_messages"])


# Codex on 8efacba: the fourth document of one batch was ticked off without anyone having read it.
for n in range(1, 9):
    docx(f"gia-{n}.docx", f"TEP{n}|")
    say("", f"gia-{n}.docx")
say("Gửi cả nhà 8 báo giá")
calls = len(asked)
distill()
seen = [files_in(p) for p in asked[calls:]]
check("eight documents: three at most in one call, and every one is read once", seen == [["TEP1", "TEP2", "TEP3"], ["TEP4", "TEP5", "TEP6"], ["TEP7", "TEP8"]], seen)
check("...the messages are sent once each", waiting() == 0 and sum(p.count("Gửi cả nhà 8 báo giá") for p in asked[calls:]) == 1)
for n in range(1, 5):
    say("", f"gia-{n}.docx")
calls, complete, tries = len(asked), rt.engine.complete_fn, [0]


def second_call_fails(system, prompt):
    tries[0] += 1
    if tries[0] == 2:
        raise RuntimeError("no connection")
    return complete(system, prompt)


rt.engine.complete_fn = second_call_fails
rt.engine.tick(force_distill=True)
check("the AI fails at the second part: only that part waits", waiting() == 1 and files_in(asked[-1]) == ["TEP1", "TEP2", "TEP3"], waiting())
rt.engine.complete_fn = complete
rt.store.state = None
rt.store.reload_state()
distill()
check("...and is read after a restart", waiting() == 0 and files_in(asked[-1]) == ["TEP4"], asked[-1][-300:])
(DOCS / "hong.docx").write_bytes(b"not a document")
bad = [say("", "hong.docx"), say("", "tai-khoan.docx"), say("", "khong-tai-duoc.docx"), say("", "la.exe"), say("", "gia-1.docx")]
calls = len(asked)
distill(summary="")
check("documents that cannot be read take a turn too, and the ones after them are still read", files_in(asked[-1]) == ["TEP1"] and len(asked) == calls + 2, len(asked) - calls)
page = notes().replace("\\", "")
check("the owner is told which documents were not read, and why", "Chưa đọc được tệp hong.docx" in page and "Chưa đọc được tệp khong-tai-duoc.docx" in page
      and "Không đọc tệp tai-khoan.docx vì có nhắc tới mật khẩu" in page and "la.exe" not in page and "tệp gia-1.docx" not in page, page[-900:])
rt.engine._take_back(rt.store.config["groups"][KEY], rt.store.state["groups"][KEY], rt.engine._vault(VAULT), [bad[0]])
check("...recalled, that line goes with it", "hong.docx" not in notes() and "khong-tai-duoc.docx" in notes().replace("\\", ""))
# ---- a batch that was set aside with more documents than one call reads ----
for n in range(9, 41):
    docx(f"gia-{n}.docx", f"TEP{n}|")


def set_aside(names, tries=1, error="x"):
    """The documents and texts of one batch, set aside as after two bad answers. Returns the group's state."""
    for name in names:
        say("", name) if "." in name else say(name)
    group = rt.store.state["groups"][KEY]
    rt.engine._archive(rt.store.config["groups"][KEY], group, rt.engine._vault(VAULT), VAULT)
    group.update(failed_batches=[{"messages": group["pending_messages"], "error": error, "at": 0, "tries": tries}], pending_messages=[], retry_at=0, fail_count=0)
    rt.store.save_state()
    return group


def restart():
    rt.store.state = None
    rt.store.reload_state()
    return rt.store.state["groups"][KEY]


def parts(since):
    return [len(files_in(p)) for p in asked[since:]]


def tips(first, last):
    return [f"gia-{n}.docx" for n in range(first, last + 1)]


answer[0] = {"summary": "ok"}
for tries in (0, 1, 2):
    for many, want in ((1, [1]), (3, [3]), (4, [3, 1]), (5, [3, 2]), (8, [3, 3, 2]), (40, [3] * 13 + [1])):
        g = set_aside(tips(1, many), tries)
        calls = len(asked)
        distill()
        read = [t for p in asked[calls:] for t in files_in(p)]
        check(f"C1 {many} documents set aside after {tries} tries: one press reads them all, once", parts(calls) == want
              and read == [f"TEP{n}" for n in range(1, many + 1)] and not g["failed_batches"], (parts(calls), g["failed_batches"]))
        distill()
        check("C1 ...and nothing is left to send", len(asked) == calls + len(want))
g = set_aside(tips(1, 8), 1)
calls = len(asked)
rt.engine.tick()
check("C1 the round that comes by itself reads all parts too", parts(calls) == [3, 3, 2] and not g["failed_batches"], parts(calls))
g = set_aside(tips(1, 8), 2)
calls = len(asked)
rt.engine.tick()
check("C1 tried twice: only the owner's press asks again", parts(calls) == [] and len(g["failed_batches"]) == 1)
g["failed_batches"] = []

kept, told = [m for m in tips(1, 7)], ["Đầu lô", "Giữa lô", "Cuối lô"]
g = set_aside([told[0], *kept[:2], told[1], "la.exe", *kept[2:5], "gia-1.docx", *kept[5:], told[2]], 2)
calls = len(asked)
distill()
check("C1 texts, another kind of file and the same name twice: each message once, in order", parts(calls) == [3, 3, 2]
      and all(sum(p.count(f'"{t}"') for p in asked[calls:]) == 1 for t in told) and [t for p in asked[calls:] for t in files_in(p)].count("TEP1") == 2, parts(calls))
g = set_aside(tips(1, 8), 2)
switch(key=KEY, on=False)
calls = len(asked)
distill()
check("C1 reading is off: one call, no document", parts(calls) == [0] and not g["failed_batches"], parts(calls))
switch(key=KEY, on=True)

# The second call fails.
def fails_at(number, error, meanwhile=None):
    count = [0]

    def ask(system, prompt):
        count[0] += 1
        if meanwhile and count[0] == number:
            meanwhile()
        if error is not None and count[0] >= number:
            if isinstance(error, Exception):
                raise error
            asked.append(prompt)
            return error
        return complete(system, prompt)
    rt.engine.complete_fn = ask


g = set_aside(tips(1, 8), 2)
fails_at(2, RuntimeError("no connection"))
calls = len(asked)
rt.engine.tick(force_distill=True)
g = restart()
left = [len(f["messages"]) for f in g["failed_batches"]]
check("C1 no connection at the second part: the rest waits, not counted as tried", parts(calls) == [3] and left == [5]
      and [f["tries"] for f in g["failed_batches"]] == [0], g["failed_batches"])
rt.engine.tick()
check("C1 ...with the usual wait after an error", parts(calls) == [3])
rt.engine.complete_fn = complete
clock[0] = time.time() + 3600
rt.engine.tick()
check("C1 ...then by itself, only what was not read", parts(calls) == [3, 3, 2] and files_in(asked[calls + 1]) == ["TEP4", "TEP5", "TEP6"]
      and not g["failed_batches"], parts(calls))
clock[0] = time.time()
g = set_aside(tips(1, 8), 1)
fails_at(2, "not json at all")
calls = len(asked)
rt.engine.tick(force_distill=True)
g = restart()
check("C1 a bad answer at the second part: that part was tried, the third was not", [(len(f["messages"]), f["tries"]) for f in g["failed_batches"]] == [(3, 1), (2, 0)],
      [(len(f["messages"]), f["tries"]) for f in g["failed_batches"]])
for _ in range(5):
    rt.engine.tick()
check("C1 ...and nothing asks the AI again right away", parts(calls) == [3, 3], parts(calls))
rt.engine.complete_fn = complete
distill()
check("C1 ...one press reads both", sorted(t for p in asked[calls + 2:] for t in files_in(p)) == [f"TEP{n}" for n in range(4, 9)] and not g["failed_batches"])

# A part that always gets a bad answer does not stand in the way of the ones nobody tried.
g = set_aside(tips(1, 6), 2)
rt.engine.complete_fn = lambda system, prompt: "bad" if "TEP1" in files_in(prompt) else complete(system, prompt)
for _ in range(3):
    rt.engine.tick(force_distill=True)
check("C1 one part is always answered badly: the others are read", [len(f["messages"]) for f in g["failed_batches"]] == [3] and files_in(asked[-1]) == ["TEP4", "TEP5", "TEP6"],
      g["failed_batches"])
rt.engine.complete_fn = complete
distill()

# The owner changes something while the AI works on the first part.
for name, change, back, want, waits in (
        ("the group is turned off", lambda: rt.store.config["groups"][KEY].update(enabled=False), group, [3], 5),
        ("the group is saved again, turned off", lambda: rt.store.set_group_config("zalo_personal", "a", "g1", enabled=False, brain="Brain Default", name="Kho"), group, [3], 5),
        ("Group Brain is turned off", lambda: rt.store.config.update(enabled=False), lambda: (rt.store.config.update(enabled=True), rt.store.save_config()), [3], 5),
        ("reading files is turned off", lambda: switch(key=KEY, on=False), lambda: switch(key=KEY, on=True), [3, 0], 0)):
    g = set_aside(tips(1, 8), 1)
    fails_at(1, None, change)
    calls = len(asked)
    distill()
    left = [len(f["messages"]) for f in g["failed_batches"]]
    check(f"C1 {name} meanwhile: respected at once", parts(calls) == want and sum(left) == waits, (parts(calls), left))
    rt.store.save_config()
    back()
    rt.engine.complete_fn = complete
    distill()
    check("C1 ...and back on, the rest is read", not g["failed_batches"] and sum(parts(calls)) == (8 if waits else 3), parts(calls))
for forced, want in ((False, [3]), (True, [3, 3, 2])):
    g, paused = set_aside(tips(1, 8), 1), [""]
    ai_paused, rt.engine.ai_paused = rt.engine.ai_paused, lambda: paused[0]
    fails_at(1, None, lambda: paused.__setitem__(0, "plan"))
    calls = len(asked)
    rt.engine.tick(force_distill=forced)
    check(f"C1 the AI is paused meanwhile ({'pressed' if forced else 'by itself'})", parts(calls) == want, parts(calls))
    rt.engine.ai_paused, rt.engine.complete_fn = ai_paused, complete
    distill()
    check("C1 ...the rest is read later", not g["failed_batches"] and sum(parts(calls)) == 8, parts(calls))
g = set_aside(tips(1, 8), 1)
rows = [m["id"] for m in g["failed_batches"][0]["messages"]]
fails_at(1, None, lambda: conversations.ghi_su_kien({
    "channel": "zalo_personal", "account_id": "a", "account_name": "a", "external_chat_id": "g1", "chat_type": "group", "chat_title": "Kho",
    "external_message_id": "undo1", "sender_type": "system", "sender_id": "u1", "sender_name": "Lan", "text": "Tin nhắn đã được thu hồi",
    "message_type": "text", "created_at": time.time(), "metadata": {"zalo_event": "recall", "targets": [rows[4]]}}))
calls = len(asked)
distill()
seen = [t for p in asked[calls:] for t in files_in(p)]
check("C1 a document recalled meanwhile is not read, the others are, in the same press", "TEP5" not in seen and len(seen) == 7 and not g["failed_batches"], seen)
rt.engine.complete_fn = complete
check("C1 no text of a document in the state", "TEP" not in json.dumps(rt.store.state, ensure_ascii=False))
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
check("nothing was ever written into the group", [r["external_message_id"] for r in rows if r["sender_type"] not in ("customer", "system")] == ["bot1"])

# Codex on 8efacba: a notice the bell did not take was marked as told.
group_state = rt.store.state["groups"][KEY]
for how, due, words in (("error", "2027-01-10", "Quá hạn"), ("refused", "2027-01-20", "Quá hạn"), ("slow", "2027-01-30", "Quá hạn"),
                        ("error", "2027-02-12", "Ngày mai")):
    day = datetime.datetime.fromisoformat(due + "T09:00:00+07:00").timestamp() + (86400 if words == "Quá hạn" else -86400)
    task = {"id": "v-" + due.replace("-", "") + "00", "text": f"Nộp {how} {due}", "owner": "", "due": "x", "due_date": due, "done": False, "at": 1}
    with work.open("a", encoding="utf-8") as f:
        f.write(f"- [ ] {task['text']} ^{task['id']}\n")
    group_state["tasks"], clock[0], trouble[0] = [task], day, how
    bell.clear()
    calls = len(rung)
    rt.engine.tick()
    check(f"the bell fails ({how}, {words}): not told, and not tried again every round", not task.get("told") and rt.engine.tick()["ok"] and len(bell) == (how == "slow"), bell)
    trouble[0] = ""
    rt.store.save_state()
    rt.store.state = None
    rt.store.reload_state()
    group_state = rt.store.state["groups"][KEY]
    clock[0] += 3600
    rt.engine.tick()
    clock[0] += 3600
    rt.engine.tick()
    check(f"...the bell works again after a restart: told once the same day ({how}, {words})", len(bell) == 1 and f"{words}: Nộp {how}" in bell[0]
          and group_state["tasks"][0]["told"], bell)
loop.call_soon_threadsafe(loop.stop)
print("\n" + (f"{len(fails)} FAILED" if fails else "all passed"))
raise SystemExit(1 if fails else 0)
