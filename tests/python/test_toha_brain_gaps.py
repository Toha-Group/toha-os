"""Group Brain says when messages of a Zalo group may be missing (2026-12-27): the sync log of the connection, the page
and the bell. Real files, worker and app notice; the bell's last step is a fake.

    python tests/run.py toha_brain_gaps
"""
from _paths import ROOT  # noqa: E402,F401
import asyncio
import json
import os
import tempfile
import threading
import time
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="toha-brain-gaps-"))
os.environ.update({"TOHA_STATE_DIR": str(_TMP / "state"), "BRAINS_DIR": str(_TMP / "brains"), "HOME": str(_TMP / "home")})
(_TMP / "brains" / "Brain Default").mkdir(parents=True)

import group_brain_bridge  # noqa: E402
import localefmt  # noqa: E402
import main  # noqa: E402
import notify_policy  # noqa: E402
import plugins_host  # noqa: E402
import zalo_personal_channel as zalo  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{str(extra)[:600]}]" if extra != "" and not cond else ""))
    if not cond:
        fails.append(name)


localefmt.dat_ngon_ngu_yeu_cau("vi")
plugins_host.ensure_shared_loaded()
import plugin as tb_plugin  # noqa: E402
import tb_runtime  # noqa: E402

homes = {a: _TMP / f"zalo-{a}" for a in ("a", "b")}
zalo._ket_noi = lambda: [{"id": a, "env": {"HOME": str(h)}} for a, h in homes.items()]
bells, bell_ok = [], [True]


async def bell(_chat, text, **kw):
    bells.append((text, kw))
    return {"id": "x"} if bell_ok[0] else None


async def outside(*_a, **_k):
    raise AssertionError("an outage must not go to Telegram")


async def no_ai(_s, _p):
    raise AssertionError("no AI here")


main._bo_vao_hom_thu, main._notify_owner = bell, outside
loop = asyncio.new_event_loop()
threading.Thread(target=loop.run_forever, daemon=True).start()
group_brain_bridge.wire(ask=no_ai, paused=lambda: "", loop=loop, notify=main._group_brain_notice)
rt = tb_runtime.shared()
rt.stop()
NOW = time.time()
clock = [NOW]
rt.engine.clock = lambda: clock[0]
MIN, HOUR, DAY = 60, 3600, 86400


def log(account, *gaps, raw=None):
    """The sync log as toha-zalo writes it: (minutes ago it was cut, minutes ago it was back, the replay covered it)."""
    f = homes[account] / ".zalo-agent-cli" / "sync-state.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(raw if raw is not None else json.dumps({"trackingSince": 1, "lastAliveAt": 1, "gaps": [
        {"from": (NOW - a * MIN) * 1000, "to": (NOW - b * MIN) * 1000, "recovered": r} for a, b, r in gaps]}), encoding="utf-8")


def group(account, chat, name, on=True, since=NOW - 30 * DAY, channel="zalo_personal"):
    rt.store.set_group_config(channel, account, chat, enabled=on, brain="Brain Default", name=name)
    rt.store.config["groups"][f"{channel}:{account}:{chat}"]["on_from"] = since
    rt.store.save_config()


def shown():
    return tb_plugin._http_status(None, None)["gaps"]


def tick(at=0, look=True):
    """One round of the worker. `look`: the five minutes between two looks at the log have passed."""
    clock[0] = NOW + at
    if look:
        rt.engine._gaps_at = 0
    n = len(bells)
    rt.engine.tick()
    return [b[0] for b in bells[n:]]


class Request:
    def __init__(self, body):
        self.body = body

    async def json(self):
        return self.body


group("a", "g1", "Kho Hà Đông")
group("a", "g2", "Kế toán")
group("a", "g3", "Nhóm đã tắt", on=False)
group("t", "g4", "Nhóm Telegram", channel="telegram")
check("never connected: nothing to say", shown() == [] and tick() == [])
log("a", (600, 120, True), (100, 95, False), (90, 2, False))
check("covered by Zalo's replay, too short, or back only just now: nothing", shown() == [] and tick() == [], shown())
clock[0] = NOW
log("a", (600, 120, False))
got = shown()
check("a time that was not covered: the page names it and the groups that are on", len(got) == 1 and got[0]["groups"] == ["Kho Hà Đông", "Kế toán"]
      and abs(got[0]["from"] - (NOW - 600 * MIN)) < 1 and abs(got[0]["to"] - (NOW - 120 * MIN)) < 1, got)
bell_ok[0] = False
tick(700)
bell_ok[0] = True
check("the bell could not be written: not asked again at once", tick(720, look=False) == [])
rang = tick(1100, look=False)


def words(minutes_ago):
    from datetime import datetime
    return datetime.fromtimestamp(NOW - minutes_ago * MIN, localefmt.tz()).strftime("%H:%M %d/%m")


check("...then the bell says it, with the hours, never as a certainty", len(rang) == 1 and f"có thể thiếu tin từ {words(600)} đến {words(120)}" in rang[0]
      and "Kho Hà Đông, Kế toán" in rang[0] and "đã tắt" not in rang[0], rang)
kw = bells[-1][1]
check("...as something good to know: the phone does not ring", notify_policy.level_of(kw.get("level", ""), False, kw["group"]) == "important"
      and notify_policy.group_of(kw["source"], kw["kind"], None, kw["dedup"], kw["group"]) == "connection", kw)
rt.store.config = {}
rt.store.reload_config()
check("said once, not after a restart either", tick(2000) == [])
check("changing the group keeps what was found", rt.store.set_group_config("zalo_personal", "a", "g1", enabled=True, brain="Brain Default")["on_from"] < NOW - 29 * DAY and len(shown()) == 1)
log("a", (600, 120, False), (60, 30, False))
group("b", "g9", "Nhóm nick hai")
log("b", (60, 30, False), (5000, 4000, False))
rang = tick(3000)
check("another outage and another account: only the new ones ring, last week's is on the page", len(rang) == 2 and len(shown()) == 4
      and shown()[0]["to"] > shown()[-1]["to"], (rang, len(shown())))
late = shown()[0]["to"]
log("a", (600, 120, False), (60, 30, False), (20, 5, False))
clock[0] = NOW + HOUR
asyncio.run(tb_plugin._http_gaps_seen(Request({"to": late}), None))
left = shown()
check("Seen: gone, except the one that came after the page was drawn", [round((NOW - g["to"]) / 60) for g in left] == [5], left)
group("a", "g1", "Kho Hà Đông", since=NOW)
group("a", "g2", "Kế toán", on=False)
check("a group turned on after the outage missed nothing", shown() == [], shown())
group("a", "g1", "Kho Hà Đông")
rt.store.config["gaps"] = {}
log("a", (30 * 1440, 20 * 1440, False))
log("b")
check("older than two weeks: left out", shown() == [])
for raw in ("", "[]", '{"gaps": [{"from": "x"}]}', '{"gaps": 5}', '{"gaps": [null]}'):
    log("a", raw=raw)
    try:
        good = shown() == []
    except Exception as e:  # noqa: BLE001
        good = repr(e)
    check(f"a broken log does no harm: {raw!r}", good is True, good)
html = tb_plugin._http_page(None, None)
check("the page has the box and its button", "gaps-seen" in html and 'id="gaps"' in html and "có thể thiếu tin" in html)

loop.call_soon_threadsafe(loop.stop)
if fails:
    raise SystemExit(f"{len(fails)} failed: {fails}")
print("all ok")
