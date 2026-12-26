"""Group Brain: the eight faults found by the review of 1.0.2 (2026-12-26), one section each.

Messages go through the real inbox database and the app's own worker; only the AI is a fake.

    python tests/run.py toha_brain_fixes
"""
from _paths import ROOT  # noqa: E402,F401
import json
import os
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="toha-brain-fixes-"))
os.environ["TOHA_STATE_DIR"] = str(_TMP / "state")
os.environ["BRAINS_DIR"] = str(_TMP / "brains")
VAULT, OTHER = _TMP / "brains" / "Brain Default", _TMP / "brains" / "Brain Hai"
VAULT.mkdir(parents=True)
OTHER.mkdir()

import bot_paths  # noqa: E402
import chatbot_doc_tools  # noqa: E402
import chatbot_grounding  # noqa: E402
import chatbot_runtime  # noqa: E402
import conversations  # noqa: E402
import localefmt  # noqa: E402
import plugins_host  # noqa: E402
import telegram_bot  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{str(extra)[:300]}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


localefmt.dat_ngon_ngu_yeu_cau("vi")
plugins_host.ensure_shared_loaded()
import tb_runtime  # noqa: E402
import tb_store  # noqa: E402
import tb_text  # noqa: E402
import tb_vault  # noqa: E402

rt = tb_runtime.shared()
rt.stop()
asked, answer, _seq = [], ['{"summary":""}'], [0]


def ai(_system, prompt):
    asked.append(prompt)
    return answer[0](prompt) if callable(answer[0]) else answer[0]


rt.engine.complete_fn = ai


def say(chat, text, who="u1", **more):
    _seq[0] += 1
    ev = {"channel": "telegram", "account_id": "a", "account_name": "x", "external_chat_id": chat, "chat_type": "group",
          "chat_title": "T" + chat, "external_message_id": f"m{_seq[0]}", "sender_type": "customer", "sender_id": who,
          "sender_name": "N" + who, "text": text, "created_at": time.time() - 3000 + _seq[0], **more}
    conversations.ghi_su_kien(ev)
    return ev["external_message_id"]


def on(chat, brain="Brain Default", name=""):
    rt.store.set_group_config("telegram", "a", chat, enabled=True, brain=brain, name=name or "T" + chat)


def tick():
    start = len(asked)
    rt.engine.tick(force_distill=True)
    return "\n".join(asked[start:])


def notes(root=VAULT):
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(root.rglob("*.md")))


def said(**facts):
    return json.dumps({"summary": "Tóm tắt", **facts}, ensure_ascii=False)


# ---- 1. a bot that answers customers never sees the notes of internal groups ----
listed = {unicodedata.normalize("NFC", d).casefold() for lang in tb_vault.LABELS.values() for d in lang["dirs"].values()}
check("1. the server closes exactly what the plugin writes", listed == set(chatbot_grounding.GROUP_BRAIN_TOP),
      listed ^ set(chatbot_grounding.GROUP_BRAIN_TOP))
(VAULT / "bang-gia.md").write_text("# Bảng giá\n\nMáy lọc nước giá bán 5 triệu.\n", encoding="utf-8")
(VAULT / "san-pham").mkdir()
(VAULT / "san-pham" / "05_Kiến thức.md").write_text("# Sản phẩm\n\nMáy lọc nước có ba lõi.\n", encoding="utf-8")
say("-1", "Giá vốn máy lọc nước là 2 triệu, đừng nói khách")
on("-1", name="Ban giám đốc")
answer[0] = said(decisions=[{"text": "Giá vốn máy lọc nước là 2 triệu", "source": [1]}],
                 tasks=[{"text": "Giữ kín giá vốn máy lọc nước", "source": [1]}],
                 knowledge=[{"topic": "Giá vốn", "text": "Máy lọc nước vốn 2 triệu", "source": [1]}],
                 customers=[{"name": "Khách Alpha", "text": "đang nợ 90 triệu", "source": [1]}])
tick()
written = [p for p in VAULT.rglob("*.md") if "2 triệu" in p.read_text(encoding="utf-8")]
check("1. (the notes are there)", len(written) >= 4, written)
OPEN = ["bang-gia.md", "san-pham/05_Kiến thức.md"]
for name, docs in (("search before the turn", chatbot_grounding.ds_tai_lieu(VAULT, "khach")),
                   ("document tools", chatbot_doc_tools.allowed_docs(VAULT, "khach")),
                   ("named in the Agent's own list", chatbot_grounding.ds_tai_lieu(
                       VAULT, "khach", files=[p.relative_to(VAULT).as_posix() for p in VAULT.rglob("*.md")]))):
    check(f"1. {name}: only the shop's documents", sorted(docs) == OPEN, docs)
found = chatbot_grounding.thu_thap(VAULT, "giá vốn máy lọc nước bao nhiêu")
check("1. what reaches the bot's prompt has the shop's price, not the cost price",
      "5 triệu" in found["khoi"] and "2 triệu" not in found["khoi"], found)
for p in VAULT.rglob("*.md"):
    rel = p.relative_to(VAULT).as_posix()
    check(f"1. file tools: {rel}", bot_paths.closed(p, VAULT, "khach") == (rel not in OPEN))
check("1. nor may such a bot write there", bot_paths.write_closed_rel("03_Công việc/moi.md", "khach"))
for spelled in (unicodedata.normalize("NFD", "90_Tin gốc") + "/x.md", "90_TIN GỐC/x.md", "01_nhóm chat./x.md", "04_Decisions/x.md"):
    check(f"1. however the folder is spelled: {spelled!r}", bot_paths.closed_rel(spelled, "khach"))
nfd = _TMP / "nfd"
(nfd / unicodedata.normalize("NFD", "04_Quyết định")).mkdir(parents=True)
(nfd / unicodedata.normalize("NFD", "04_Quyết định") / "x.md").write_text("# x\n\ngiá vốn\n", encoding="utf-8")
check("1. a synced folder with split accents is closed to the search too", chatbot_grounding.ds_tai_lieu(nfd) == [])

# ---- 2. ordinary words are not secrets ----
for text in ("mk là Lan bên kho, chị cần gì nhắn em", "mk chuyển khoản 1500000 rồi nhé", "mk lấy mã SP12345 nhé",
             "mk báo giá: 250k/thùng, giao trong tuần", "Mình pass lại máy pha cà phê giá: 3 triệu 5", "gửi mk 1550000 nhé",
             "pass đơn này cho bạn Hoa là hợp lý nhất", "Đơn DH-20260112 đã pass kiểm tra chất lượng 12000000",
             "1500000 là mk trả rồi nhé", "Quy trình đổi mật khẩu là vào Cài đặt rồi bấm Đổi", "Token là đồng tiền ảo của dự án",
             "khách hỏi API key là chi phí bao nhiêu", "secret: khách VIP không thích giao buổi sáng", "mk check hàng rồi",
             "Đơn 482910, otp gửi sau", "quên mật khẩu facebook"):
    check(f"2. left alone: {text}", tb_text.redact(text) == text, tb_text.redact(text))
for ask, reply in (("cho mk hỏi giá máy A", "2550000"), ("cho mk xin mã sản phẩm", "SP12345"), ("mk cần báo giá", "BG2024-15"),
                   ("báo giá cho mk nhé", "2550000"), ("cho mk xin sdt kho", "0912000111"), ("ai pass đơn này chưa, gửi em mã", "DH778899")):
    waiting = {}
    tb_text.hide_follow_up(waiting, "a", ask, 1000)
    check(f"2. the answer to {ask!r} stays", tb_text.hide_follow_up(waiting, "b", reply, 1020) == reply)
for quote in ("2500000", "SP12345", "0912000111", "20260112"):
    check(f"2. a quoted {quote} stays", not tb_text.looks_like_secret(quote))

# ---- 8. secrets that used to slip through, and those that must stay hidden ----
for secret, text in (("hoahong", "password hoahong"), ("hoahong", "tk admin / mk hoahong"), ("hoahongdo", "stk 0123456789 mk hoahongdo"),
                     ("hoahong99", "pas: hoahong99"), ("hoahong99", "p@ss: hoahong99"), ("abc123", "m.k: abc123"),
                     ("476128", "476128 nhé, mã otp đó"), ("476128", "mã giao dịch xác thực: 476128"),
                     ("abc123", "mk báo lại pass wifi: abc123"), ("Kho@88", "mk gửi mật khẩu kho: Kho@88"),
                     ("123456", "MK 123456"), ("hoahong99", "mk là hoahong99"), ("hoahongdo", "pass là hoahongdo"),
                     ("con mèo", "mật khẩu là con mèo nhà tôi"), ("vaobep12", "mật khẩu là vaobep12"), ("482910", "482910 là mk nhé"),
                     ("banana", "client_secret=banana"), ("abc12345", "gửi mk abc12345")):
    check(f"8. hidden: {text}", secret not in tb_text.redact(text), tb_text.redact(text))
for ask, reply in (("cho em xin mk", "hoahong99"), ("gửi em pass wifi với", "Kho#8842"), ("mk wifi là gì", "abc12345"), ("mk", "hoahongdo")):
    waiting = {}
    tb_text.hide_follow_up(waiting, "a", ask, 1000)
    who = "a" if ask == "mk" else "b"
    check(f"8. the answer to {ask!r} is hidden", tb_text.hide_follow_up(waiting, who, reply, 1020) != reply)

# ---- 3. a job that comes back every week is noted every week ----
WEEKLY = {"text": "Gửi báo cáo tuần", "owner": "An", "source": [1]}
TASKS = VAULT / "03_Công việc" / "Việc cần làm.md"


def weekly():
    return [ln[:5] for ln in TASKS.read_text(encoding="utf-8").splitlines() if "Gửi báo cáo tuần" in ln]


say("-3", "An gửi báo cáo tuần nhé")
on("-3")
answer[0] = said(tasks=[WEEKLY])
tick()
say("-3", "An nhớ báo cáo tuần")
tick()
check("3. said again while it is open: one line", weekly() == ["- [ ]"], weekly())
task_id = rt.store.state["groups"]["telegram:a:-3"]["tasks"][0]["id"]
say("-3", "xong báo cáo rồi")
answer[0] = said(tasks=[WEEKLY], done_tasks=[{"id": task_id, "source": [1]}])
real_apply = tb_vault.GroupBrainVault.apply_batch


def then_power_cut(self, *args):
    real_apply(self, *args)
    raise RuntimeError("power cut")


tb_vault.GroupBrainVault.apply_batch = then_power_cut
tick()                                           # written, but the app stops before it notes that down
tb_vault.GroupBrainVault.apply_batch = real_apply
check("3. done in the chat: ticked", weekly() == ["- [x]"], weekly())
tick()
check("3. ...and writing the same answer again after a crash does not open it anew", weekly() == ["- [x]"], weekly())
answer[0] = said(tasks=[WEEKLY])
say("-3", "An gửi báo cáo tuần này nhé")
tick()
check("3. next week it is a new open line", weekly() == ["- [x]", "- [ ]"], weekly())
TASKS.write_text(TASKS.read_text(encoding="utf-8").replace("- [ ] Gửi báo cáo tuần", "- [x] Gửi báo cáo tuần"), encoding="utf-8")
say("-3", "An gửi báo cáo tuần sau nhé")
tick()
check("3. ticked by hand in Obsidian counts as done too", weekly() == ["- [x]", "- [x]", "- [ ]"], weekly())
TASKS.write_text("".join(ln for ln in TASKS.read_text(encoding="utf-8").splitlines(True) if "- [ ] Gửi báo cáo tuần" not in ln), encoding="utf-8")
say("-3", "nhắc báo cáo tuần")
tick()
check("3. a line the owner deleted stays deleted", weekly() == ["- [x]", "- [x]"], weekly())

# ---- 6. the home page names only the groups of its own brain ----
say("-6", "chào cả nhà")
on("-6", brain="Brain Hai", name="Lương thưởng")
answer[0] = '{"summary":""}'
tick()
say("-3", "thêm một tin")
tick()
home, home2 = ((r / "00_Trang chủ nhóm.md").read_text(encoding="utf-8") for r in (VAULT, OTHER))
check("6. each brain lists its own", "Ban giám đốc" in home and "Lương thưởng" in home2, home2)
check("6. ...and not the other's", "Lương thưởng" not in home and "Ban giám đốc" not in home2 and "T-3" not in home2, home2)
try:
    tb_vault.GroupBrainVault(VAULT).write_text("../ngoai.md", "x")
    check("6. nothing is written outside a brain", False)
except ValueError:
    check("6. nothing is written outside a brain", not (_TMP / "brains" / "ngoai.md").exists())

# ---- 7. a message edited in the chat, from Telegram's own update to the notes ----
BOT = telegram_bot.TelegramBot.__new__(telegram_bot.TelegramBot)
BOT.bot_username, BOT.bot_id = "tohabot", 1


def telegram(mid, text, edited=False):
    msg = {"message_id": mid, "text": text, "chat": {"id": -7, "type": "supergroup", "title": "Kinh doanh"},
           "from": {"id": 5, "first_name": "Lan"}, "date": 1, **({"edit_date": 2} if edited else {})}
    meta = {**BOT._build_meta(msg), "platform": "telegram"}
    return chatbot_runtime.record_customer_message({"id": "bot7", "name": "Bot"}, meta, text)


first = telegram(70, "Giá sỉ 5 triệu")
telegram(71, "Họp thứ hai")
row = conversations._conn().execute(
    "SELECT a.channel, a.external_account_id FROM conversations c JOIN channel_accounts a ON a.id=c.channel_account_id"
    " WHERE c.external_chat_id='-7'").fetchone()
rt.store.set_group_config(row[0], row[1], "-7", enabled=True, brain="Brain Default", name="Kinh doanh")


def reader(prompt):
    price = "7 triệu" if "7 triệu" in prompt else "5 triệu"
    out = {"decisions": [{"text": f"Chốt giá sỉ {price}", "source": [1]}]}
    if "Họp thứ hai" in prompt:
        out["knowledge"] = [{"topic": "Lịch", "text": "Họp thứ hai", "source": [2]}]
    return said(**out)


answer[0] = reader
tick()
check("7. before: the old price is noted", "Giá sỉ 5 triệu" in notes() and "Chốt giá sỉ 5 triệu" in notes())
again = telegram(70, "Giá sỉ 7 triệu", edited=True)
check("7. the inbox keeps one message, with the new words", again["trung"] and again["message_id"] == first["message_id"]
      and [r["text"] for r in conversations.messages_after(row[0], row[1], "-7", 0)] == ["Giá sỉ 7 triệu", "Họp thứ hai"])
tick()
check("7. after: the new price everywhere, the old one nowhere", "[đã sửa] Giá sỉ 7 triệu" in notes() and "Chốt giá sỉ 7 triệu" in notes()
      and "sỉ 5 triệu" not in notes(), [ln for ln in notes().splitlines() if "sỉ" in ln])
check("7. notes from the other messages stay", "| Họp thứ hai |" in notes())
calls = len(asked)
tick()
check("7. one edit costs one AI call", len(asked) == calls)
telegram(70, "Giá sỉ 7 triệu", edited=True)
tick()
check("7. an edit that changes no words costs none", len(asked) == calls)
code = telegram(72, "OTP") and telegram(73, "476128")
tick()
telegram(73, "476129", edited=True)
tick()
check("7. a code sent wrong and corrected is still hidden", code["ok"] and "476129" not in notes() and not any("476129" in p for p in asked)
      and "476129" not in rt.store.state_path.read_text(encoding="utf-8"))
telegram(74, "Giao 20 thùng")
rt.engine.tick()
telegram(74, "Giao 30 thùng", edited=True)
prompt = tick()
check("7. edited while it waits for the AI: only the new words are sent, once", prompt.count("Giao 30 thùng") == 1 and "Giao 20" not in prompt, prompt[-600:])
conversations.empty_recalled(row[0], row[1], "-7", ["74"])
telegram(74, "Giao 40 thùng", edited=True)
check("7. a recalled message does not come back by an edit", not any("40 thùng" in r["text"] for r in conversations.messages_after(row[0], row[1], "-7", 0)))

# ---- 4. the settings file locked or damaged for a moment ----


def fresh(brain="A"):
    s = tb_store.GroupBrainStore(Path(tempfile.mkdtemp(dir=_TMP)))
    for chat in ("g1", "g2"):
        s.set_group_config("telegram", "b", chat, enabled=True, brain=brain, name=chat)
    return s


def on_disk(s):
    return sorted(json.loads(s.config_path.read_text(encoding="utf-8"))["groups"])


ALL = ["telegram:b:g1", "telegram:b:g2", "telegram:b:g3"]
real_read = Path.read_text
s, left = fresh(), [99]


def locked(self, *a, **k):
    if self.name in ("config.json", "state.json") and left[0]:
        left[0] -= 1
        raise PermissionError(13, "used by another process")
    return real_read(self, *a, **k)


Path.read_text = locked
try:
    s.reload_config()
finally:
    Path.read_text = real_read
s.set_group_config("telegram", "b", "g3", enabled=True, brain="A")
check("4. locked while the worker reads it, then a third group ticked: all three kept", on_disk(s) == ALL, on_disk(s))
s = fresh()
s.config_path.write_text('{"groups": {"tele', encoding="utf-8")
s.reload_config()
s.set_group_config("telegram", "b", "g3", enabled=True, brain="A")
check("4. damaged while the app runs: nothing lost", on_disk(s) == ALL, on_disk(s))
s = fresh()
s.set_group_config("telegram", "b", "g3", enabled=True, brain="A")
s.set_group_config("telegram", "b", "g3", enabled=True, brain="B")
s.config_path.write_text("", encoding="utf-8")
s = tb_store.GroupBrainStore(s.dir)
check("4. damaged while the app is off: the copy from the save before", sorted(s.config["groups"]) == ALL, s.config["groups"])
s.set_group_config("telegram", "b", "g1", enabled=False, brain="A")
check("4. ...and the damaged file never replaces that copy",
      sorted(json.loads((s.dir / "config.json.bak").read_text(encoding="utf-8"))["groups"]) == ALL)
s.config_path.write_text("", encoding="utf-8")
(s.dir / "config.json.bak").write_text("{", encoding="utf-8")
try:
    tb_store.GroupBrainStore(s.dir)
    check("4. both damaged: said out loud, not answered with an empty list", False)
except tb_store.StoreUnreadable:
    check("4. both damaged: said out loud, not answered with an empty list", s.config_path.read_text(encoding="utf-8") == "")
s = tb_store.GroupBrainStore(Path(tempfile.mkdtemp(dir=_TMP)))
s.config["groups"]["x"] = {}
check("4. a new install starts empty, and shares nothing with the next", s.state["groups"] == {} and tb_store.DEFAULT_CONFIG["groups"] == {})
real_replace, left = os.replace, [2]


def busy(a, b):
    if str(b).endswith("config.json") and left[0]:
        left[0] -= 1
        raise PermissionError(13, "used by another process")
    return real_replace(a, b)


s = fresh()
os.replace = busy
try:
    s.set_group_config("telegram", "b", "g3", enabled=True, brain="A")
finally:
    os.replace = real_replace
check("4. locked while saving: saved a moment later, no leftover", on_disk(s) == ALL and not list(s.dir.glob("*.tmp")) and not list(s.dir.glob(".*.tmp")))

# ---- 5. the state file damaged: nothing is read by the AI again ----
answer[0] = lambda p: said(decisions=[{"text": f"Quyết định {len(asked)}", "source": [1]}])
rt.store.config["groups"] = {}
rt.store.save_config()
for i in range(3):
    say("-5", f"QASTATE tin {i}")
on("-5")
tick()
calls, decided = len(asked), notes().count("Quyết định ")
check("5. (distilled)", decided > 0)
rt.store.state_path.write_text(rt.store.state_path.read_text(encoding="utf-8")[:60], encoding="utf-8")
check("5. the page still shows the groups meanwhile", "telegram:a:-5" in rt.store.saved_state()["groups"])
rt.store = rt.engine.store = tb_store.GroupBrainStore(rt.store.dir)       # what a restart does
tick()
tick()
check("5. after a restart: no AI call, no second copy", len(asked) == calls and notes().count("Quyết định ") == decided
      and notes().count("QASTATE tin 0") == 1, (len(asked) - calls, notes().count("Quyết định "), decided))
say("-5", "QASTATE tin mới")
check("5. ...and new messages go on", "QASTATE tin mới" in tick())

sys.stdout.flush()
if fails:
    print(f"FAILED ({len(fails)}): {fails}")
    sys.exit(1)
print("All toha-brain fixes tests passed.")
