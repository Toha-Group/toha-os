"""Group Brain's reminders reach the owner's real bell exactly once (Codex, second round on 8efacba: B1, B2, B3, B4).

The real app functions, bridge, bell file and engine on made-up data; only the clock, Telegram and the AI are fakes.

    python tests/run.py toha_brain_reminders
"""
from _paths import ROOT  # noqa: E402,F401
import asyncio
import datetime
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="toha-brain-reminders-"))
os.environ.update({"TOHA_STATE_DIR": str(_TMP / "state"), "BRAINS_DIR": str(_TMP / "brains")})
VAULT = _TMP / "brains" / "Brain Default"
VAULT.mkdir(parents=True)

import group_brain_bridge as bridge  # noqa: E402
import localefmt  # noqa: E402
import main  # noqa: E402
import notify_policy  # noqa: E402
import plugins_host  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{str(extra)[:500]}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


localefmt.dat_ngon_ngu_yeu_cau("vi")
plugins_host.ensure_shared_loaded()
import tb_runtime  # noqa: E402
from tb_engine import GroupBrainEngine  # noqa: E402
from tb_store import GroupBrainStore  # noqa: E402
from tb_vault import GroupBrainVault  # noqa: E402

inbox = main.inbox
loop = asyncio.new_event_loop()
threading.Thread(target=loop.run_forever, daemon=True).start()
bridge.wire(ask=main._group_brain_ask, paused=lambda: "", loop=loop, notify=main._group_brain_notice)
tb_runtime.shared().stop()
VN = datetime.timezone(datetime.timedelta(hours=7))


def at(day, hour=9, minute=0):
    return datetime.datetime.fromisoformat(f"{day}T{hour:02d}:{minute:02d}:00").replace(tzinfo=VN).timestamp()


class World:
    """One install: its groups, its notes, a clock that the test moves, and restarts."""
    count = 0

    def __init__(self, now, groups=1):
        World.count += 1
        self.dir, self.now = _TMP / f"w{World.count}", now
        self.vault = GroupBrainVault(VAULT, lang="vi")
        self.keys = [f"telegram:a:-{World.count}{n}" for n in range(groups)]
        store = GroupBrainStore(self.dir)
        for n, key in enumerate(self.keys):
            chat = key.split(":")[-1]
            store.set_group_config("telegram", "a", chat, enabled=True, brain="Brain Default", name=f"Kho {World.count}{n}")
        self.restart()
        for n, key in enumerate(self.keys):
            g = self.store.ensure_group_state(self.store.config["groups"][key])
            g.update(note=f"Kho {World.count}{n}", brain_root=str(VAULT))
        self.store.save_state()
        inbox._save({"version": 1, "items": []})

    def restart(self):
        self.store = GroupBrainStore(self.dir)
        self.engine = GroupBrainEngine(
            self.store, fetch_after=lambda *_a: [], resolve_brain_root=lambda _b: VAULT, complete_fn=lambda *_a: '{"summary":""}',
            get_lang=lambda: "vi", clock=lambda: self.now, tell_owner=tb_runtime.tell_owner,
            notice_filed=tb_runtime.notice_filed)

    def tasks(self, group=0):
        return self.store.state["groups"][self.keys[group]]["tasks"]

    def add(self, name, due, group=0):
        tid = f"v-{World.count:04x}{group:02x}{len(self.tasks(group)):04x}"
        self.tasks(group).append({"id": tid, "text": name, "owner": "", "due": "", "due_date": due, "done": False, "at": 1})
        self.write(self.vault.tasks_file(), f"- [ ] {name} ^{tid}\n")
        self.store.save_state()
        return tid

    @staticmethod
    def write(rel, line):
        path = VAULT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(line)

    def tick(self, seconds=0):
        self.now += seconds
        self.engine.tick()

    def tick_box(self, tid):
        path = VAULT / self.vault.tasks_file()
        lines = [ln.replace("- [ ]", "- [x]") if ln.endswith(f"^{tid}") else ln for ln in path.read_text(encoding="utf-8").split("\n")]
        path.write_text("\n".join(lines), encoding="utf-8")


def bell():
    return [x["body"] for x in reversed(inbox.danh_sach(300)) if x.get("source") == "group-brain"]


def times(name):
    """How often a task stands in the bell, as a whole word."""
    return sum(1 for body in bell() for ln in body.split("\n") if f": {name} ·" in ln)


TMP_FILE = inbox.STORE.with_suffix(".json.tmp")

# ---- B1 the bell cannot be written ----
def by_folder():
    TMP_FILE.mkdir()
    return TMP_FILE.rmdir


def by_replace(error):
    def start():
        real = Path.replace

        def replace(self, target):
            if Path(target) == inbox.STORE:
                raise error
            return real(self, target)
        Path.replace = replace
        return lambda: setattr(Path, "replace", real)
    return start


for how, start in (("a folder stands in the way", by_folder), ("no permission", by_replace(PermissionError(13, "denied"))),
                   ("disk full", by_replace(OSError(28, "No space left on device"))), ("I/O error", by_replace(OSError(5, "I/O")))):
    w = World(at("2026-12-27"))
    w.add("Nộp thuế", "2026-12-28")
    stop = start()
    kept = inbox.add("thử", kind="system", source="x", dedup="x")
    ok = asyncio.run_coroutine_threadsafe(main._notify_owner("", "thử", kind="system", source="x", dedup="y"), loop).result(20)
    w.tick()
    check(f"B1 {how}: nobody says the notice is kept", kept.get("unsaved") is True and ok[0] is False and ok[1] and bell() == []
          and not w.tasks()[0].get("told"), (kept, ok, w.tasks()))
    asks, real = [0], w.engine.tell_owner
    w.engine.tell_owner = lambda *a, **k: (asks.__setitem__(0, asks[0] + 1), real(*a, **k))[1]
    w.tick(59)
    w.tick(540)
    check(f"B1 {how}: silent until ten minutes are over", asks[0] == 0, asks)
    stop()
    w.tick(1)
    check(f"B1 {how}: then it rings", times("Nộp thuế") == 1 and w.tasks()[0].get("told") == "soon", bell())
    for _ in range(4):
        w.tick(610)
    w.restart()
    w.tick(610)
    check(f"B1 {how}: once", times("Nộp thuế") == 1 and len(bell()) == 1, bell())

# ---- B1 two ways to the owner ----
sent, telegram = [], [True]


async def send_message(_token, chat, text, **_more):
    sent.append(text)
    return (True, "") if telegram[0] else (False, "blocked by the user")


main.telegram_bot.send_message = send_message
settings = main.cfgmod.read_settings


def with_telegram():
    s = settings()
    return {**s, "telegram": {**(s.get("telegram") or {}), "enabled": True, "token": "0:fake", "chat_id": "1", "owner_chat_id": "1"}}


main.cfgmod.read_settings = with_telegram
w = World(at("2026-12-27"))
w.add("Gọi khách", "2026-12-28")
stop = by_folder()
w.tick()
check("B1 Telegram took it, the bell did not: not finished", len(sent) == 1 and bell() == [] and not w.tasks()[0].get("told"), (sent, w.tasks()))
w.tick(600)
check("B1 ...the bell still fails: Telegram is not asked again", len(sent) == 1 and bell() == [], sent)
stop()
w.restart()
w.add("Đặt xe", "2026-12-28")
w.tick(600)
check("B1 ...after a restart the bell gets it, Telegram only what is new", times("Gọi khách") == 1 and times("Đặt xe") == 1
      and sum("Gọi khách" in s for s in sent) == 1 and sum("Đặt xe" in s for s in sent) == 1, (sent, bell()))
w.tick(1200)
check("B1 ...and nothing more", len(sent) == 2 and len(bell()) == 2, (sent, bell()))

# N3 Telegram took it, but its answer comes after the bridge stopped waiting, or the app stops before it can note that.
bridge_wait, plain_send = bridge._on_loop, main.telegram_bot.send_message


async def slow_send(*args, **kwargs):
    await plain_send(*args, **kwargs)
    await asyncio.sleep(5)
    return True, ""


for how in ("late", "stopped"):
    sent.clear()
    w = World(at("2026-12-27"))
    w.add("Báo giá", "2026-12-28")
    stop = by_folder()
    if how == "late":
        main.telegram_bot.send_message, bridge._on_loop = slow_send, lambda work, _timeout: bridge_wait(work, 1)
        w.tick()
        main.telegram_bot.send_message, bridge._on_loop = plain_send, bridge_wait
    else:
        real = w.engine.tell_owner

        def stops(*args, **kwargs):
            real(*args, **kwargs)
            raise SystemExit
        w.engine.tell_owner = stops
        try:
            w.tick()
        except SystemExit:
            pass
    check(f"N3 {how}: Telegram has it, the bell has not", len(sent) == 1 and bell() == [] and not w.tasks()[0].get("told"), (sent, bell()))
    w.restart()
    w.tick(600)
    check(f"N3 {how}: the bell still fails, Telegram is not asked again", len(sent) == 1 and bell() == [], sent)
    stop()
    w.add("Đặt bàn", "2026-12-28")
    w.tick(600)
    w.tick(1200)
    check(f"N3 {how}: the bell gets it once, Telegram only what is new", times("Báo giá") == 1 and times("Đặt bàn") == 1
          and sum("Báo giá" in s for s in sent) == 1 and sum("Đặt bàn" in s for s in sent) == 1
          and w.tasks()[0].get("told") == "soon", (sent, bell()))
sent.clear()
telegram[0] = False
w = World(at("2026-12-27"))
w.add("Gọi thợ", "2026-12-28")
for _ in range(4):
    w.tick(610)
check("B1 the bell took it, Telegram did not: kept, once", times("Gọi thợ") == 1 and len(bell()) == 1 and w.tasks()[0].get("told") == "soon", (sent, bell()))
main.cfgmod.read_settings = settings
notify_policy.set_mode("reminder", "off")
asks, w = [0], World(at("2026-12-27"))
real = w.engine.tell_owner
w.engine.tell_owner = lambda *a, **k: (asks.__setitem__(0, asks[0] + 1), real(*a, **k))[1]
w.add("Việc im lặng", "2026-12-28")
for _ in range(4):
    w.tick(610)
check("B1 the owner turned these notices off: silent, asked once", bell() == [] and asks[0] == 1 and w.tasks()[0].get("told") == "soon", (asks, bell()))
notify_policy.set_mode("reminder", "all")

# ---- B2 the answer comes too late, and the list changes meanwhile ----
direct = main._group_brain_notice


def late(saved):
    async def notice(*args, **kwargs):
        if saved:
            await direct(*args, **kwargs)
        raise TimeoutError
    return notice


def change_nothing(w):
    pass


def add_b(w):
    w.add("B", "2026-12-28")


def add_b_first(w):
    w.add("B", "2026-12-28")
    w.tasks().reverse()
    w.store.save_state()


def tick_a(w):
    w.tick_box(w.tasks()[0]["id"])


def move_a(w):
    w.tasks()[0]["due_date"] = "2027-01-05"
    w.store.save_state()


def drop_a(w):
    w.tasks().pop(0)
    w.store.save_state()


for name, change, saved, want in (("the list stays", change_nothing, True, (1, 0)), ("B is added", add_b, True, (1, 1)),
                                  ("B is added before A", add_b_first, True, (1, 1)), ("A is ticked", tick_a, True, (1, 0)),
                                  ("A is gone", drop_a, True, (1, 0)), ("A gets another day", move_a, True, (1, 0)),
                                  ("the list stays", change_nothing, False, (1, 0)), ("B is added", add_b, False, (1, 1)),
                                  ("A is ticked", tick_a, False, (0, 0)), ("A gets another day", move_a, False, (0, 0))):
    for again in (False, True):
        w = World(at("2026-12-27"))
        w.add("A", "2026-12-28")
        bridge._deps["notify"] = late(saved)
        w.tick()
        bridge._deps["notify"] = direct
        change(w)
        if again:
            w.restart()
        w.tick(600)
        w.tick(700)
        check(f"B2 {'filed' if saved else 'not filed'}, then a time-out, {name}{', restart' if again else ''}: A {want[0]}, B {want[1]}",
              (times("A"), times("B")) == want, bell())
w = World(at("2026-12-27"))
w.add("A", "2026-12-28")
bridge._deps["notify"] = late(True)
w.tick()
bridge._deps["notify"] = direct
w.tasks()[0]["due_date"] = "2026-12-29"
w.store.save_state()
w.tick(600)
w.now = at("2026-12-28")
w.tick()
check("B2 A moved by a day: told again for its new day", times("A") == 2, bell())


class Killed(BaseException):
    """The process ends right after the bell was written."""


for where in ("before", "after"):
    w = World(at("2026-12-27"))
    w.add("A", "2026-12-28")
    real = w.engine.tell_owner

    def killed(*args, **kwargs):
        if where == "after":
            real(*args, **kwargs)
        raise Killed
    w.engine.tell_owner = killed
    try:
        w.tick()
    except Killed:
        pass
    w.restart()
    w.add("B", "2026-12-28")
    w.tick(600)
    w.tick(600)
    check(f"B2 the app dies {where} the bell is written: A once, B once", (times("A"), times("B")) == (1, 1), bell())

# ---- B3 more tasks than one notice holds ----
for many in (0, 1, 14, 15, 16, 18, 30, 31, 100):
    w = World(at("2026-12-27", 7), groups=3 if many > 15 else 1)
    names = [f"Việc số {n} " + "rất dài " * (n % 9) + "xong" for n in range(many)]
    for n, name in enumerate(names):
        w.add(name, "2026-12-28", group=n % len(w.keys))
    counts, notices = [], []
    for day in ("2026-12-27", "2026-12-28", "2026-12-29", "2026-12-30"):
        inbox._save({"version": 1, "items": []})
        for hour in (7, 8, 9, 15):
            w.now = at(day, hour, 30)
            w.tick()
        counts.append(sorted({times(name) for name in names}))
        notices.append(len(bell()))
    pages = (many + 14) // 15
    check(f"B3 {many} tasks: each one at each of the three times, in {pages} notices", counts == ([[1], [1], [1], [0]] if many else [[]] * 4)
          and notices == [pages, pages, pages, 0], (counts, notices))

w = World(at("2026-12-27"))
ids = [w.add(f"Kiện {n}", "2026-12-28") for n in range(33)]
calls = [0]


async def second_fails(*args, **kwargs):
    calls[0] += 1
    return "" if calls[0] == 2 else await direct(*args, **kwargs)


bridge._deps["notify"] = second_fails
w.tick()
check("B3 the second part fails: the first stays told, the rest waits", [times(f"Kiện {n}") for n in (0, 14, 15, 32)] == [1, 1, 0, 0], bell())
w.tick_box(ids[20])
w.restart()
w.tick(300)
check("B3 ...not before ten minutes", len(bell()) == 1, bell())
w.tick(300)
check("B3 ...then only the rest, without the one ticked meanwhile", [n for n in range(33) if times(f"Kiện {n}") != 1] == [20] and len(bell()) == 3,
      [(n, times(f"Kiện {n}")) for n in range(33) if times(f"Kiện {n}") != 1])
w = World(at("2026-12-27"))
for n in range(20):
    w.add("X" * 900 + str(n), "2026-12-28")
w.tick()
check("B3 very long tasks: every line is whole in the bell", sum(body.count("- Ngày mai: ") for body in bell()) == 20
      and all(body.split("\n")[-1].endswith(f"Kho {World.count}0") for body in bell()), [len(b) for b in bell()])

# ---- B4 the wait outlives a restart ----
w = World(at("2026-12-27"))
w.add("Chờ", "2026-12-28")
asks = []


async def refuses(_text, _key, **_more):
    asks.append(w.now)
    return ""


bridge._deps["notify"] = refuses
start = w.now
w.tick()
for _ in range(59):
    w.restart()
    w.tick(10)
w.tick(9)
check("B4 sixty restarts within ten minutes: asked once", asks == [start], [a - start for a in asks])
w.restart()
w.tick(1)
check("B4 ...and again at ten minutes, no later", asks == [start, start + 600], [a - start for a in asks])
bridge._deps["notify"] = direct
w.restart()
w.tick(600)
w.restart()
w.tick(600)
check("B4 ...told once", times("Chờ") == 1, bell())
w = World(at("2026-12-27", 23, 55))
w.add("Nửa đêm", "2026-12-28")
w.add("Mai sau", "2026-12-29")
bridge._deps["notify"] = refuses
w.tick()
bridge._deps["notify"] = direct
w.restart()
w.tick(600)
check("B4 failed at 23:55: not in the night", bell() == [], bell())
w.now = at("2026-12-28", 8, 1)
w.tick()
check("B4 ...in the morning, by the day it is now", len(bell()) == 1 and "Hôm nay: Nửa đêm" in bell()[0] and "Ngày mai: Mai sau" in bell()[0], bell())
w = World(at("2027-06-01"))
w.add("Đồng hồ", "2026-12-28")
bridge._deps["notify"] = refuses
w.tick()
bridge._deps["notify"] = direct
w.now = at("2026-12-27")
w.tick()
check("B4 the clock was a year ahead and is right again: no year of silence", times("Đồng hồ") == 1, bell())
w = World(at("2026-12-27"))
w.add("Bản cũ", "2026-12-28")
raw = json.loads(w.store.state_path.read_text(encoding="utf-8"))
for damage in ("missing", {"wait_until": "x"}, "text", 5, {"sent": {"key": 5}}, {"sent": {"key": "k", "tasks": 7}}):
    raw["due_notice"] = damage
    if damage == "missing":
        raw.pop("due_notice")
    raw["groups"][w.keys[0]]["tasks"][0].pop("told", None)
    raw.pop("reminded_on", None)
    w.store.state_path.write_text(json.dumps(raw), encoding="utf-8")
    inbox._save({"version": 1, "items": []})
    w.restart()
    w.tick(700)
    w.tick(700)
    check(f"B4 a state from another version ({damage}): works", times("Bản cũ") == 1, bell())

# ---- the other notices that are told only once ----
import locked_slots  # noqa: E402
import view_as  # noqa: E402
view_as.notice_text = lambda *_a: ("Đã xem", "Chủ máy đã xem")
stop = by_folder()
first = view_as.notify("u1", now=1000.0)
stop()
check("a view notice the bell lost is told at the next view", first is None and view_as.notify("u1", now=1001.0) is not None)
locked_slots._notify_flags = lambda: {slot: True for slot in locked_slots.SLOTS}
locked_slots.catalog_entry = lambda *_a: {"id": "x"}
locked_slots._installed = lambda *_a: False
cleared = []
locked_slots.set_notify = lambda slot, on: cleared.append(slot)
told_fn = next(f for f in vars(locked_slots).values() if callable(f) and "never rings twice" in (getattr(f, "__doc__", "") or ""))
stop = by_folder()
told_fn([])
stop()
check("a Store notice the bell lost stays asked for", cleared == [], cleared)
told_fn([])
check("...and is told once the bell works", len(cleared) == len(locked_slots.SLOTS), cleared)

print(f"\n{len(fails)} FAILED" if fails else "\nall passed")
sys.stdout.flush()
os._exit(1 if fails else 0)
