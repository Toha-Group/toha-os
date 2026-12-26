"""Phase 7 checks: installer links, privacy parity, AI install guide, and post-install readiness."""
from _paths import ROOT, SERVER  # noqa: E402,F401
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-p7-")

import toha_setup_status  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


for rel in (
    "packaging/macos/get-toha.sh",
    "packaging/windows/get-toha.ps1",
    "packaging/windows/toha-setup.iss",
    "packaging/windows/before-install.vi.txt",
    "packaging/windows/before-install.en.txt",
):
    text = (ROOT / rel).read_text(encoding="utf-8")
    check(f"{rel} points to Toha-Group/toha-os (no tohaos.invalid)",
          "Toha-Group/toha-os" in text and "git.tohaos.invalid" not in text)

for rel in ("packaging/windows/before-install.vi.txt", "packaging/windows/before-install.en.txt"):
    text = (ROOT / rel).read_text(encoding="utf-8").lower()
    check(f"{rel} does not claim daily install ping",
          "random install id" not in text and "mã ngẫu nhiên" not in text)

guide = (ROOT / "CAI-DAT-CHO-AI.md").read_text(encoding="utf-8")
check("CAI-DAT-CHO-AI.md documents Group Brain and backup step",
      "Bộ não nhóm" in guide and "GitHub" in guide)

# The steps after installing (toha_setup_status): every "done" must be true on the machine, not only in a setting.
import aux_engine  # noqa: E402
import claude_cli  # noqa: E402
import config  # noqa: E402
import localefmt  # noqa: E402
import zalo_personal_channel as zalo  # noqa: E402

FRESH = {"model": {"main": {"provider": "anthropic-cli", "model": ""}}, "backup": {"enabled": False, "repo_url": ""}}


def steps(settings):
    return {it["id"]: it["done"] for it in toha_setup_status.evaluate(settings)["items"]}


aux_engine.CONNECTED_IDS = lambda cfg: ["anthropic-cli"]     # what the app answers with nobody signed in
claude_cli.auth_status = lambda: {"connected": False}
zalo.tai_khoan = lambda: []
check("a fresh install shows 0 of 4, though its settings already name Claude", not any(steps(FRESH).values()), steps(FRESH))
claude_cli.auth_status = lambda: {"connected": True}
check("Claude signed in: the AI step is done", steps(FRESH)["ai"] is True)
claude_cli.auth_status = lambda: {"connected": False}
aux_engine.CONNECTED_IDS = lambda cfg: ["anthropic-cli", "openai-oauth"]
check("another AI signed in: the AI step is done", steps(FRESH)["ai"] is True)

READING = {"id": "z1", "loi": "", "lan_cuoi": 1.0, "push": False}
zalo.tai_khoan = lambda: [READING]
zalo.saved_groups = lambda conn: {}
check("Zalo connected but recording off or no group ticked: not done", steps(FRESH)["zalo"] is False)
zalo.saved_groups = lambda conn: {"g1": 1.0}
check("a ticked group: done", steps(FRESH)["zalo"] is True)
zalo.tai_khoan = lambda: [{**READING, "loi": "phiên Zalo hết hạn"}]
expired = next(it for it in toha_setup_status.evaluate(FRESH)["items"] if it["id"] == "zalo")
check("a group is ticked but the Zalo sign-in expired: not done, and the hint says why",
      expired["done"] is False and expired["hint"] == "phiên Zalo hết hạn", expired)
zalo.tai_khoan = lambda: [{**READING, "lan_cuoi": 0}]
check("nothing was read since the app started: not done yet", steps(FRESH)["zalo"] is False)
zalo.tai_khoan = lambda: [READING]
zalo.saved_groups = lambda conn: None
check("a bot answers on the account: done", steps(FRESH)["zalo"] is True)

plugin_config = Path(config.STATE_DIR) / "plugins-data" / "toha-brain" / "config.json"
plugin_config.parent.mkdir(parents=True)
plugin_config.write_text(json.dumps({"groups": {"g1": {"enabled": False}}}), encoding="utf-8")
check("Group Brain with every group off: not done", steps(FRESH)["group_brain"] is False)
plugin_config.write_text(json.dumps({"groups": {"g1": {"enabled": True}}}), encoding="utf-8")
check("one group on: done", steps(FRESH)["group_brain"] is True)

linked = {"enabled": True, "repo_url": "https://github.com/example/notes.git", "token": "test-value"}
check("backup linked and on: done", steps({**FRESH, "backup": linked})["backup"] is True)
check("backup linked but switched off: not done", steps({**FRESH, "backup": {**linked, "enabled": False}})["backup"] is False)


def broken():
    raise RuntimeError("no answer")


zalo.tai_khoan = broken
check("a step that cannot be checked is not done, and the rest still answer",
      steps(FRESH)["zalo"] is False and steps(FRESH)["group_brain"] is True)
for lang, title in (("vi", "Kết nối AI"), ("en", "Connect an AI")):
    localefmt.dat_ngon_ngu_yeu_cau(lang)
    check(f"the steps are written in the language of the reader ({lang})",
          toha_setup_status.evaluate(FRESH)["items"][0]["title"] == title)

if fails:
    print(f"FAILED ({len(fails)}): {fails}")
    sys.exit(1)
print("All phase7 release readiness tests passed.")
