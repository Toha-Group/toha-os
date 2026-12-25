"""A tool hidden by the hub's lazy tier still answers when the model calls it by name (2026-11-19).

Real case: with lazy on, `toha_team` sat behind `toha_search_tools`. The prompt tells the model to use `toha_team`,
so it called it by name, and the hub answered "ERROR: tool 'toha_team' không tồn tại". Asked why, the model blamed
having too many tools. The tool was there the whole time.

    python tests/run.py lazy_direct_call      (no network)
"""
from _paths import ROOT, SERVER  # noqa: E402,F401
import asyncio
import os
import sys
import tempfile

os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-lazy-direct-")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import mcp_client  # noqa: E402
import mcp_hub  # noqa: E402

_fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  [" + str(extra) + "]") if extra and not cond else ""))
    if not cond:
        _fails.append(name)


def run(c):
    return asyncio.run(c)


VAULT = tempfile.mkdtemp(prefix="toha-lazy-direct-vault-")
tools, route = run(mcp_hub.discover_all("full", vault_root=VAULT, force_refresh=True, force_lazy=True))
shown = {t["fn"] for t in tools}
check("lazy on: toha_team is hidden behind the search tool", "toha_team" not in shown and mcp_hub._LAZY_RUN in shown)
check("lazy on: toha_team is not in the visible route", "toha_team" not in route)

out = str(run(mcp_client.call_route(route, "toha_team", {"op": "list"})))
check("calling toha_team by name reaches the tool, not 'không tồn tại'", "không tồn tại" not in out, out[:200])

out = str(run(mcp_client.call_route(route, "khong_co_tool_nay", {})))
check("a name that really is missing still errors", out.startswith("ERROR"), out[:200])
check("...and points the model at the search tool", mcp_hub._LAZY_SEARCH in out, out[:200])

out = str(run(mcp_client.call_route(route, mcp_hub._LAZY_RUN, {"name": mcp_hub._LAZY_RUN})))
check("toha_run_tool cannot call itself through the fallback", out.startswith("ERROR"), out[:200])

# A customer-facing bot never reaches an owner-only tool, by name or through the lazy tier.
_t, route_b = run(mcp_hub.discover_all("full", vault_root=VAULT, force_refresh=True, force_lazy=True, for_bot=True))
out = str(run(mcp_client.call_route(route_b, "toha_team", {"op": "list"})))
check("a bot calling toha_team by name is still refused", out.startswith("ERROR"), out[:200])

# A workflow with an allowlist gets no lazy tier, so a name outside the list has no back door.
_t, route_w = run(mcp_hub.discover_all("full", vault_root=VAULT, force_refresh=True, force_lazy=True,
                                       tool_allowlist=["toha_read_file"]))
out = str(run(mcp_client.call_route(route_w, "toha_team", {"op": "list"})))
check("an allowlisted workflow cannot reach a tool outside its list", out.startswith("ERROR"), out[:200])

# The menu names what the toha group holds, so a model looking for team chats knows to search there.
menu = mcp_hub._connector_menu([{"fn": "toha_team", "server": "toha", "namespace": "toha"}])
check("the lazy menu says the toha group holds team chats", "nhóm chat" in menu, menu)

print()
if _fails:
    print("FAILED (%d): %s" % (len(_fails), ", ".join(_fails)))
    sys.exit(1)
print("ALL PASS")
