"""Phase 3 checks: TOHA blue brand palette, blue star icons, and unified VI/EN system language."""
from _paths import ROOT, SERVER  # noqa: E402,F401
import json
import os
import re
import sys
import tempfile

os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-p3-")

import config  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


BRAND_ORANGE = {"#fd6100", "#e85d1f", "#ff7a3c", "#ff6b2b", "#c2410c", "#b4430d"}
HEX_RE = re.compile(r"#[0-9a-fA-F]{6}\b")

hits = []
dash = ROOT / "dashboard"
for p in dash.rglob("*"):
    if not p.is_file() or p.suffix not in (".css", ".js", ".html", ".svg"):
        continue
    if any(part in ("docs", "logos", "vendor", "node_modules") for part in p.relative_to(dash).parts):
        continue
    for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        for hx in HEX_RE.findall(line):
            if hx.lower() in BRAND_ORANGE:
                hits.append(f"{p.relative_to(ROOT)}:{lineno}:{hx}")

check("no legacy brand orange hex remains in dashboard", not hits, hits[:10])

style_css = (dash / "style.css").read_text(encoding="utf-8").lower()
for token in ("#127ce0", "#0f6ac2", "#0b5cad", "#7dbcf7", "#e8f1fb", "#0f1729"):
    check(f"style.css contains TOHA token {token}", token in style_css)

logo_svg = (dash / "logo.svg").read_text(encoding="utf-8").lower()
check("logo.svg uses TOHA blue fill #127ce0", "#127ce0" in logo_svg)

manifest = json.loads((dash / "manifest.json").read_text(encoding="utf-8"))
check("manifest theme_color is #127ce0", manifest.get("theme_color", "").lower() == "#127ce0", manifest.get("theme_color"))

pet_js = (dash / "pet.js").read_text(encoding="utf-8")
check("pet.js default palette is toha blue", 'palette: "toha"' in pet_js and 'color: "#127ce0"' in pet_js)

setup_js = (dash / "setup.js").read_text(encoding="utf-8")
check("setup.js defaults new installs to Vietnamese", 'init("vi")' in setup_js)
check("setup.js unifies output_language to interface", 'output_language: "interface"' in setup_js)

check("config default locale sets output_language to interface",
      config._DEFAULT["locale"].get("output_language") == "interface")

vi = json.loads((dash / "i18n" / "vi.json").read_text(encoding="utf-8"))
en = json.loads((dash / "i18n" / "en.json").read_text(encoding="utf-8"))
for key in ("pet.color.toha", "settings.ui_lang.title", "settings.ui_lang.hint"):
    check(f"i18n key {key} present in both vi and en", key in vi and key in en)

if fails:
    print(f"FAILED ({len(fails)}): {fails}")
    sys.exit(1)
print("All phase3 brand and language tests passed.")
