"""Phase 7 checks: installer links, privacy parity, AI install guide, and post-install readiness."""
from _paths import ROOT, SERVER  # noqa: E402,F401
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-p7-")
os.environ["BRAINS_DIR"] = tempfile.mkdtemp(prefix="toha-p7-brains-")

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
check("the guide checks the install with an address that still answers once an account exists",
      "http://localhost:7777/auth/status" in guide and "needs_setup" in guide and "curl -s http://localhost:7777/version" not in guide)
bootstrap = (ROOT / "packaging/windows/bootstrap.ps1").read_text(encoding="utf-8")
finish = bootstrap[bootstrap.index("function Finish("):]
failed_part, done_part = finish[:finish.index("exit $code")].split("} else {")
check("the Windows log gets the closing line before it is closed",
      failed_part.index('Err "Cai dat chua xong') < failed_part.index("Stop-Transcript")
      and done_part.index('Ok "Xong.') < done_part.index("Stop-Transcript"))

# The steps after installing (toha_setup_status): every "done" must be true on the machine, not only in a setting.
import aux_engine  # noqa: E402
import claude_cli  # noqa: E402
import config  # noqa: E402
import conversations  # noqa: E402
import localefmt  # noqa: E402
import plugins_host  # noqa: E402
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


def group_on(brain="Brain Default", chat="-100", **more):
    entry = {"enabled": True, "channel": "telegram", "account_id": "a", "chat_id": chat, "brain": brain}
    plugin_config.write_text(json.dumps({**more, "groups": {"g1": entry}}), encoding="utf-8")
    return steps(FRESH)["group_brain"]


(Path(os.environ["BRAINS_DIR"]) / "Brain Default").mkdir(parents=True, exist_ok=True)
for chat, kind in (("-100", "group"), ("55", "private")):
    conversations.ghi_su_kien({"channel": "telegram", "account_id": "a", "external_chat_id": chat, "chat_type": kind,
                               "external_message_id": "1", "sender_type": "customer", "sender_id": "u", "text": "x"})
check("one group on: done", group_on() is True)
check("...with the default brain left unnamed: done", group_on(brain="") is True)
check("...but Group Brain itself switched off: not done", group_on(enabled=False) is False)
check("...but its brain folder is gone: not done", group_on(brain="Khong Con") is False)
check("...a name that leaves the brains folder: not done", group_on(brain="..") is False)
check("...but the chat is a private one: not done", group_on(chat="55") is False)
plugins_host.set_enabled("toha-brain", False)
check("...but the plugin is off: not done", group_on() is False)
plugins_host.set_enabled("toha-brain", True)
check("the plugin on again: done", group_on() is True)

linked = {"enabled": True, "repo_url": "https://github.com/example/notes.git", "token": "test-value"}
def backup_item(**more):
    return next(it for it in toha_setup_status.evaluate({**FRESH, "backup": {**linked, **more}})["items"] if it["id"] == "backup")


OK_REPORT = {"ok": True, "repo_url": linked["repo_url"]}
check("backup linked but nothing sent yet: not done, and the hint says it waits for the first run",
      backup_item()["done"] is False and backup_item()["hint"] != toha_setup_status.evaluate(FRESH)["items"][3]["hint"], backup_item())
check("the last backup reached GitHub: done", backup_item(last_report=OK_REPORT)["done"] is True)
failed_backup = backup_item(repo_url="abc", last_report={"ok": False, "repo_url": "abc", "error": "không thấy repo"})
check("a repository that does not exist: not done, and the hint says why",
      failed_backup["done"] is False and "không thấy repo" in failed_backup["hint"], failed_backup)
check("the address changed after the last good backup: not done", backup_item(repo_url="https://github.com/example/other",
                                                                          last_report=OK_REPORT)["done"] is False)
# Which place the last report speaks of (Codex on 1.0.2, M2): only the repository and branch chosen now count.
other = "https://github.com/example/other"
hints = {}
for name, more, done in (
        ("a report that does not say where it went", {"last_report": {"ok": True}}, False),
        ("...also after another repository was chosen", {"repo_url": other, "last_report": {"ok": True}}, False),
        ("another repository", {"repo_url": other, "last_report": {**OK_REPORT, "branch": "main"}}, False),
        ("another branch of the same repository", {"branch": "khac", "last_report": {**OK_REPORT, "branch": "main"}}, False),
        ("a report by 1.0.2 has no branch, and the branch chosen now is not the usual one", {"branch": "khac", "last_report": OK_REPORT}, False),
        ("the same repository and branch", {"branch": "khac", "last_report": {**OK_REPORT, "branch": "khac"}}, True),
        ("a failure at the old place", {"repo_url": other, "last_report": {"ok": False, "repo_url": linked["repo_url"], "error": "LOI-CU"}}, False),
        ("nothing sent yet", {}, False)):
    item = backup_item(**more)
    hints[name] = item["hint"]
    check(f"backup, {name}: {'done' if done else 'not done'}", item["done"] is done, item)
check("...each case says what to do next", hints["another repository"] == hints["another branch of the same repository"]
      and "đổi nơi sao lưu" in hints["another repository"] and "Chưa xác minh" in hints["a report that does not say where it went"]
      and "chưa sao lưu lần nào" in hints["nothing sent yet"] and "LOI-CU" not in hints["a failure at the old place"], hints)
check("...and an error never shows the sign-in inside an address", "KHOA-GIA" not in backup_item(last_report={
    "ok": False, "repo_url": linked["repo_url"], "error": "fatal: https://x:KHOA-GIA@github.com/a/b not found"})["hint"])
linked["last_report"] = OK_REPORT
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
