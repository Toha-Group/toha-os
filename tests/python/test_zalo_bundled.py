"""Zalo đi kèm app: chương trình `third_party/toha-zalo` và plugin `zalo-extras`.

    python tests/run.py zalo_bundled      (không mạng, không đăng nhập Zalo; phần chạy thật cần Node.js 20+)

Bốn chỗ dễ hỏng:
  1. sửa `src/` hoặc thư viện mà quên đóng gói lại, hay số bản lệch với chỗ ghim `CLI_PACKAGE`;
  2. một trong ba đường (kết nối, quét QR, lệnh lẻ) lại đi tải gói từ mạng;
  3. tệp gộp không tự chạy được khi đứng một mình;
  4. plugin mất tool, đổi mức quyền, hoặc hiện ra khi chưa đấu Zalo.
"""
import asyncio
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _paths import ROOT  # noqa: E402

os.environ["TOHA_STATE_DIR"] = tempfile.mkdtemp(prefix="toha-zb-")
os.environ["TOHA_ZALO_PUSH"] = "0"
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import mcp_client  # noqa: E402
import mcp_orphans  # noqa: E402
import mcp_store  # noqa: E402
import plugins_host  # noqa: E402
import zalo_cli  # noqa: E402
import zalo_login  # noqa: E402

fails = []


def check(name, cond, them=""):
    print(("ok   " if cond else "FAIL ") + name + (("  [" + str(them)[:600] + "]") if them and not cond else ""))
    if not cond:
        fails.append(name)


# 1. Tệp gộp khớp với mã nguồn trong repo
HOME = ROOT / "third_party" / "toha-zalo"
ENTRY = HOME / "toha-zalo.mjs"
build = json.loads((HOME / "BUILD.json").read_text(encoding="utf-8"))
pkg = json.loads((HOME / "package.json").read_text(encoding="utf-8"))


def lf(p: Path) -> bytes:
    return p.read_bytes().replace(b"\r\n", b"\n")


files = sorted([p.relative_to(HOME).as_posix() for p in (HOME / "src").rglob("*.js") if not p.name.endswith(".test.js")]
               + ["package-lock.json"])
h = hashlib.sha256()
for f in files:
    h.update(f.encode() + b"\0" + lf(HOME / f) + b"\0")
check("1. mã nguồn không đổi từ lần đóng gói cuối (đỏ thì chạy `npm run build`)", h.hexdigest() == build["source"])
check("1. tệp gộp đúng là tệp lần đóng gói đó tạo ra", hashlib.sha256(lf(ENTRY)).hexdigest() == build["bundle"])
check("1. số bản trùng chỗ ghim của app", build["version"] == pkg["version"]
      and zalo_cli.CLI_PACKAGE.endswith(f"/v{build['version']}.tar.gz"), (build["version"], zalo_cli.CLI_PACKAGE))
check("1. giữ giấy phép MIT, lời cảnh báo và giấy phép thư viện", "MIT License" in (HOME / "LICENSE").read_text(encoding="utf-8")
      and (HOME / "DISCLAIMER.md").is_file() and "zca-js" in (HOME / "THIRD-PARTY-LICENSES.txt").read_text(encoding="utf-8"))

# 2. Ba đường đều chạy tệp đi kèm
def zalo_tools() -> dict:
    return {n: r for n, r in plugins_host.plugin_tools("full", None)[1].items() if n.startswith("zalo_")}


check("2. chưa đấu Zalo thì không có tool Zalo nào", zalo_tools() == {}, sorted(zalo_tools()))
SESSION = tempfile.mkdtemp(prefix="toha-zb-h-")
cid, err = mcp_store.add_connection("zalo", {"label": "Shop", "config": {"home_dir": SESSION}})
check("2. thêm được một kết nối Zalo", bool(cid), err)
import zalo_personal_channel  # noqa: E402
check("2. bật được tài khoản (đang tắt thì không có lệnh chạy, xem test_zalo_chon_nhom)", zalo_personal_channel.bat(cid, True)["ok"])


def launched() -> tuple:
    c = next(c for c in mcp_store.resolved() if c["id"] == cid)
    return c["command"], c["args"]


BUNDLED = ("node", [str(ENTRY), "mcp", "start"])
check("2. kết nối chạy thẳng node với tệp trong repo", launched() == BUNDLED, launched())
CATALOG = next(c for c in json.loads((ROOT / "system" / "mcp-catalog.json").read_text(encoding="utf-8"))["connectors"]
               if c["id"] == "zalo")


def saved_as(command, args) -> tuple:
    d = mcp_store._load()
    next(c for c in d["connections"] if c["id"] == cid).update(command=command, args=args)
    mcp_store._save(d)
    return launched()


wrong = [o for o in CATALOG["lenh_cu"] if saved_as(o["command"], o["args"]) != BUNDLED]
check("2. kết nối lưu bằng lệnh cũ nào cũng chuyển sang tệp trong repo", not wrong, wrong)
mine = ("node", ["/opt/rieng/zalo.js", "mcp", "start"])
check("2. lệnh người dùng tự sửa thì giữ nguyên", saved_as(*mine) == mine, launched())
saved_as(CATALOG["command"], CATALOG["args"])
check("2. dấu nhận tiến trình sót là đường dẫn tệp, không phải chữ chung chung",
      str(ENTRY) in mcp_orphans._markers(BUNDLED[1]), mcp_orphans._markers(BUNDLED[1]))
check("2. vẫn nhận ra phiên giữ kết nối trực tiếp", mcp_client.McpStdioSession(
    *BUNDLED, env={"HOME": SESSION}, key="zb").single_socket_home() == SESSION)

NODE = shutil.which("node")
major = int(subprocess.run([NODE, "-p", "process.versions.node.split('.')[0]"], capture_output=True, text=True).stdout or 0) if NODE else 0
if major < 20:
    print("skip phần chạy thật: máy không có Node.js 20+")
else:
    check("2. quét QR chạy tệp trong repo", zalo_login._npx_argv() == [NODE, str(ENTRY), "login", "--json"], zalo_login._npx_argv())
    argv = zalo_cli.build_argv(["msg", "send"], ["T1", "xin chào"])
    check("2. lệnh lẻ chạy tệp trong repo", argv == [NODE, str(ENTRY), "--json", "msg", "send", "T1", "xin chào"], argv)
    keep, zalo_cli.BUNDLED_ENTRY = zalo_cli.BUNDLED_ENTRY, None
    check("2. CANARY: thiếu tệp thì cả kết nối lẫn quét QR quay về đường tải cũ", launched()[0] == "npx"
          and "login" in (zalo_login._npx_argv() or ["login"]) and str(ENTRY) not in (zalo_login._npx_argv() or []))
    zalo_cli.BUNDLED_ENTRY = keep

    # 3. Chép riêng tệp gộp ra chỗ khác, đường dẫn có dấu cách và dấu tiếng Việt, HOME trống
    alone = Path(tempfile.mkdtemp(prefix="toha-zb-a-")) / "Nguyễn Văn A"
    alone.mkdir()
    shutil.copy(ENTRY, alone / ENTRY.name)

    def cli(*args):
        env = dict(os.environ, HOME=SESSION, USERPROFILE=SESSION)
        return subprocess.run([NODE, str(alone / ENTRY.name), *args], capture_output=True, text=True, encoding="utf-8",
                              env=env, timeout=60, stdin=subprocess.DEVNULL)

    r = cli("--version")
    check("3. tệp gộp tự chạy được khi đứng một mình", r.stdout.strip() == build["version"], (r.stdout, r.stderr))
    r = cli("friend", "find", "--help")
    check("3. có lệnh tìm bạn mà plugin gọi", r.returncode == 0 and "Usage" in r.stdout, r.stderr)

    async def start_signed_out():
        s = mcp_client.McpStdioSession(*BUNDLED, env={"HOME": SESSION, "USERPROFILE": SESSION}, key="zb-start")
        try:
            await s.ensure_init()
            return "đã mở"
        except Exception as e:      # noqa: BLE001
            return str(e) + " ".join(s.stderr_lines())
        finally:
            await s.close()

    why = asyncio.run(start_signed_out())
    check("3. mở kết nối khi chưa quét QR: chương trình chạy và nói đúng lý do", "Not logged in" in why, why)

# 4. Plugin zalo-extras
LEVELS = {
    "readonly": {"zalo_group_members", "zalo_list_notes", "zalo_find_user", "zalo_find_phones", "zalo_search_friends",
                 "zalo_friend_status", "zalo_friend_requests", "zalo_sent_friend_requests", "zalo_friend_aliases"},
    "safe": {"zalo_read_images", "zalo_set_friend_alias", "zalo_remove_friend_alias"},
    "full": {"zalo_send_image", "zalo_send_mention", "zalo_create_note", "zalo_edit_note", "zalo_create_reminder",
             "zalo_create_poll", "zalo_add_friend", "zalo_accept_friend", "zalo_reject_friend", "zalo_undo_friend_request"},
}
loaded = next((p for p in plugins_host._load_all(None, True)["plugins"] if p.slug == "zalo-extras"), None)
got = {lv: {t["name"] for t in (loaded.tools if loaded else []) if t["min_mode"] == lv} for lv in LEVELS}
check("4. đủ 22 tool, mỗi tool đúng mức quyền", got == LEVELS, got)
listed = next(p for p in plugins_host.describe() if p["slug"] == "zalo-extras")
check("4. plugin.yaml khai đúng các tool đó", set(listed["tools"]) == set().union(*LEVELS.values()), listed["tools"])
check("4. chỉ có một plugin Zalo", [d.name for d in sorted((ROOT / "system" / "plugins").glob("zalo*"))] == ["zalo-extras"])
check("4. đấu Zalo xong thì tool hiện ra", set(zalo_tools()) == set().union(*LEVELS.values()), sorted(zalo_tools()))
mcp_store.update_connection(cid, {"enabled": False})
check("4. tắt kết nối thì tool ẩn lại", zalo_tools() == {}, sorted(zalo_tools()))
check("4. không câu nào còn bảo người dùng cài thêm gói", not [
    f for f in ("CLAUDE.md", "server/background_prompt.py", "docs/12-zalo.md", "docs/en/12-zalo-agent-mcp.md", "docs/20-plugins.md",
                "docs/en/20-plugins.md") if "toha.zalo" in (ROOT / f).read_text(encoding="utf-8")])

if fails:
    print("\nFAIL - test_zalo_bundled: " + str(len(fails)) + " lỗi: " + ", ".join(fails))
    sys.exit(1)
print("\nOK - test_zalo_bundled: tất cả pass")
