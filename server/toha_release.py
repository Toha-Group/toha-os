"""Single source of truth for TOHA OS release and update addresses."""
from __future__ import annotations

REPO_URL = "https://github.com/Toha-Group/toha-os.git"
RELEASE_BRANCH = "on-dinh"
RAW_BASE = f"https://raw.githubusercontent.com/Toha-Group/toha-os/{RELEASE_BRANCH}"
HOMEPAGE = "https://toha.vn"


def release_source() -> tuple[str, str]:
    """Return the (git_remote_url, branch) used by the updater."""
    return REPO_URL, RELEASE_BRANCH
