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

# Readiness evaluator
tmp_state = Path(tempfile.mkdtemp(prefix="toha-ready-"))
empty = toha_setup_status.evaluate(settings={}, state_dir=tmp_state, brain_root=tmp_state / "none", lang="en")
check("empty install shows 0/4 ready with 4 items",
      empty["ok"] and not empty["ready"] and empty["done"] == 0 and empty["total"] == 4, empty)

cfg_dir = tmp_state / "plugins-data" / "toha-brain"
cfg_dir.mkdir(parents=True)
(cfg_dir / "config.json").write_text(json.dumps({"groups": {"g1": {"enabled": True}}}), encoding="utf-8")
partial = toha_setup_status.evaluate(
    settings={"model": {"anthropic_api_key": "sk-test"}},
    state_dir=tmp_state,
    brain_root=tmp_state / "none",
    lang="vi",
)
by_id = {it["id"]: it["done"] for it in partial["items"]}
check("evaluator detects AI and Group Brain active",
      by_id["ai"] is True and by_id["group_brain"] is True and by_id["backup"] is False, by_id)

if fails:
    print(f"FAILED ({len(fails)}): {fails}")
    sys.exit(1)
print("All phase7 release readiness tests passed.")
