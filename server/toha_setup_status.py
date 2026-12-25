"""Post-install readiness checklist: AI, Zalo, Group Brain, and Brain Backup status."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Optional


def _has_ai_configured(settings: dict) -> bool:
    model = settings.get("model") or {}
    if model.get("anthropic_api_key") or model.get("openai_api_key") or model.get("gemini_api_key") or model.get("openrouter_api_key") or model.get("groq_api_key"):
        return True
    if model.get("claude_oauth_token") or settings.get("setup_provider"):
        return True
    main = model.get("main") or {}
    return bool(main.get("provider"))


def _has_zalo_connected() -> bool:
    try:
        import zalo_personal_channel
        return bool(zalo_personal_channel.tai_khoan())
    except Exception:
        return False


def _has_group_brain_enabled(state_dir: Path) -> bool:
    cfg_path = state_dir / "plugins-data" / "toha-brain" / "config.json"
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        groups = data.get("groups") or {}
        return any(bool(g.get("enabled")) for g in groups.values() if isinstance(g, dict))
    except (OSError, ValueError):
        return False


def _has_brain_backup(brain_root: Optional[Path]) -> bool:
    if not brain_root or not brain_root.is_dir():
        return False
    if not (brain_root / ".git").exists():
        return False
    try:
        res = subprocess.run(
            ["git", "-C", str(brain_root), "remote"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return res.returncode == 0 and bool(res.stdout.strip())
    except Exception:
        return False


def evaluate(
    *,
    settings: Optional[dict] = None,
    state_dir: Optional[Path] = None,
    brain_root: Optional[Path] = None,
    lang: str = "vi",
) -> dict:
    """Return structured 4-step post-install readiness checklist with VI/EN copy."""
    if settings is None:
        try:
            import config
            settings = config.read_settings() or {}
        except Exception:
            settings = {}
    if state_dir is None:
        try:
            import config
            state_dir = Path(config.STATE_DIR)
        except Exception:
            state_dir = Path(os.getenv("TOHA_STATE_DIR", Path.home() / ".toha-state"))
    if brain_root is None:
        cand = Path(os.getenv("BRAINS_DIR", Path(__file__).resolve().parent.parent / "brains")) / "Brain Default"
        brain_root = cand if cand.is_dir() else None

    is_en = str(lang or "vi").lower().startswith("en")
    ai_ok = _has_ai_configured(settings)
    zalo_ok = _has_zalo_connected()
    gb_ok = _has_group_brain_enabled(state_dir)
    backup_ok = _has_brain_backup(brain_root)

    items = [
        {
            "id": "ai",
            "done": ai_ok,
            "title": "AI model connected" if is_en else "Da ket noi AI",
            "hint": (
                "Open Models page to sign in to Claude, ChatGPT, Gemini, or an API key."
                if is_en else
                "Vao trang Models de dang nhap Claude, ChatGPT, Gemini hoac nhap API key."
            ),
        },
        {
            "id": "zalo",
            "done": zalo_ok,
            "title": "Zalo connected" if is_en else "Da ket noi Zalo",
            "hint": (
                "Connect a secondary Zalo account via QR on the Channels page."
                if is_en else
                "Ket noi tai khoan Zalo phu bang ma QR trong trang Kenh."
            ),
        },
        {
            "id": "group_brain",
            "done": gb_ok,
            "title": "Group Brain active" if is_en else "Bo nao nhom dang bat",
            "hint": (
                "Turn on at least one Zalo or Telegram group below to archive into Obsidian."
                if is_en else
                "Bat it nhat mot nhom Zalo hoac Telegram ben duoi de tu luu vao Obsidian."
            ),
        },
        {
            "id": "backup",
            "done": backup_ok,
            "title": "Brain backup configured" if is_en else "Da bat sao luu bo nao",
            "hint": (
                "Your notes live on this machine. Connect a private GitHub backup repo under Auto-Learn."
                if is_en else
                "Ghi chu nam tren may cua ban. Nen bat dong bo len repo GitHub rieng tu o trang Tu hoc."
            ),
        },
    ]
    done_count = sum(1 for it in items if it["done"])
    return {
        "ok": True,
        "ready": done_count == len(items),
        "done": done_count,
        "total": len(items),
        "items": items,
    }
