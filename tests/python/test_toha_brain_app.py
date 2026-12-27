"""Group Brain against the app's REAL parts: the inbox database, turn identity, the background model's contract, Zalo recalls.

test_toha_brain_plugin.py feeds the engine hand-made rows and a fake AI, so it stayed green while the plugin listed no
group, could not call any AI and let one group read another group's notes. Everything here goes through what the running
app really calls.

    python tests/run.py toha_brain_app
"""
from _paths import ROOT  # noqa: E402,F401
import asyncio
import json
import os
import subprocess
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="toha-brain-app-"))
os.environ["TOHA_STATE_DIR"] = str(_TMP / "state")
os.environ["BRAINS_DIR"] = str(_TMP / "brains")
for _name in ("Brain Default", "Brain Hai"):
    (_TMP / "brains" / _name).mkdir(parents=True)

import conversations  # noqa: E402
import group_brain_bridge as bridge  # noqa: E402
import localefmt  # noqa: E402
import plugin_tool_calls  # noqa: E402
import plugins_host  # noqa: E402
import turn_context  # noqa: E402
import zalo_personal_channel as zalo  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{str(extra)[:300]}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


localefmt.dat_ngon_ngu_yeu_cau("vi")
NOW = time.time()
_seq = [0]


def say(chat, text, channel="telegram", account="bot1", title="", **more):
    _seq[0] += 1
    ev = {"channel": channel, "account_id": account, "account_name": "x", "external_chat_id": chat, "chat_type": "group",
          "chat_title": title or chat, "external_message_id": f"m{_seq[0]}", "sender_type": "customer", "sender_id": "u1",
          "sender_name": "Lan", "message_type": "text", "text": text, "created_at": NOW - 3600 + _seq[0], **more}
    conversations.ghi_su_kien(ev)
    return ev["external_message_id"]


HOSTILE = "<img src=x onerror=alert(1)>"
say("-100", "Bảng giá mới là 750k mỗi suất", title="Kinh doanh")
say("-200", "Lương tháng 13 trả ngày 20", title=HOSTILE)

# ---- 1. the page lists the inbox's groups ----
plugins_host.ensure_shared_loaded()
import tb_engine  # noqa: E402  (the plugin puts its folder on sys.path)
import tb_page  # noqa: E402
import tb_runtime  # noqa: E402
import tb_text  # noqa: E402

rt = tb_runtime.shared()
lp, route = plugins_host.tim_http("toha-brain", "api/status", "GET")
status = route["handler"](None, lp.ctx)
rows = {g["name"]: g for g in status["groups"]}
check("1. both groups of the inbox are listed, off, with the account they came from",
      set(rows) == {"Kinh doanh", HOSTILE} and not any(g["enabled"] for g in rows.values())
      and rows["Kinh doanh"]["account_id"] == "bot1", status["groups"])
check("1. the default brain comes first and is the target when none was picked",
      [b["id"] for b in status["brains"]] == ["Brain Default", "Brain Hai"] and rows["Kinh doanh"]["brain"] == "Brain Default")

# ---- 2. names from other people never become HTML ----
page = tb_page.render()
check("2. the page never writes HTML from data", not any(w in page for w in ("innerHTML", "insertAdjacentHTML", "document.write", "outerHTML")))
check("2. no text in the page's strings can close its script", page.count("</script>") == 1)
if shutil.which("node"):
    js = r"""
const src = require('fs').readFileSync(0, 'utf8'), {script, data} = JSON.parse(src), vm = require('vm');
class N { constructor(t) { this.tag = t; this.kids = []; this.dataset = {}; }
  append(...k) { this.kids.push(...k); } replaceChildren(...k) { this.kids = k; } setAttribute() {}
  set innerHTML(v) { throw new Error('innerHTML'); } }
let mark = null; const heard = [], themes = [];     // theme.js marks light only; dark has no attribute at all
const ids = {}, document = {getElementById: (i) => ids[i] || (ids[i] = new N(i)), createElement: (t) => new N(t), documentElement: new N('html')};
const ctx = {document, navigator: {}, console, setTimeout: () => 0, clearTimeout() {}, Date, JSON, Error,
  parent: {document: {documentElement: {getAttribute: () => mark}}, addEventListener: (e, f) => heard.push([e, f])},
  addEventListener() {}, fetch: async () => ({ok: true, json: async () => data})};
vm.runInNewContext(script, ctx);
themes.push(document.documentElement.dataset.theme);
for (mark of ['light', null]) {
  heard.filter(([e]) => e === 'toha-theme-change').forEach(([, f]) => f());
  themes.push(document.documentElement.dataset.theme);
}
setImmediate(() => setImmediate(() => { const tags = [], texts = [];
  (function walk(n) { tags.push(n.tag); if (n.textContent) texts.push(n.textContent); n.kids.forEach(walk); })(ids.groups);
  console.log(JSON.stringify({tags, texts, themes, problem: ids.problem.textContent || ''})); }));
"""
    script = page.split("<script>")[1].split("</script>")[0]
    out = subprocess.run(["node", "-e", js], input=json.dumps({"script": script, "data": status}), capture_output=True,
                         text=True, encoding="utf-8", timeout=30)
    drawn = json.loads(out.stdout) if out.returncode == 0 else {"tags": [], "texts": [], "error": out.stderr}
    check("2. a hostile group name is drawn as plain text", HOSTILE in drawn["texts"] and "img" not in drawn["tags"], drawn)
    check("2. the page takes the dashboard's theme, also when it is switched while the page is open",
          drawn.get("themes") == ["dark", "light", "dark"], drawn)
    theme_js = (ROOT / "dashboard" / "theme.js").read_text(encoding="utf-8")
    check("2. ...and the dashboard still announces it that way", "toha-theme-change" in theme_js and "removeAttribute" in theme_js)

# ---- 3. turning a group on ----
save = plugins_host.tim_http("toha-brain", "api/group", "POST")[1]["handler"]


class Req:
    def __init__(self, body):
        self.body = body

    async def json(self):
        return self.body


def turn_on(chat, **more):
    return asyncio.run(save(Req({"channel": "telegram", "account_id": "bot1", "chat_id": chat, "enabled": True,
                                 "brain": "Brain Default", "name": {"-100": "Kinh doanh", "-200": "Nhân sự"}[chat], **more}), lp.ctx))


check("3. an unknown brain is refused, not swapped for another one", turn_on("-100", brain="Khong Co")["ok"] is False)
check("3. a folder outside the brains is refused", turn_on("-100", brain=str(_TMP))["ok"] is False)
check("3. a Telegram group turns on", turn_on("-100")["ok"] and turn_on("-200")["ok"])
z = asyncio.run(save(Req({"channel": "zalo_personal", "account_id": "gone", "chat_id": "g9", "enabled": True,
                          "brain": "", "accept_zalo_risk": True}), lp.ctx))
check("3. a Zalo group whose recording cannot be turned on says why and stays off",
      z["ok"] is False and z["error"] and "zalo_personal:gone:g9" not in rt.store.config["groups"], z)

# ---- 4. the background model, through the app's own contract (main._group_brain_ask) ----
os.environ["TOHA_NO_REAL_JUDGE_ENGINE"] = "0"     # the engine below is a fake: no real AI is called
import main  # noqa: E402

ANSWER = {"summary": "Chốt giá 750k.", "decisions": [{"text": "Giá mới 750k mỗi suất", "by": "Lan", "source": [1]}],
          "tasks": [], "done_tasks": [], "knowledge": [], "customers": [], "questions": []}
asked = []


class FakeCli:
    """What claude_cli and the API engines promise: `query` streams pieces, then the whole text once more."""
    events = []

    def is_available(self):
        return True

    async def query(self, prompt):
        asked.append(prompt)
        for ev in FakeCli.events:
            yield ev


made = {}


def fake_sandbox(system_prompt, tag, cwd_name="", bare=True):
    made.update(system=system_prompt, tag=tag, cwd=cwd_name)
    return FakeCli()


stripped = []
main._reply_policy_sandbox_engine = fake_sandbox
main._aux_swap = lambda cli, mode=None, tag=None: made.update(mode=mode) or cli
main.aux_engine.strip_tools = lambda cli, base: stripped.append(1) or cli
loop = asyncio.new_event_loop()
threading.Thread(target=loop.run_forever, daemon=True).start()
check("4. before the app starts the worker leaves the notes alone", not bridge.ready() and not list((_TMP / "brains").rglob("*.md")))
bridge.wire(ask=main._group_brain_ask, paused=lambda: "", loop=loop, notify=main._group_brain_notice)
rt.stop()       # the test drives the engine itself


def in_bell():
    return [(x["body"], bool(x.get("read")), bool(x.get("filtered"))) for x in main.inbox.danh_sach() if x.get("source") == "group-brain"]


def broken(*_a, **_k):
    raise OSError("disk full")


real_save = main.inbox._save
main.inbox._save = broken
check("4. the app's bell cannot keep a notice: the plugin hears that", bridge.tell_owner("Quá hạn: Gửi báo giá", "k1") == "" and in_bell() == [], in_bell())
main.inbox._save = real_save
check("4. ...asked again, it rings", bridge.tell_owner("Quá hạn: Gửi báo giá", "k1") == "kept" and in_bell() == [("Quá hạn: Gửi báo giá", False, False)], in_bell())
check("4. ...once more with the same key: kept, no second notice", bridge.tell_owner("Quá hạn: Gửi báo giá", "k1") == "kept" and len(in_bell()) == 1, in_bell())
text = json.dumps(ANSWER, ensure_ascii=False)
FakeCli.events = [{"type": "text", "content": text[:30]}, {"type": "text", "content": text[30:]}, {"type": "final", "content": text}]
res = rt.engine.tick(force_distill=True)
vault = _TMP / "brains" / "Brain Default"
decisions = "".join(p.read_text(encoding="utf-8") for p in (vault / "04_Quyết định").glob("*.md"))
check("4. a message of the inbox becomes a decision with a link to the message",
      "Giá mới 750k mỗi suất" in decisions and "90_Tin gốc/Kinh doanh/" in decisions and "#^m-" in decisions, res)
check("4. the model runs text-only: sandbox folder, suggest level, tools stripped",
      made["cwd"] == "group_brain_cwd" and made["mode"] == "suggest" and stripped, made)
check("4. the messages are in the prompt", any("750k" in p for p in asked))

# ---- 5. each group reads only its own notes, whoever asks and whatever the model writes ----


def ask_notes(query, turn, **args):
    tok = turn_context.bind(turn) if turn else None
    try:
        return asyncio.run(plugin_tool_calls.call("toha_brain_search", {"query": query, **args}, str(vault)))
    finally:
        if tok:
            turn_context.reset(tok)


in_sales = turn_context.make("telegram", sender_id="u1", chat_type="group", chat_id="-100")
in_sales_owner = turn_context.make("telegram", sender_id="boss", chat_type="group", chat_id="-100", la_chu=True)
at_home = turn_context.make("dashboard", chat_id="s1", la_chu=True)
check("5. a group finds its own notes", "750k" in ask_notes("giá 750k", in_sales))
check("5. a group cannot read another group's notes", "Lương" not in ask_notes("lương tháng", in_sales))
check("5. ...not even when the model claims to be the owner",
      "Lương" not in ask_notes("lương tháng", in_sales, caller={"is_owner": True, "is_group": False}))
check("5. ...nor when the owner asks inside that group", "Lương" not in ask_notes("lương tháng", in_sales_owner))
check("5. the owner on the dashboard reads every group", "Lương" in ask_notes("lương tháng", at_home))
for who, turn in (("a customer in a private chat", turn_context.make("telegram", sender_id="u9", chat_id="u9")),
                  ("an account that is not the owner", turn_context.make("dashboard", chat_id="s2")),
                  ("a call with no turn", None)):
    check(f"5. {who} gets nothing", "Lương" not in ask_notes("lương tháng", turn) and "750k" not in ask_notes("giá 750k", turn))
(vault / "Riêng tư.md").write_text("lương tháng của giám đốc 99 triệu\n", encoding="utf-8")
check("5. notes Group Brain did not write stay out of its search", "99 triệu" not in ask_notes("lương tháng", at_home))
note = vault / "01_Nhóm chat" / "Kinh doanh.md"
note.write_text(note.read_text(encoding="utf-8").replace("%% toha:newest %%", "giá vốn thật 300k\n\n%% toha:newest %%", 1), encoding="utf-8")
check("5. what the owner writes at the top of a group's note is not shown to the group",
      "300k" in note.read_text(encoding="utf-8") and "300k" not in ask_notes("giá vốn thật", in_sales)
      and "300k" in ask_notes("giá vốn thật", at_home))

# ---- 6. a failing AI is not called again and again ----
clock = [time.time()]
rt.engine.clock = lambda: clock[0]
FakeCli.events = [{"type": "error", "content": "hết hạn mức"}]
say("-100", "Khách A hỏi thêm 5 suất", title="Kinh doanh")
key = "telegram:bot1:-100"
asked.clear()
clock[0] += 3600
for _ in range(30):      # ten minutes of rounds
    rt.engine.tick()
    clock[0] += 20
g = rt.store.state["groups"][key]
check("6. ten minutes of failures cost a few calls, not thirty", 1 <= len(asked) <= 4, len(asked))
check("6. the page shows the reason and when it tries again", g["last_error"] == "hết hạn mức" and g["retry_at"] > clock[0], g["last_error"])
before = len(asked)
rt.engine.tick(force_distill=True)
check("6. pressing Distill now tries at once", len(asked) == before + 1)
for what, event in (("signed out", {"content": "Failed to authenticate. API Error: 401 OAuth access token has expired. Re-authenticate to continue."}),
                    ("out of plan usage", {"content": "You've hit your limit · resets 1:50am", "is_error": True})):
    FakeCli.events = [{"type": "final", **event}]
    for _ in range(tb_engine.UNREADABLE_MAX + 2):
        rt.engine.tick(force_distill=True)
    check(f"6. an AI that is {what} answers with a sentence: the messages wait, however long it lasts",
          len(g["pending_messages"]) == 1 and "khuôn" not in g["last_error"], (len(g["pending_messages"]), g["last_error"]))
g["fail_count"] = 0
FakeCli.events = [{"type": "final", "content": "xin chào"}]
asked.clear()
for _ in range(tb_engine.UNREADABLE_MAX + 2):
    rt.engine.tick(force_distill=True)
check("6. a batch no AI can answer in form is set aside, it does not block the group and is not lost",
      g["pending_messages"] == [] and [m["text"] for f in g["failed_batches"] for m in f["messages"]] == ["Khách A hỏi thêm 5 suất"],
      (g["pending_messages"], g["failed_batches"]))
row = next(r for r in route["handler"](None, lp.ctx)["groups"] if r["key"] == key)
check("6. ...and the page counts it, with the reason", row["failed"] == 1 and "khuôn" in row["failed_error"], row)
raw = "".join(p.read_text(encoding="utf-8") for p in (vault / "90_Tin gốc" / "Kinh doanh").glob("*.md"))
check("6. ...and its messages are still in the archive", "thêm 5 suất" in raw)
FakeCli.events = [{"type": "final", "content": json.dumps({"summary": "", "decisions": []})}]
say("-100", "ok", title="Kinh doanh")
asked.clear()
rt.engine.tick(force_distill=True)
check("6. small talk with nothing to note is finished, not an error; the batch set aside gets its new try",
      g["pending_messages"] == [] and g["failed_batches"] == [] and not g["last_error"] and len(asked) == 2, (g["last_error"], len(asked)))
bridge.wire(ask=main._group_brain_ask, paused=lambda: "plan nearly used up", loop=loop)
say("-100", "Nhắc lại giá", title="Kinh doanh")
clock[0] += 7200
asked.clear()
rt.engine.tick()
check("6. it waits while the plan's allowance is nearly used up, like the rest of the background work", asked == [])
bridge.wire(ask=main._group_brain_ask, paused=lambda: "", loop=loop)

# ---- 7. opening the page while the worker runs loses nothing ----
FakeCli.events = [{"type": "final", "content": text}]
rt.engine.tick(force_distill=True)
for i in range(45):
    say("-100", f"Đơn số {i}", title="Kinh doanh")
real_ask = rt.engine.complete_fn


def ask_while_page_is_open(system, prompt):
    route["handler"](None, lp.ctx)
    ask_notes("giá", at_home)
    return real_ask(system, prompt)


rt.engine.complete_fn = ask_while_page_is_open
asked.clear()
for _ in range(4):
    rt.engine.tick(force_distill=True)
check("7. 45 messages take two batches, each distilled once", len(asked) == 2 and rt.store.state["groups"][key]["pending_messages"] == [],
      (len(asked), len(rt.store.state["groups"][key]["pending_messages"])))
rt.engine.complete_fn = real_ask

# ---- 8. a message taken back on Zalo leaves the notes too ----
rt.engine.clock = time.time     # fresh messages are not due yet, so they wait
ACC = {"id": "z1", "label": "Zalo phụ"}
zalo.saved_groups = lambda conn_id: None
feed = {"threadId": "g1", "threadType": "group", "senderId": "u1", "senderName": "Lan", "type": "text", "timestamp": int(NOW * 1000)}
rt.store.set_group_config("zalo_personal", "z1", "g1", enabled=True, brain="Brain Default", name="Nhóm Zalo")
zalo._ghi_lo(ACC, [dict(feed, id="501", text="Địa chỉ nhà riêng 12 Hàng Bông"), dict(feed, id="502", text="Chốt lịch thứ sáu")], {})
rt.engine.tick()


def zalo_raw():
    return "".join(p.read_text(encoding="utf-8") for p in (vault / "90_Tin gốc" / "Nhóm Zalo").glob("*.md"))


check("8. before: the message is in the archive", "Hàng Bông" in zalo_raw())
zalo._ghi_lo(ACC, [dict(feed, id="900", type="chat.undo", text=None, targetMsgId="501")], {})
rt.engine.tick()
zg = rt.store.state["groups"]["zalo_personal:z1:g1"]
check("8. after: its text is gone, the other message stays",
      "Hàng Bông" not in zalo_raw() and "[đã thu hồi]" in zalo_raw() and "thứ sáu" in zalo_raw(), zalo_raw())
check("8. ...and it is not sent to the AI", [m["text"] for m in zg["pending_messages"]] == ["Chốt lịch thứ sáu"], zg["pending_messages"])

# ---- 9. secrets, the way people type them ----
for secret, said in (("abc123", "mk: abc123"), ("abc12345", "pass wifi abc12345"), ("482910", "Mã OTP của bạn 482910"),
                     ("482910", "482910 là mã OTP"), ("Abc@123", "mật khẩu mới Abc@123"), ("a b c", "pass: a b c"),
                     ("hoa hồng 99", "mật khẩu là hoa hồng 99"), ("Toha#2026", "mat khau dang nhap: Toha#2026, nhớ đổi nhé"),
                     ("773311", "ma xac nhan: 773311"), ("482 910", "OTP 482 910")):
    check(f"9. hidden: {said}", secret not in tb_text.redact(said), tb_text.redact(said))
for plain in ("Chốt giá 750000 cho anh Nam", "Họp lúc 9h ngày 25/12", "mật khẩu là gì vậy em?", "Đơn 482910 đã giao",
              "đổi mật khẩu trước ngày 25/12", "pass lại áo khoác 200k", "gọi 1900 nhé, mk gửi sau"):
    check(f"9. left alone: {plain}", tb_text.redact(plain) == plain, tb_text.redact(plain))

asked.clear()
say("-100", "mật khẩu: Kho#8842", title="Kinh doanh", created_at=time.time())     # too fresh to be distilled yet
rt.engine.tick()
in_state = "Kho#8842" in json.dumps(rt.store.state, ensure_ascii=False)
rt.engine.tick(force_distill=True)
written = "".join(p.read_text(encoding="utf-8") for p in vault.rglob("*.md"))
check("9. a password sent in the group reaches neither the AI, the notes nor the plugin's own state",
      asked and not any("Kho#8842" in p for p in asked) and not in_state and "Kho#8842" not in written)

# ---- 10. one worker, however many times the plugin loads ----
rt.start()
for root in (None, str(vault), str(_TMP / "brains" / "Brain Hai")):
    plugins_host.plugin_tools("full", root)
plugins_host.invalidate()
plugins_host.ensure_shared_loaded()
workers = [t for t in threading.enumerate() if t.name == "toha-brain-worker"]
check("10. every brain shares one worker", len(workers) == 1 and tb_runtime.shared() is rt, workers)
plugins_host.unload("toha-brain") if hasattr(plugins_host, "unload") else rt.stop()
rt.stop()
time.sleep(0.2)
check("10. turned off: the worker ends", not [t for t in threading.enumerate() if t.name == "toha-brain-worker"])

# ---- 11. changing the app's language keeps one set of folders ----
rt.engine.get_lang = lambda: "en"
say("-100", "Thêm một tin", title="Kinh doanh")
rt.engine.tick()
check("11. an English app keeps writing into the Vietnamese folders of this brain", not (vault / "90_Raw Archive").exists())

if fails:
    print(f"FAILED ({len(fails)}): {fails}")
    sys.stdout.flush()
    os._exit(1)
print("All toha-brain app tests passed.")
sys.stdout.flush()
os._exit(0)
