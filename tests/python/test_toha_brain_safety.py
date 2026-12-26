"""Group Brain: secrets split over two messages, recalled messages, AI answers that mean nothing, private chats.

Found by an independent test of 1.0.1 (2026-12-26). Everything goes through the real inbox database and the plugin's own
routes; only the AI is a fake that keeps what it was asked.

    python tests/run.py toha_brain_safety
"""
from _paths import ROOT  # noqa: E402,F401
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="toha-brain-safety-"))
os.environ["TOHA_STATE_DIR"] = str(_TMP / "state")
os.environ["BRAINS_DIR"] = str(_TMP / "brains")
VAULT = _TMP / "brains" / "Brain Default"
VAULT.mkdir(parents=True)

import conversations  # noqa: E402
import localefmt  # noqa: E402
import plugins_host  # noqa: E402
import zalo_personal_channel as zalo  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{str(extra)[:300]}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


localefmt.dat_ngon_ngu_yeu_cau("vi")
plugins_host.ensure_shared_loaded()
import tb_engine  # noqa: E402
import tb_runtime  # noqa: E402

rt = tb_runtime.shared()
rt.stop()
clock = [time.time()]
rt.engine.clock = lambda: clock[0]
lp, status_route = plugins_host.tim_http("toha-brain", "api/status", "GET")
save = plugins_host.tim_http("toha-brain", "api/group", "POST")[1]["handler"]
_seq = [0]
asked = []
answer = ['{"summary":""}']


def ai(system, prompt):
    asked.append(prompt)
    out = answer[0]
    if callable(out):
        out = out(prompt)
    if isinstance(out, Exception):
        raise out
    return out


rt.engine.complete_fn = ai


class Req:
    def __init__(self, body):
        self.body = body

    async def json(self):
        return self.body


def say(chat, text, who="u1", kind="group", account="a", **more):
    _seq[0] += 1
    ev = {"channel": "telegram", "account_id": account, "account_name": "x", "external_chat_id": chat, "chat_type": kind,
          "chat_title": "T" + chat, "external_message_id": f"m{_seq[0]}", "sender_type": "customer", "sender_id": who,
          "sender_name": "N" + who, "message_type": "text", "text": text, "created_at": clock[0] - 3000 + _seq[0], **more}
    conversations.ghi_su_kien(ev)
    return ev["external_message_id"]


def recall(chat, *ids):
    say(chat, "Tin nhắn đã được thu hồi", sender_type="system", metadata={"zalo_event": "recall", "targets": list(ids)})


def turn(chat, on=True, account="a"):
    return asyncio.run(save(Req({"channel": "telegram", "account_id": account, "chat_id": chat, "enabled": on,
                                 "brain": "Brain Default", "name": "T" + chat}), lp.ctx))


def state(chat):
    return rt.store.state["groups"][f"telegram:a:{chat}"]


def status(chat):
    rows = status_route["handler"](None, lp.ctx)["groups"]
    return next((g for g in rows if g["chat_id"] == chat), None)


def where(word):
    """Every place the app itself keeps `word`: notes (names too), the plugin's state, the inbox."""
    out = [p.relative_to(VAULT).as_posix() for p in VAULT.rglob("*.md") if word in p.read_text(encoding="utf-8") or word in p.name]
    if word in rt.store.state_path.read_text(encoding="utf-8"):
        out.append("state.json")
    return sorted(out) + (["inbox"] if conversations.tim_tin(word) else [])


def new_group(chat):
    say(chat, "chào cả nhà")
    turn(chat)


def tick(force=True):
    start = len(asked)
    res = rt.engine.tick(force_distill=force)
    return res, "\n".join(asked[start:])


# ---- 1. a secret named in one message and sent in the next ----
new_group("-1")
PAIRS = (("mật khẩu", "QAsplit789"), ("OTP", "476128"), ("password", "QApass4"), ("token", "QAtoken5"),
         ("verification code", "241096"), ("mã OTP", "573914"), ("mật khẩu wifi đây nhé", "QAwifi#66"),
         ("mã otp của em", "là 662 913 nhé"), ("pass", "hoahongdo"))
for label, value in PAIRS:
    say("-1", label)
    say("-1", value)
say("-1", "cho em xin mật khẩu wifi với ạ")
say("-1", "QAanswer77", who="u2")
SINGLE = ("access_token=QAkey6", "access_token=ABCDEFghijklMNOPqrstUVWX1234", "client_secret: QAkey8", "DB_PASSWORD=QAkey9",
          "refreshToken: QAkey10", '{"token": "QAkey11"}', "secret_key=QAkey12", "OTP\n918273", "Authorization: Bearer QAbearer1234567890",
          "postgres://kho:QAdbpass@db.example.com/kho")
for text in SINGLE:
    say("-1", text)
_, prompt = tick()
values = [v for _l, v in PAIRS] + ["662 913", "QAanswer77", "918273", "QAbearer1234567890", "QAdbpass", "ABCDEFghijkl"] + [f"QAkey{n}" for n in range(6, 13)]
for value in values:
    kept = [w for w in where(value) if w != "inbox"]      # the owner's own inbox keeps what was really said
    check(f"1. neither the AI nor the notes get {value!r}", value not in prompt and not kept, kept)

# the label and the value in two rounds, with a restart in between
new_group("-11")
say("-11", "OTP")
tick(force=False)
rt.store.reload_state()
say("-11", "771155")
_, prompt = tick()
check("1. a restart between the two messages changes nothing", "771155" not in prompt and where("771155") == ["inbox"], where("771155"))
say("-11", "ok", who="u3", metadata={"replyTo": {"text": "771155"}})
_, prompt = tick()
check("1. nor does somebody quoting the code", "771155" not in prompt and where("771155") == ["inbox"], where("771155"))

# what must stay readable
new_group("-12")
say("-12", "OTP")
say("-12", "336699", who="u2")                 # somebody else, not asked for anything
say("-12", "Mã đơn 476199")
say("-12", "đổi mật khẩu trước ngày 25/12 nhé")
for text in ("750k", "9h30", "Hẹn 15 giờ", "Chốt 336700 cái"):
    say("-12", text)
say("-12", "pass")
say("-12", "https://hop.example.com/j/123456")
new_group("-13")
say("-13", "448822")                           # another group, same sender as the label in -12
say("-12", "OTP")
clock[0] += 3600
say("-12", "553311")                           # an hour later
_, prompt = tick()
for text in ("336699", "https://hop.example.com/j/123456", "Mã đơn 476199", "750k", "9h30", "Hẹn 15 giờ", "336700", "448822", "553311"):
    check(f"1. left alone: {text}", text in prompt)

# ---- 2. a recalled message leaves everything made from it ----


def fact(word, src):
    return {"summary": f"Nói về {word}", "decisions": [{"text": f"Chốt {word}", "source": src}],
            "tasks": [{"text": f"Làm {word}", "owner": "Lan", "source": src}],
            "knowledge": [{"topic": f"Giá {word}", "text": f"{word} là 5 triệu", "source": src}],
            "customers": [{"name": f"Khách {word}", "text": f"hỏi {word}", "source": src}],
            "questions": [{"text": f"{word} khi nào?", "source": src}]}


def both(prompt):
    out = fact("QARECALL", [2])
    for key, rows in fact("QAKEEP", [3]).items():
        if key != "summary":
            out[key] = out[key] + rows
    out["decisions"].append({"text": "Cả bốn QARECALL", "source": [3, 4, 5, 2]})
    return json.dumps(out, ensure_ascii=False)


new_group("-2")
m1 = say("-2", "QARECALL giá sỉ 5 triệu")
m2 = say("-2", "QAKEEP họp thứ hai")
say("-2", "ừ")
say("-2", "được")
quoter = say("-2", "đồng ý nhé", who="u2", metadata={"replyTo": {"text": "QARECALL giá sỉ 5 triệu", "msgId": m1}})
answer[0] = both
tick()
before = where("QARECALL")
check("2. before: it is in every kind of note", len(before) >= 10 and "inbox" in before, before)
page = VAULT / "01_Nhóm chat" / "T-2.md"
page.write_text(page.read_text(encoding="utf-8").replace("%% toha:newest %%", "QA_MANUAL ghi tay\n\n%% toha:newest %%", 1), encoding="utf-8")
tasks = VAULT / "03_Công việc" / "Việc cần làm.md"
tasks.write_text(tasks.read_text(encoding="utf-8").replace("- [ ] Làm QAKEEP", "- [x] Làm QAKEEP") + "- [ ] QA_MANUAL việc tự ghi\n", encoding="utf-8")
HOME = "00_Trang chủ nhóm.md"       # it lists open tasks only, and that task was just ticked
kept_before = [w for w in where("QAKEEP") if w != HOME]
rt.store.set_group_config("telegram", "a", "-3", enabled=True, brain="Brain Default", name="T-3")
answer[0] = '{"summary":""}'
say("-3", "QAOTHER nhóm khác", external_message_id=m1)      # Telegram numbers messages per chat: the same id is normal
answer[0] = json.dumps({"summary": "QAOTHER", "decisions": [{"text": "QAOTHER chốt", "source": [1]}]})
tick()
other_before = where("QAOTHER")
recall("-2", m1)
calls = len(asked)
tick(force=False)
check("2. after: the word is nowhere the app keeps things", where("QARECALL") == [], where("QARECALL"))
check("2. no AI call is spent on it", len(asked) == calls)
check("2. notes from the other messages stay", where("QAKEEP") == kept_before, (where("QAKEEP"), kept_before))
check("2. what the owner wrote stays", where("QA_MANUAL") == ["01_Nhóm chat/T-2.md", "03_Công việc/Việc cần làm.md"], where("QA_MANUAL"))
check("2. a task ticked by hand stays ticked", "- [x] Làm QAKEEP" in tasks.read_text(encoding="utf-8"))
check("2. another group with the same message number is untouched", where("QAOTHER") == other_before, where("QAOTHER"))
check("2. the note says a summary was taken out", "đã gỡ tóm tắt" in page.read_text(encoding="utf-8"))
snapshot = {p: p.read_text(encoding="utf-8") for p in VAULT.rglob("*.md") if p.name != "00_Trang chủ nhóm.md"}
recall("-2", m1)
tick(force=False)
check("2. the same recall twice changes nothing more",
      snapshot == {p: p.read_text(encoding="utf-8") for p in VAULT.rglob("*.md") if p.name != "00_Trang chủ nhóm.md"})

answer[0] = '{"summary":""}'
new_group("-4")
early = say("-4", "QAEARLY bí mật của tôi")
say("-4", "ừ", who="u2", metadata={"replyTo": {"text": "QAEARLY bí mật của tôi"}})       # a quote without an id
recall("-4", early)
_, prompt = tick()
check("2. recalled before the AI ran: not sent, not even as somebody's quote",
      "QAEARLY" not in prompt and where("QAEARLY") == [], where("QAEARLY"))
say("-4", "xem lại", who="u2", metadata={"replyTo": {"text": "QAEARLY bí mật của tôi", "msgId": early}})
_, prompt = tick()
check("2. a late quote of it is empty too", "QAEARLY" not in prompt and [w for w in where("QAEARLY") if w != "inbox"] == [], where("QAEARLY"))

new_group("-5")
flight = say("-5", "QAFLIGHT giá")
say("-5", "QASTAY lịch họp")


def during(prompt):
    recall("-5", flight)
    return json.dumps({"summary": "QAFLIGHT và QASTAY", "decisions": [{"text": "QAFLIGHT", "source": [2]}, {"text": "QASTAY chốt", "source": [3]}]})


answer[0] = during
tick()
check("2. recalled while the AI was working: the late answer does not bring it back", where("QAFLIGHT") == [], where("QAFLIGHT"))
check("2. ...and the rest of that answer is kept", any(w.startswith("04_") for w in where("QASTAY")), where("QASTAY"))

# saved but not yet written when the app stopped, then recalled before it starts again
new_group("-6")
crash = say("-6", "QACRASH giá")
answer[0] = json.dumps({"summary": "QACRASH", "tasks": [{"text": "QACRASH", "source": [2]}]})
real_apply = tb_engine.GroupBrainVault.apply_batch


def stop_here(*a, **k):
    raise RuntimeError("power cut")


tb_engine.GroupBrainVault.apply_batch = stop_here
tick()
tb_engine.GroupBrainVault.apply_batch = real_apply
check("2. (the answer is waiting on disk)", "state.json" in where("QACRASH"))
rt.store.reload_state()
recall("-6", crash)
tick(force=False)
check("2. recalled between a crash and the next start: never written", where("QACRASH") == [], where("QACRASH"))

# "deleted for me" is not a recall
new_group("-7")
local = say("-7", "QALOCAL vẫn còn")
say("-7", "Tin nhắn đã được xóa ở phía bạn", sender_type="system", metadata={"zalo_event": "delete_local", "targets": [local]})
_, prompt = tick()
check("2. a message deleted on one phone only stays", "QALOCAL" in prompt and "inbox" in where("QALOCAL"))

# notes written by 1.0.1: the message was taken back, what the AI made of it was left behind
new_group("-8")
old = say("-8", "QAOLD giá")
answer[0] = json.dumps({"summary": "QAOLD", "decisions": [{"text": "QAOLD chốt", "source": [2]}]})
tick()
raw = next((VAULT / "90_Tin gốc" / "T-8").glob("*.md"))
raw.write_text(raw.read_text(encoding="utf-8").replace("QAOLD giá", "[đã thu hồi]"), encoding="utf-8")
for key in ("recall_swept", "batches", "quotes", "recalled"):
    state("-8").pop(key, None)
rt.store.save_state()
tick(force=False)
check("2. the first round after an update cleans what 1.0.1 left", [w for w in where("QAOLD") if w != "inbox"] == [], where("QAOLD"))

# the brain's git history takes the removal, deleted files included
if subprocess.run(["git", "--version"], capture_output=True).returncode == 0:
    for args in (["init", "-q"], ["config", "user.email", "t@t.invalid"], ["config", "user.name", "t"], ["add", "-A"], ["commit", "-qm", "x"]):
        subprocess.run(["git", *args], cwd=VAULT, capture_output=True)
    new_group("-9")
    g9 = say("-9", "QAGIT giá")
    answer[0] = json.dumps(fact("QAGIT", [2]))
    tick()
    recall("-9", g9)
    tick(force=False)
    left = subprocess.run(["git", "status", "--porcelain"], cwd=VAULT, capture_output=True, text=True).stdout.replace("?? .toha-learn.lock", "")
    check("2. a git brain is left with nothing uncommitted", left.strip() == "" and where("QAGIT") == [], left)

# ---- 3. an AI answer that means nothing is not a success, and no message is lost ----
JUNK = ("{}", '{"wrong":1}', '{"tasks":"abc"}', '{"error":"rate limited"}', '{"summary":["x"]}', '{"tasks":["abc"]}', "", "không phải json",
        "Quota exceeded. Please try again later.", '{"summary":')
for i, junk in enumerate(JUNK):
    chat = f"-3{i}"
    new_group(chat)
    say(chat, f"QAJUNK{i} việc quan trọng")
    answer[0] = junk
    start, done = len(asked), 0
    for _ in range(9):
        clock[0] += 5 * 3600 / 9
        done += rt.engine.tick()["results"][f"telegram:a:{chat}"]["distilled"]
    row = status(chat)
    check(f"3. {junk!r}: nothing counted as done, few calls, and the page still shows the messages",
          done == 0 and len(asked) - start <= 6 and row["pending"] + row.get("failed", 0) == 2
          and (row["last_error"] or row.get("failed_error")), (done, len(asked) - start, row))
    say(chat, f"QANEXT{i}")
    answer[0] = lambda p: json.dumps({"summary": "xong", "tasks": [{"text": "Việc " + ("JUNK" if "QAJUNK" in p else "NEXT"), "source": [1]}]})
    rt.store.reload_state()        # a restart keeps them too
    tick()
    tick()
    row = status(chat)
    sent = "\n".join(asked[start:])
    check(f"3. {junk!r}: once the AI answers again, everything is distilled once",
          row["pending"] == 0 and row.get("failed", 0) == 0 and f"QANEXT{i}" in sent
          and tasks.read_text(encoding="utf-8").count(f"T-3{i}|T-3{i}]]") in (1, 2), row)
    turn(chat, on=False)

for text, name in (('{"summary":"","decisions":[]}', "small talk"), ('{"tom_tat":"Chốt giá"}', "the older Vietnamese keys"),
                   ('```json\n{"summary":"ok"}\n```', "a fenced answer")):
    new_group("-40" + str(len(name)))
    answer[0] = text
    tick()
    row = status("-40" + str(len(name)))
    check(f"3. {name} is a finished batch", row["pending"] == 0 and row.get("failed", 0) == 0 and not row["last_error"], row)

# a batch set aside comes back by itself once, six hours later, without anyone pressing anything
new_group("-50")
answer[0] = "không phải json"
for _ in range(9):
    clock[0] += 1700
    rt.engine.tick()
check("3. (set aside)", status("-50").get("failed") == 1, status("-50"))
answer[0] = '{"summary":"Đã tóm tắt lại"}'
clock[0] += 7 * 3600
rt.engine.tick()
check("3. a set-aside batch is tried again by itself later", status("-50").get("failed") == 0, status("-50"))

# ---- 4. a private chat is never archived, whatever the settings file says ----
answer[0] = '{"summary":""}'
say("55", "QAPRIVATE riêng tư", kind="private")
check("4. a private chat is not offered", status("55") is None)
res = turn("55")
check("4. ...and cannot be turned on through the API", res["ok"] is False and res["error"], res)
check("4. a chat of another account neither", turn("-1", account="khac")["ok"] is False)
rt.store.set_group_config("telegram", "a", "55", enabled=True, brain="Brain Default", name="T55")
rt.store.ensure_group_state(rt.store.config["groups"]["telegram:a:55"])["pending_messages"] = [
    {"id": "x", "row_id": 0, "sender": "N", "text": "QAPRIVATE chờ sẵn", "ts": clock[0] - 9999, "quote": ""}]
res, prompt = tick()
check("4. one already on in an old settings file is not read", "QAPRIVATE" not in prompt
      and not [w for w in where("QAPRIVATE") if w.endswith(".md")], where("QAPRIVATE"))
check("4. ...the page says why", "nhóm" in status("55")["last_error"], status("55"))
check("4. ...and it can be turned off", turn("55", on=False)["ok"] is True)
check("4. real groups still turn on", turn("-1")["ok"] is True)

# ---- 5. the real Zalo route into the inbox ----
zalo.saved_groups = lambda conn_id: None
feed = {"threadId": "g1", "threadType": "group", "senderId": "u1", "senderName": "Lan", "type": "text", "timestamp": int(clock[0] * 1000)}
acc = {"id": "z1", "label": "Zalo phụ"}
zalo._ghi_lo(acc, [dict(feed, id="701", text="QAZALO địa chỉ nhà"), dict(feed, id="702", text="ừ", replyTo={"text": "QAZALO địa chỉ nhà", "senderName": "Lan"})], {})
rt.store.set_group_config("zalo_personal", "z1", "g1", enabled=True, brain="Brain Default", name="Nhóm Zalo")
answer[0] = json.dumps({"summary": "QAZALO", "customers": [{"name": "Lan", "text": "QAZALO", "source": [1]}]})
tick()
zalo._ghi_lo(acc, [dict(feed, id="703", type="chat.undo", text=None, targetMsgId="701")], {})
tick(force=False)
check("5. a recall on Zalo clears the notes, the quote and the inbox", where("QAZALO") == [], where("QAZALO"))

if fails:
    print(f"FAILED ({len(fails)}): {fails}")
    sys.exit(1)
print("All toha-brain safety tests passed.")
