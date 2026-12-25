"""Phase 2 decoupling checks: release addresses, paid key isolation, and branding footer."""
from _paths import ROOT, SERVER  # noqa: E402,F401
import os
import sys
import tempfile

os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-p2-")
os.environ.pop("TOHA_PACK_KEYS", None)

import pack_signing  # noqa: E402
import release_feed  # noqa: E402
import shop_switch   # noqa: E402
import toha_release  # noqa: E402
import updater       # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (f" [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


check("release_source points to Toha-Group/toha-os on-dinh",
      updater.release_source() == ("https://github.com/Toha-Group/toha-os.git", "on-dinh"),
      updater.release_source())
check("release_feed BASE points to raw.githubusercontent.com Toha-Group/toha-os on-dinh",
      release_feed.BASE == "https://raw.githubusercontent.com/Toha-Group/toha-os/on-dinh",
      release_feed.BASE)
check("toha_release matches updater",
      toha_release.release_source() == updater.release_source())

check("shop_switch is disabled by default", shop_switch.ENABLED is False)
check("paid_keys trusts no upstream key when shop_switch is disabled",
      pack_signing.paid_keys() == {}, pack_signing.paid_keys())

index_html = (ROOT / "dashboard" / "index.html").read_text(encoding="utf-8")
check("dashboard footer links to toha.vn and credits TOHA Group",
      'href="https://toha.vn"' in index_html and "by TOHA Group" in index_html)
check("dashboard footer has no Foundation credit",
      "by TOHA Foundation" not in index_html)

privacy_md = (ROOT / "PRIVACY.md").read_text(encoding="utf-8")
check("PRIVACY.md points to Toha-Group/toha-os",
      "github.com/Toha-Group/toha-os" in privacy_md and "git.tohaos.invalid" not in privacy_md)

if fails:
    print(f"FAILED ({len(fails)}): {fails}")
    sys.exit(1)
print("All phase2 decouple tests passed.")
