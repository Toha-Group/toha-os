"""TOHA OS sells nothing, counts nothing and asks for no star (2026-12-25).

    python tests/run.py no_shop      (no network: every way out is replaced by one that records)

With the shipped switches (shop_switch.ENABLED False, install_ping off):
1. the Store list holds no paid pack, neither the built-in one nor one the index marks `paid`; free packs stay;
2. the owner's menu has no locked item, even when the index lists the pack;
3. a purchase email, a mailed code, a move token and a handoff never leave the machine, and no activation code is saved;
   an old code can still be cleared;
4. an installed paid pack is not looked up for updates, and its signature check still stands;
5. the page loads no star prompt and the count has no address.
"""
from _paths import ROOT, SERVER  # noqa: E402,F401
import asyncio
import os
import sys
import tempfile

os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-no-shop-")

import httpx                               # noqa: E402
from fastapi import FastAPI                # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
import config                              # noqa: E402
import install_ping                        # noqa: E402
import license_signin                      # noqa: E402
import locked_slots                        # noqa: E402
import packs_fetch                         # noqa: E402
import packs_store                         # noqa: E402
import paid_packs                          # noqa: E402
import shop_switch                         # noqa: E402
from routes import packs as packs_routes   # noqa: E402

_fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f"  [{str(extra)[:300]}]" if extra and not cond else ""))
    if not cond:
        _fails.append(name)


calls = []


def _record(request):
    calls.append(str(request.url))
    return httpx.Response(200, json={"ok": True})


async def _fetch(url, *a, **k):
    calls.append(str(url))
    raise packs_fetch.LoiTai("test: no network")


license_signin._TRANSPORT = httpx.MockTransport(_record)
packs_fetch.tai = _fetch

check("the shipped switch is off", shop_switch.ENABLED is False)

FREE = packs_store._lam_sach({"id": "acme.free", "name": "Free", "version": "1.0.0"})
SOLD = packs_store._lam_sach({"id": "acme.sold", "name": "Sold", "version": "1.0.0",
                              "paid": {"product": "acme.sold", "buy_url": "https://" + packs_store.PAID_BUY_HOST + "/buy"}})
BUSINESS = packs_store._lam_sach({"id": "toha.business", "name": "B", "version": "1.0.0",
                                  "paid": {"product": "toha.business"}})
check("the test's paid entry really is paid", SOLD["paid"].get("product") == "acme.sold" and SOLD["paid"]["buy_url"])

# ---- 1. the Store ----
got = asyncio.run(paid_packs.merge([FREE, SOLD, BUSINESS], refresh=True))
check("1. only the free pack is left", [g["id"] for g in got] == ["acme.free"], got)
check("1. an empty index adds no built-in paid card", asyncio.run(paid_packs.merge([])) == [])


async def _index(**k):
    return {"ok": True, "packs": [dict(FREE), dict(SOLD)]}


packs_store.lay = _index
app = FastAPI()
app.include_router(packs_routes._make_router())


class _Deps:
    def __getattr__(self, name):
        return (lambda *a, **k: True) if name == "co_phien" else (lambda *a, **k: None)


packs_routes._DEPS = _Deps()
packs_routes._id_app_dang_cap = lambda: set()
packs_routes._connector_cua_app = lambda: []
client = TestClient(app)
r = client.get("/packs/store").json()
check("1. GET /packs/store shows the free pack only", [g["id"] for g in r["packs"]] == ["acme.free"], r)
check("1. ...and hands the page no install id", "install_id" not in r)

# ---- 2. the menu ----
check("2. no locked item", locked_slots.locked([], packs=[BUSINESS]) == [] and locked_slots.locked([]) == [])

# ---- 3. nothing typed for a purchase leaves ----
for step, body in (("start", {"email": "someone@example.com"}), ("verify", {"email": "someone@example.com", "code": "123456"}),
                   ("move", {"move_token": "a" * 32}), ("handoff", {"nonce": "a" * 32})):
    r = client.post("/packs/license-signin/" + step, json=body).json()
    check(f"3. sign-in step {step} is refused", r.get("ok") is False, r)
r = client.post("/packs/license-code", json={"code": "JB-AB12-CD34"})
check("3. an activation code is refused and not saved", r.status_code == 400 and not packs_fetch.cloud_code(), r.text)
packs_fetch.save_cloud_code("JB-AB12-CD34")
r = client.post("/packs/license-code", json={"code": ""})
check("3. an old code can still be cleared", r.status_code == 200 and not packs_fetch.cloud_code(), r.text)

# ---- 4. updates and signatures ----
packs_fetch.save_cloud_code("JB-AB12-CD34")
check("4. no update lookup for an installed paid pack",
      asyncio.run(paid_packs.update_entries([], {"toha.business": {"version": "0.1.0"}})) == [])
packs_fetch.save_cloud_code("")
import pack_signing  # noqa: E402
paid, entry = asyncio.run(paid_packs.install_entry({"id": "toha.business"}, "https://example.invalid/x.zip", []))
check("4. such a pack still counts as paid, so it still needs a valid signature",
      paid and not pack_signing.check_paid({"id": "toha.business", "version": "1.0.0"}, entry, "", []).get("ok"))

# ---- 5. star prompt and count ----
index = (ROOT / "dashboard" / "index.html").read_text(encoding="utf-8")
check("5. the page loads no star prompt", "star-nudge" not in index)
check("5. the count is off and has no address", install_ping.PING_URL == "" and config._DEFAULT.get("install_ping") is False)
os.environ.pop(install_ping.ENV_URL, None)
check("5. a start and a turn send nothing", install_ping.poke("start") is False and install_ping.poke("activity") is False)

check("nothing left the machine in this whole file", calls == [], calls)
print()
if _fails:
    print(f"{len(_fails)} FAILED: " + ", ".join(_fails))
    sys.exit(1)
print("All no_shop tests passed.")
