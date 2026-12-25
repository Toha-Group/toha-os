"""Phase 6 checks: all 5 TOHA course session skills are present, bilingual, synced, and gated."""
from _paths import ROOT, SERVER  # noqa: E402,F401
import os
import sys
import tempfile
from pathlib import Path

os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-p6-")

import system_sync  # noqa: E402
import yaml         # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


SLUGS = (
    "toha-s1-agent-map",
    "toha-s2-ceo-brief",
    "toha-s3-sales-cs",
    "toha-s4-marketing",
    "toha-s5-autonomous-ops",
)

skills_dir = ROOT / ".claude" / "skills"
for slug in SLUGS:
    sdir = skills_dir / slug
    skill_md = sdir / "SKILL.md"
    demo_md = sdir / "sample-demo.md"
    check(f"{slug}: SKILL.md and sample-demo.md exist", skill_md.is_file() and demo_md.is_file())
    if not skill_md.is_file():
        continue
    raw = skill_md.read_text(encoding="utf-8")
    check(f"{slug}: contains no em dash (U+2014)", "\u2014" not in raw)
    parts = raw.split("---", 2)
    fm = yaml.safe_load(parts[1]) if len(parts) >= 3 else {}
    check(f"{slug}: has VI + EN metadata",
          bool(fm.get("name")) and bool(fm.get("name_en")) and bool(fm.get("description")) and bool(fm.get("description_en")),
          fm)
    check(f"{slug}: includes response-language rule and human approval boundary",
          "Use the selected response language" in raw and ("approval" in raw.lower()), slug)

# Verify system_sync mirrors all 5 skills into a fresh brain automatically
tmp_brain = Path(tempfile.mkdtemp(prefix="toha-p6-brain-"))
system_sync.sync_brain(tmp_brain)
for slug in SLUGS:
    check(f"{slug}: synced into fresh brain skills/",
          (tmp_brain / "skills" / slug / "SKILL.md").is_file())

if fails:
    print(f"FAILED ({len(fails)}): {fails}")
    sys.exit(1)
print("All phase6 5-session skill tests passed.")
