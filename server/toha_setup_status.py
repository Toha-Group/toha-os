"""The steps after installing TOHA OS (AI, Zalo, Group Brain, backup), each checked against what really works now."""
from __future__ import annotations

import json
import re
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
    saved = json.loads(path.read_text(encoding="utf-8"))
    if not saved.get("enabled", True) or not _plugin_on("toha-brain"):
        return False
    return any(g.get("enabled") and _brain_exists(str(g.get("brain") or "")) and _is_group(g)
               for g in (saved.get("groups") or {}).values())


def _plugin_on(slug: str) -> bool:
    import plugins_host
    return any(p.get("slug") == slug and p.get("enabled") for p in plugins_host.describe())


def _brain_exists(name: str) -> bool:
    """The rule of the plugin's `tb_runtime.brain_root`: a folder right inside BRAINS_DIR, "" is the default brain."""
    import default_brain
    base = default_brain.brains_dir_from_env()
    if not name:
        return default_brain.path(base).is_dir()
    return any(d.name == name and d.is_dir() for d in base.iterdir()) and not name.startswith(".")


def _is_group(entry: dict) -> bool:
    import conversations
    return conversations.chat_type_of(str(entry.get("channel") or ""), str(entry.get("account_id") or ""),
                                      str(entry.get("chat_id") or "")) == "group"


def _backup_linked(settings: dict) -> bool:
    import backup_github
    backup = settings.get("backup") or {}
    return bool(backup.get("enabled")) and backup_github.ready(backup)


def _backup_report(settings: dict) -> tuple[str, dict]:
    """(state, report) of the last sync: "none" when nothing ran, "unknown" when the report does not say where it went
    (written by 1.0.2 or older), "elsewhere" when it went to another repository or branch than the one chosen now, else
    "ok" or "failed". Read from the settings: drawing the page never calls GitHub."""
    backup = settings.get("backup") or {}
    report = backup.get("last_report") or {}
    if not report:
        return "none", {}
    if report.get("repo_url") and report["repo_url"] != backup.get("repo_url"):
        return "elsewhere", report
    branch = backup.get("branch") or "main"
    if not report.get("repo_url") or (not report.get("branch") and branch != "main"):
        return "unknown", report        # 1.0.2 wrote no branch, and "main" is where it goes unless told otherwise
    if (report.get("branch") or "main") != branch:
        return "elsewhere", report
    return ("ok" if report.get("ok") is True else "failed"), report


def _backup_ready(settings: dict) -> bool:
    """Done means the notes really reached the repository and branch chosen now, not that an address was typed in."""
    return _backup_linked(settings) and _backup_report(settings)[0] == "ok"


def _backup_hint(settings: dict) -> str:
    """What is missing once a repository is chosen, "" before that."""
    if not _check(_backup_linked, settings):
        return ""
    state, report = _backup_report(settings)
    t = localefmt.chu
    if state == "failed":
        error = re.sub(r"//[^/@\s]+@", "//", str(report.get("error") or "?"))      # never the sign-in inside an address
        return t(f"Lần sao lưu gần nhất bị lỗi: {error}. Xem lại ở trang Tự học.",
                 f"The last backup failed: {error}. Check it on the Self-learning page.")
    if state == "elsewhere":
        return t("Bạn đã đổi nơi sao lưu. Hãy bấm đồng bộ ở trang Tự học để sao lưu lần đầu vào nơi mới.",
                 "You changed where the backup goes. Press sync on the Self-learning page to back up to the new place.")
    if state == "unknown":
        return t("Chưa xác minh được bản sao lưu cũ nằm ở đâu. Chờ lần sao lưu kế tiếp, hoặc bấm đồng bộ ở trang Tự học.",
                 "It is not known where the old backup went. Wait for the next backup, or press sync on the Self-learning page.")
    return t("Đã chọn repo nhưng chưa sao lưu lần nào. Chờ lần chạy đầu, hoặc bấm đồng bộ ở trang Tự học.",
             "A repository is chosen but nothing has been backed up yet. Wait for the first run, or press sync "
             "on the Self-learning page.")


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
         "hint": _backup_hint(settings) or t("Ghi chú chỉ nằm trên máy này. Vào trang Tự học, bật sao lưu lên một repo GitHub riêng tư.",
                   "Your notes exist only on this machine. Open the Self-learning page and turn on backup to a private "
                   "GitHub repository.")},
    ]
    done = sum(1 for item in items if item["done"])
    return {"ready": done == len(items), "done": done, "total": len(items), "items": items}
