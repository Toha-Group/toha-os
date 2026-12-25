"""Personal Zalo: only the groups the owner ticked are saved, and switching off really stops (TOHA OS).

    python tests/run.py zalo_chon_nhom      (no network, fake MCP)

Contract:
  1. Recording on with no group ticked: nothing is saved and toha-zalo is not even started.
  2. A ticked group is saved from then on. Another group and every private chat are not.
  3. A message Zalo replays from before the tick, or from while recording was off, stays out.
  4. toha-zalo gets the same list in its own config file; the file's other settings stay.
  5. Switching off empties that list and closes the toha-zalo process, but never in the middle of a call.
  6. A bot on duty reads every chat; once it leaves, the rule is back.
  7. Importing old messages follows the same rule and starts nothing while recording is off.
  8. Off means off for every caller: the boot warm-up, the health check and a chat turn listing tools used to start
     toha-zalo again (found 2026-12-25 on a real account). `mcp_store.resolved` gives them no program to start.
"""
from _paths import ROOT, SERVER  # noqa: E402,F401
import asyncio
import json
import os
import sys
import tempfile
import time

STATE = os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-znhom-")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import channels  # noqa: E402
import conversations  # noqa: E402
import mcp_client  # noqa: E402
import mcp_store  # noqa: E402
import zalo_cli  # noqa: E402
import zalo_personal_channel as zc  # noqa: E402

_fails = []


def check(name, cond, extra=None):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond or extra is None else f"  [{extra}]"))
    if not cond:
        _fails.append(name)


HOME = os.path.join(STATE, "home-z1")
FILE = os.path.join(HOME, ".zalo-agent-cli", "mcp-config.json")
CONN = {"id": "z1", "label": "Zalo một", "connector_id": "zalo", "env": {"HOME": HOME}}
os.makedirs(os.path.dirname(FILE))
with open(FILE, "w", encoding="utf-8") as f:
    json.dump({"limits": {"historyKeepDays": 7}}, f)

inbox, calls, closed, busy = [], [], [], [False]
_seq = [0]


def msg(thread, kind, text, ago=0, **more):
    _seq[0] += 1
    return {"id": f"m{_seq[0]}", "threadId": thread, "threadType": kind, "text": text, "senderId": "u9",
            "senderName": "Khách", "type": "text", "timestamp": int((time.time() - ago) * 1000), **more}


async def fake_goi(conn, tool, args):
    calls.append(tool)
    if tool == "zalo_get_messages":
        out, inbox[:] = list(inbox), []
        return {"messages": out, "cursor": _seq[0], "hasMore": False}
    if tool == "zalo_search_history":
        return {"messages": list(old), "hasMore": False}
    if tool == "zalo_list_threads":
        return {"threads": [{"id": "g1", "name": "Nhóm Một", "type": "group"},
                            {"id": "g2", "name": "Nhóm Hai", "type": "group"}]}
    return {}


live = {"z1"}            # accounts whose toha-zalo runs


async def fake_close(key):
    if key not in live:
        return False
    live.discard(key)
    closed.append(key)
    return True


async def fake_cli(conn, command, *a, **k):
    check("the group list is asked in the account's own session", conn.get("home") == HOME and command == ["group", "list"])
    return True, [{"threadId": "g2", "name": "Nhóm Hai", "memberCount": 5},
                  {"threadId": "g1", "name": "Nhóm Một", "memberCount": 3}], ""


REAL = mcp_store.add_connection("zalo", {"label": "Shop", "config": {"home_dir": os.path.join(STATE, "home-real")}})[0]
old = []
real_goi, real_by_id, real_conns = zc._goi, zc.ket_noi_theo_id, zc._ket_noi
zc._goi = fake_goi
zc._ket_noi = lambda: [dict(CONN)]
zc.ket_noi_theo_id = lambda cid: dict(CONN) if cid == "z1" else None
zc.NHIP, zc.NHIP_NHANH = 0.1, 0.05
mcp_client.pool.close_now = fake_close
mcp_client.pool.dang_ban_theo_key = lambda key: busy[0]
zalo_cli.run_cli = fake_cli


def saved():
    return sorted(r[0] for r in conversations._conn().execute("SELECT text FROM messages"))


def watch():
    with open(FILE, encoding="utf-8") as f:
        return json.load(f).get("watchThreads")


async def turn(*messages):
    """Hand these to the read loop and give it a few ticks."""
    inbox.extend(messages)
    zc.wake()
    await asyncio.sleep(0.4)
    inbox.clear()


async def main():
    # 1
    check("recording can be switched on", zc.bat("z1", True).get("ok"))
    zc.start()
    await turn(msg("g1", "group", "chưa tích"), msg("u1", "dm", "riêng 1"))
    check("no group ticked: nothing is read, so toha-zalo is not started", calls == [], calls)
    check("no group ticked: nothing is saved", saved() == [], saved())
    check("toha-zalo is told nothing, which it takes as no chat", not watch(), watch())
    r = await zc.nhom("z1")
    check("the picker lists every group by name, none ticked",
          [(g["ten"], g["so_nguoi"], g["chon"]) for g in r["nhom"]] == [("Nhóm Hai", 5, False), ("Nhóm Một", 3, False)], r)

    # 2, 4
    check("an unknown account is refused", not zc.set_groups("nope", ["g1"]).get("ok"))
    check("ticking a group is saved", zc.set_groups("z1", ["g1", " ", "g1"]).get("nhom") == ["g1"])
    check("toha-zalo gets exactly the ticked group", watch() == ["group:g1"], watch())
    with open(FILE, encoding="utf-8") as f:
        check("its other settings stay", json.load(f).get("limits") == {"historyKeepDays": 7})
    await turn(msg("g1", "group", "nhóm đã tích"), msg("g2", "group", "nhóm khác"), msg("u1", "dm", "riêng 2"))
    check("CANARY: only the ticked group is saved", saved() == ["nhóm đã tích"], saved())
    r = await zc.nhom("z1")
    check("the picker shows the tick", [g["id"] for g in r["nhom"] if g["chon"]] == ["g1"], r)
    check("the account card gets the number of groups", [a["so_nhom"] for a in zc.tai_khoan()] == [1], zc.tai_khoan())

    # 3
    await turn(msg("g1", "group", "phát lại từ trước khi tích", ago=3600, recovered=True),
               msg("g1", "group", "phát lại sau khi tích", recovered=True))
    check("a replayed message from before the tick stays out, a later one is kept",
          saved() == ["nhóm đã tích", "phát lại sau khi tích"], saved())

    # 5
    busy[0] = True
    zc.bat("z1", False)
    check("off: toha-zalo is told to keep nothing, at once", watch() == [], watch())
    await turn()
    check("off in the middle of a call: the process is left to finish", closed == [], closed)
    busy[0] = False
    await asyncio.sleep(0.3)
    check("CANARY: off closes the toha-zalo process, once", closed == ["z1"], closed)
    n = len(calls)
    await turn(msg("g1", "group", "lúc đang tắt"))
    check("off: nothing is read and nothing is saved", len(calls) == n and "lúc đang tắt" not in saved(), calls[n:])

    # 7
    old[:] = [msg("g1", "group", "cũ nhóm tích", ago=7200), msg("g2", "group", "cũ nhóm khác", ago=7200),
              msg("u1", "dm", "cũ riêng", ago=7200)]
    n = len(calls)
    r = await zc.nhap_lich_su("z1")
    check("import while off: refused with a reason, nothing started", not r["ok"] and r["loi"] and len(calls) == n, r)
    off_at = time.time()
    await asyncio.sleep(0.05)
    zc.bat("z1", True)
    late = msg("g1", "group", "phát lại từ lúc tắt", recovered=True)
    late["timestamp"] = int(off_at * 1000)
    await turn(late)
    check("on again: what was sent while off is not pulled in", "phát lại từ lúc tắt" not in saved(), saved())
    r = await zc.nhap_lich_su("z1")
    check("import takes the ticked group only", r.get("so_tin") == 1 and "cũ nhóm tích" in saved()
          and not {"cũ nhóm khác", "cũ riêng"} & set(saved()), (r, saved()))

    # Unticking
    live.add("z1")
    zc.set_groups("z1", [])
    before = saved()
    await turn(msg("g1", "group", "sau khi bỏ tích"))
    check("unticked: no new message, the saved ones stay", saved() == before and before, saved())
    check("no group left but still on: toha-zalo may run for the assistant, and keeps nothing",
          zc.may_run("z1") and closed == ["z1"] and watch() == [], (closed, watch()))

    # 8
    def program():
        return next(c["command"] for c in mcp_store.resolved(enabled_only=True) if c["id"] == REAL)
    zc.ket_noi_theo_id, zc._ket_noi = real_by_id, real_conns
    check("a new Zalo connection is off", not zc.may_run(REAL))
    check("CANARY: off, no caller in TOHA gets a program to start", program() == "", program())
    off_conn = zc.ket_noi_theo_id(REAL)
    check("off: boot warm-up, health check and tool listing skip it", not mcp_client.co_server_de_dial(off_conn))
    zc._goi = real_goi
    try:
        await zc._goi(off_conn, "zalo_get_messages", {})
        check("off: a direct call says the account is off", False)
    except RuntimeError as e:
        check("off: a direct call says the account is off", "Ghi hội thoại" in str(e) or "Record" in str(e), e)
    zc.bat(REAL, True)
    check("on: the program is back", program() != "")
    zc.bat(REAL, False)
    zc._BOTS[REAL] = object()
    check("off with a bot on duty: the program is there for the bot", program() != "")
    zc._BOTS.pop(REAL)
    zc._goi, zc._ket_noi = fake_goi, lambda: [dict(CONN)]
    zc.ket_noi_theo_id = lambda cid: dict(CONN) if cid == "z1" else None

    # 6
    zc._BOTS["z1"] = object()
    check("a bot on duty needs every chat", zc.saved_groups("z1") is None
          and zc.may_save(None, {"external_chat_id": "u1", "chat_type": "private"}))
    zc._write_watch_list("z1")
    check("and toha-zalo is told so", watch() == ["dm:*", "group:*"], watch())
    zc._BOTS.pop("z1")
    zc._BOT_ROI["z1"] = time.time()
    check("a bot being saved again keeps its reading for a moment", zc.saved_groups("z1") is None)
    zc._BOT_ROI["z1"] = time.time() - zc.BOT_ROI_GIAY - 1
    check("CANARY: once the bot is gone nothing unticked is kept", zc.saved_groups("z1") == {})
    check("a private chat stays out even under a ticked id", not zc.may_save({"g1": 0.0}, {"external_chat_id": "g1", "chat_type": "private"})
          and zc.may_save({"g1": 0.0}, {"external_chat_id": "g1", "chat_type": "group"}))
    zc.stop()
    await asyncio.sleep(0.1)
    zc.start()          # TOHA restarted before the list was narrowed
    await asyncio.sleep(0.2)
    check("a start narrows a list left wide", watch() == [], watch())
    zc.stop()


asyncio.run(main())
check("the channel declares the picker, other channels do not",
      [s.id for s in channels.danh_sach() if s.nang_luc.get("chon_nhom")] == ["zalo_personal"])

print()
if _fails:
    print(f"{len(_fails)} check(s) failed")
    sys.exit(1)
print("all green")
