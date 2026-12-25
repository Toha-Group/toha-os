"""Contract tests locking every core upstream surface that TOHA OS extensions depend on.

Run after every upstream merge (`gop.py`) to detect breaking signature or schema drift immediately:
    python3 tests/python/test_toha_contracts.py
"""
from _paths import ROOT, SERVER  # noqa: E402,F401
import inspect
import os
import sys
import tempfile

os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-contracts-")

import aux_engine     # noqa: E402
import conversations  # noqa: E402
import git_brain      # noqa: E402
import packs_store    # noqa: E402
import plugins_host   # noqa: E402
import release_feed   # noqa: E402
import updater        # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


# 1. conversations.messages_after + SQLite schema
sig = inspect.signature(conversations.messages_after)
params = list(sig.parameters.keys())
check("conversations.messages_after keeps expected parameters",
      params[:4] == ["channel", "account_id", "external_chat_id", "after_id"] and "limit" in params,
      params)

with conversations._lock:
    conn = conversations._conn()
    conv_cols = {r["name"] for r in conn.execute("PRAGMA table_info(conversations)").fetchall()}
    msg_cols = {r["name"] for r in conn.execute("PRAGMA table_info(messages)").fetchall()}

check("conversations table keeps required columns",
      {"id", "channel_account_id", "external_chat_id", "chat_type", "title", "last_message_at"}.issubset(conv_cols),
      conv_cols)
check("messages table keeps required columns",
      {"id", "conversation_id", "external_message_id", "sender_name", "text", "metadata_json", "created_at"}.issubset(msg_cols),
      msg_cols)

# 2. plugins_host API and bundled toha-brain menu/route loading
ctx_methods = ("register_tool", "register_http", "on_unload", "register_hook")
for meth in ctx_methods:
    check(f"PluginContext exposes {meth}", hasattr(plugins_host.PluginContext, meth))

menu = plugins_host.ui_menu()
tb_menu = [m for m in menu if m.get("slug") == "toha-brain"]
check("plugins_host loads bundled toha-brain into bo_nao menu",
      len(tb_menu) == 1 and tb_menu[0].get("group") == "bo_nao", tb_menu)
lp, route = plugins_host.tim_http("toha-brain", "", "GET")
check("plugins_host exposes /ext/toha-brain/ route", lp is not None and route is not None)

# 3. git_brain locking and targeted commits
check("git_brain exposes BrainLock context manager",
      hasattr(git_brain, "BrainLock") and hasattr(git_brain.BrainLock, "__enter__") and hasattr(git_brain.BrainLock, "__exit__"))
check("git_brain exposes commit_paths and is_git_checkout",
      callable(getattr(git_brain, "commit_paths", None)) and callable(getattr(git_brain, "is_git_checkout", None)))

# 4. aux_engine model selection and tool stripping
for fn_name in ("main_spec", "swap", "strip_tools", "apply"):
    check(f"aux_engine exposes {fn_name}", callable(getattr(aux_engine, fn_name, None)))

# 5. updater, release_feed, packs_store
check("updater.release_source returns (url, branch) tuple pointing to Toha-Group/toha-os",
      updater.release_source() == ("https://github.com/Toha-Group/toha-os.git", "on-dinh"),
      updater.release_source())
check("release_feed.BASE points to Toha-Group/toha-os raw on-dinh",
      release_feed.BASE.startswith("https://raw.githubusercontent.com/Toha-Group/toha-os/on-dinh"),
      release_feed.BASE)
check("packs_store exposes STORE_MAC_DINH", isinstance(getattr(packs_store, "STORE_MAC_DINH", None), str))

if fails:
    print(f"FAILED ({len(fails)}): {fails}")
    sys.exit(1)
print("All TOHA contract tests passed.")
