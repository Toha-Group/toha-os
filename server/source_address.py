"""One address for TOHA's own code and files: git.tohaos.invalid (0.685.0).

git.tohaos.invalid answers from GitHub, then GitLab, then a Cloudflare R2 copy, so TOHA keeps working when one provider
is down or locks the account. Connections saved before the move, and Store packs built before it, still carry the old
GitHub addresses of TOHA's own repositories; `rewrite` turns those into git.tohaos.invalid ones when a connector starts,
so nothing has to be reinstalled. Other people's GitHub addresses are left alone.
"""
import re

BASE = "https://git.tohaos.invalid"
_PREFIXES = (
    ("https://raw.githubusercontent.com/toha-group/toha-os/main/", BASE + "/toha-os/raw/"),
    ("https://raw.githubusercontent.com/toha-group/toha-store/main/", BASE + "/toha-store/raw/"),
)
_TAG_ARCHIVE = re.compile(r"https://codeload\.github\.com/toha-group/(toha-[a-z0-9-]+)/tar\.gz/refs/tags/"
                          r"(v?[0-9A-Za-z._-]+)")


def rewrite(value):
    """`value` with every old GitHub address of a TOHA repository replaced; anything else comes back unchanged."""
    if not isinstance(value, str) or "github" not in value:
        return value
    for old, new in _PREFIXES:
        value = value.replace(old, new)
    return _TAG_ARCHIVE.sub(lambda m: f"{BASE}/{m.group(1)}/archive/{m.group(2)}.tar.gz", value)
