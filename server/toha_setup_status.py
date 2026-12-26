"""The steps after installing TOHA OS (AI, Zalo, Group Brain, backup), each checked against what really works now."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import localefmt


def _ai_ready(settings: dict) -> bool:
    """An AI is signed in, or has a key. `model.main` proves nothing: a fresh install already names Claude there."""
    import aux_engine
    if aux_engine.CONNECTED_IDS is None:
        return False
    # The Models list counts Claude Code as connected without asking it (it has no key to look at), so ask the CLI.
    if any(card != aux_engine.CLAUDE for card in aux_engine.CONNECTED_IDS(settings) or []):
        return True
    import claude_cli
    return bool(claude_cli.auth_status().get("connected"))


def _zalo_ready(settings: dict) -> bool:
    """A Zalo account may be read (a group is ticked, or a bot answers on it) and its last read worked. An expired
    sign-in keeps the ticked groups, so those alone prove nothing."""
    import zalo_personal_channel as zalo
    return any(zalo.saved_groups(account["id"]) != {} and not account["loi"] and (account["lan_cuoi"] or account["push"])
               for account in zalo.tai_khoan())


def _zalo_error() -> str:
    """Why reading Zalo fails now, "" when it does not."""
    try:
        import zalo_personal_channel as zalo
        return next((account["loi"] for account in zalo.tai_khoan() if account["loi"]), "")
    except Exception:  # noqa: BLE001 - the usual hint is shown instead
        return ""


def _group_brain_ready(settings: dict) -> bool:
    import config
    path = Path(config.STATE_DIR) / "plugins-data" / "toha-brain" / "config.json"
    if not path.is_file():
        return False
    groups = json.loads(path.read_text(encoding="utf-8")).get("groups") or {}
    return any(g.get("enabled") for g in groups.values())


def _backup_ready(settings: dict) -> bool:
    import backup_github
    backup = settings.get("backup") or {}
    return bool(backup.get("enabled")) and backup_github.ready(backup)


def _check(probe, settings: dict) -> bool:
    try:
        return bool(probe(settings))
    except Exception as e:  # noqa: BLE001 - a step that cannot be checked is not done, and the page still opens
        print(f"[setup status] {probe.__name__}: {type(e).__name__}: {e}", file=sys.stderr)
        return False


def evaluate(settings: Optional[dict] = None) -> dict:
    """{"ready", "done", "total", "items": [{"id", "done", "title", "hint"}]} in the language of whoever is looking."""
    if settings is None:
        import config
        settings = config.read_settings() or {}
    t = localefmt.chu
    items = [
        {"id": "ai", "done": _check(_ai_ready, settings),
         "title": t("Kết nối AI", "Connect an AI"),
         "hint": t("Vào trang Models, đăng nhập Claude, ChatGPT, Gemini hoặc nhập khóa API.",
                   "Open the Models page and sign in to Claude, ChatGPT or Gemini, or enter an API key.")},
        {"id": "zalo", "done": _check(_zalo_ready, settings),
         "title": t("Kết nối Zalo và chọn nhóm", "Connect Zalo and choose groups"),
         "hint": _zalo_error() or t("Quét mã QR bằng số Zalo phụ ở trang Ứng dụng, rồi bật Ghi hội thoại và tích nhóm ở trang Chatbot.",
                   "Scan the QR code with a secondary Zalo number on the Apps page, then turn on recording and tick groups "
                   "on the Chatbot page.")},
        {"id": "group_brain", "done": _check(_group_brain_ready, settings),
         "title": t("Bật Bộ não nhóm", "Turn on Group Brain"),
         "hint": t("Bật ít nhất một nhóm ở danh sách bên dưới để ghi vào Obsidian.",
                   "Turn on at least one group in the list below to write it into Obsidian.")},
        {"id": "backup", "done": _check(_backup_ready, settings),
         "title": t("Sao lưu bộ não", "Back up your brain"),
         "hint": t("Ghi chú chỉ nằm trên máy này. Vào trang Tự học, bật sao lưu lên một repo GitHub riêng tư.",
                   "Your notes exist only on this machine. Open the Self-learning page and turn on backup to a private "
                   "GitHub repository.")},
    ]
    done = sum(1 for item in items if item["done"])
    return {"ready": done == len(items), "done": done, "total": len(items), "items": items}
