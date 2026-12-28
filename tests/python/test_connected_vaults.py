"""An Obsidian vault the owner connects (server/connected_vaults.py, 2026-12-27): it is listed as a brain, customer bots read
only the ticked folders, TOHA leaves its layout and its Git alone, and disconnecting never touches a file.

    python tests/run.py connected_vaults

No network. Made-up vaults in a temporary home folder.
"""
from _paths import ROOT, SERVER  # noqa: E402,F401
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="toha-vault-")).resolve()
HOME, BRAINS, STATE = _TMP / "home", _TMP / "brains", _TMP / "state"
os.environ.update({"HOME": str(HOME), "USERPROFILE": str(HOME), "APPDATA": str(HOME / "AppData"), "XDG_CONFIG_HOME": str(HOME / ".config"),
                   "TOHA_STATE_DIR": str(STATE), "BRAINS_DIR": str(BRAINS), "TOHA_ALLOWED_HOSTS": "testserver"})
VAULT, OTHER = HOME / "Kho của tôi", HOME / "Kho hai"
NOTES = {"Sản phẩm/gia.md": "# Giá áo\n\nÁo thun giá 200 nghìn một chiếc.", "Riêng tư/luong.md": "# Lương\n\nLương nhân viên áo thun 9 triệu.",
         "Memory/cu.md": "# Cũ", ".claude/skills/viet/SKILL.md": "---\nname: viet\n---\nskill của tôi", "ngoai.md": "# Áo thun ngoài\n\nÁo thun để ngoài.",
         "Bộ não nhóm TOHA/01_Nhóm chat/n.md": "# Áo thun\n\nÁo thun giá vốn 80 nghìn."}
for rel, text in NOTES.items():
    (VAULT / rel).parent.mkdir(parents=True, exist_ok=True)
    (VAULT / rel).write_text(text, encoding="utf-8")
(OTHER / "a").mkdir(parents=True)
(OTHER / "a" / "b.md").write_text("b", encoding="utf-8")
(BRAINS / "Brain Default" / "notes").mkdir(parents=True)
(BRAINS / "Brain Default" / "notes" / "x.md").write_text("x", encoding="utf-8")

import connected_vaults as cv  # noqa: E402

for f in cv._obsidian_files():
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"vaults": {"1": {"path": str(VAULT)}, "2": {"path": str(OTHER)}, "3": {"path": str(HOME / "gone")},
                                        "4": {"path": str(_TMP)}, "5": {"path": str(BRAINS / "Brain Default")}}}), encoding="utf-8")

import bot_paths  # noqa: E402
import chatbot_grounding as cg  # noqa: E402
import git_brain  # noqa: E402
import main  # noqa: E402
import system_sync  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

_fails = []


def check(name, cond, extra=None):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond or extra is None else f"  [{extra}]"))
    if not cond:
        _fails.append(name)


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


before = tree(VAULT)
cl = TestClient(main.app)
listed = lambda: {b["name"]: b for b in cl.get("/brains").json()["brains"]}       # noqa: E731
vaults = lambda: {v["name"]: v for v in cl.get("/brains/vaults").json()["vaults"]}  # noqa: E731
post = lambda act, **body: cl.post("/brains/vaults/" + act, json=body)             # noqa: E731

# ---- finding ----
v = vaults()
check("Obsidian's vaults are found; a missing one, a brain and a folder holding TOHA are not offered", set(v) == {"Kho của tôi", "Kho hai"}, set(v))
names = {f["name"]: f for f in v["Kho của tôi"]["folders"]}
check("folders to tick: the owner's, not hidden ones, memory or Group Brain's", set(names) == {"Sản phẩm", "Riêng tư", "."}, set(names))
check("nothing is ticked at first", not any(f["read"] for f in names.values()))

# ---- the brain list shows what is not connected yet, by itself (2026-12-28) ----
found = lambda: cl.get("/brains/vaults", params={"found": 1}).json()  # noqa: E731
_count, cv._count = cv._count, lambda *_: check("the brain list walks no folder", False)
check("found: every vault, by name and path only", [set(x) for x in found()["vaults"]] == [{"name", "path"}] * 2 and {x["name"] for x in found()["vaults"]} == set(v), found())
cv._count = _count
import deploy_info  # noqa: E402
_mode, _files = deploy_info.deploy_mode, cv._obsidian_files
deploy_info.deploy_mode = lambda: "docker"
check("a container given the list sees the vaults", found()["out_of_sight"] is False and len(found()["vaults"]) == 2)
cv._obsidian_files = lambda: [_TMP / "none" / "obsidian.json"]
check("a container given no list says so", found()["out_of_sight"] is True and vaults() == {})
deploy_info.deploy_mode = lambda: "native"
check("a computer without Obsidian does not", found()["out_of_sight"] is False)
deploy_info.deploy_mode, cv._obsidian_files = _mode, _files

# ---- connecting ----
check("a folder Obsidian does not list is refused", post("connect", path=str(HOME), read=[]).status_code == 404)
check("a folder holding TOHA is refused", post("connect", path=str(_TMP), read=[]).status_code == 404)
r = post("connect", path=str(VAULT), read=["Sản phẩm", "khong-co", "memory", "../..", 7])
check("connect", r.status_code == 200 and r.json()["read"] == ["Sản phẩm"], r.text)
LINK = Path(r.json()["path"])
check("the vault is a link in the list, marked as a vault", cv._is_link(LINK) and listed()[LINK.name]["vault"] is True and listed()["Brain Default"]["vault"] is False)
check("a connected vault leaves the found ones", [x["name"] for x in found()["vaults"]] == ["Kho hai"], found())
check("connecting twice is refused", post("connect", path=str(VAULT), read=[]).status_code == 409)

# ---- what bots read: search, file tools, by the link and by the folder itself ----
for root in (LINK, VAULT):
    who = "link" if root == LINK else "folder"
    docs = cg.ds_tai_lieu(root, "42")
    check(f"search sees only the ticked folder ({who})", docs == ["Sản phẩm/gia.md"], docs)
    check(f"an Agent document outside the ticks is not read ({who})", cg.ds_tai_lieu(root, "42", ["Riêng tư/luong.md", "Sản phẩm/gia.md"]) == ["Sản phẩm/gia.md"])
    for rel, shut in (("Sản phẩm/gia.md", False), ("Riêng tư/luong.md", True), ("Riêng tư", True), ("ngoai.md", True), ("", False),
                      ("Bộ não nhóm TOHA/01_Nhóm chat/n.md", True), (".obsidian/x", True), ("inbox/khach/42/a.png", False),
                      ("inbox/khach/43/a.png", True), ("attachments/zalo/42/a.png", False), ("attachments/x.png", True)):
        check(f"file tool {rel or 'vault root'} ({who})", bot_paths.closed(root / rel, root, "42") is shut)
check("a brain inside the vault is held by the same ticks", bot_paths.closed(VAULT / "Riêng tư" / "luong.md", VAULT / "Riêng tư", "42"))
check("a bot writes nowhere in the vault but its own chat", cv.write_closed(VAULT / "Sản phẩm" / "moi.md") and not cv.write_closed(VAULT / "inbox/khach/42/a.txt"))
check("other brains are as before", not cv.closed(BRAINS / "Brain Default" / "notes" / "x.md") and not cv.write_closed(BRAINS / "Brain Default" / "a.md")
      and cg.ds_tai_lieu(BRAINS / "Brain Default") == ["notes/x.md"])
(VAULT / "Sản phẩm" / "lien-ket.md").symlink_to(VAULT / "Riêng tư" / "luong.md") if os.name != "nt" else None
check("a link in a ticked folder does not open an unticked one", "Sản phẩm/lien-ket.md" not in cg.ds_tai_lieu(VAULT))
(VAULT / "Sản phẩm" / "lien-ket.md").unlink(missing_ok=True)

check("a question finds the ticked note", "200 nghìn" in str(cg.tim(LINK, "áo thun giá bao nhiêu")), cg.tim(LINK, "áo thun giá bao nhiêu"))
check("ticks change", post("folders", path=str(LINK), read=["."]).json() == {"ok": True, "read": ["."]})
check("the change shows at once", cg.ds_tai_lieu(LINK) == ["ngoai.md"] and not "200 nghìn" in str(cg.tim(LINK, "áo thun giá bao nhiêu")))

# ---- TOHA keeps its hands off ----
system_sync.ensure_synced(LINK)
system_sync.sync_brain(VAULT)
system_sync.mirror_skills(LINK)
at = {"brain": str(LINK)}      # as the page sends it
got = [cl.post("/vault/init", data=at), cl.post("/brain/migrate", data=at), cl.get("/vault/check", params=at)]
check("rebuilding the layout is refused, and the page does not ask for it", [x.status_code for x in got] == [409, 409, 200]
      and got[2].json()["ok"] and got[2].json()["missing"] == 0, [(x.status_code, x.text[:150]) for x in got])
check("it cannot be deleted, exported or renamed as a brain", cl.post("/brains/delete", data={"name": LINK.name, "confirm": LINK.name}).status_code == 400
      and cl.post("/brains/export/start", data={"brain": "path:" + str(LINK)}).status_code == 404)
folders = sorted(p.name for p in VAULT.iterdir())
for url in ("/agents", "/workflows", "/skills", "/brain/stats", "/graph", "/sessions", "/files/list"):
    cl.get(url, params=at)
check("looking at the vault in the app makes no folder in it", sorted(p.name for p in VAULT.iterdir()) == folders,
      set(p.name for p in VAULT.iterdir()) - set(folders))
made = cl.post("/agents", data={**at, "name": "Thu", "role": "r", "prompt": "p"})
check("an assistant created in it is saved", made.status_code == 200 and (VAULT / "agents").is_dir(), made.text[:200])
import shutil  # noqa: E402
shutil.rmtree(VAULT / "agents", ignore_errors=True)
check("not a byte of the vault changed", tree(VAULT) == before, set(tree(VAULT)) ^ set(before))

sys.path.insert(0, str(ROOT / "system" / "plugins" / "toha-brain"))
import tb_runtime  # noqa: E402
rows = {b["id"]: b["path"] for b in tb_runtime.brains()}
check("Group Brain writes in its own folder of the vault", rows[LINK.name] == str(VAULT / cv.GROUP_DIR) and rows["Brain Default"] == str(BRAINS / "Brain Default"), rows)

# ---- the GitHub backup, two machines and one repository ----
git = lambda *a: subprocess.run(["git", *a], check=True, capture_output=True)      # noqa: E731
git("init", "--bare", "-b", "main", str(_TMP / "remote.git"))
A = _TMP / "A"
(A / "brains" / LINK.name).mkdir(parents=True)
(A / "brains" / LINK.name / "a.md").write_text("brain of machine A", encoding="utf-8")
(A / "brains" / LINK.name / "ngoai.md").write_text("A's other note", encoding="utf-8")
real_auth, git_brain._auth_url = git_brain._auth_url, lambda url, token: url
sync = lambda brains, mirror: git_brain.sync_brains(str(brains), str(mirror), str(_TMP / "remote.git"), "x")      # noqa: E731
for step, args in (("A", (A / "brains", A / "m")), ("B", (BRAINS, _TMP / "mB")), ("A again", (A / "brains", A / "m")), ("B again", (BRAINS, _TMP / "mB"))):
    out = sync(*args)
    check(f"backup {step}", out["ok"], out)
check("the backup neither writes into the vault nor deletes in it", tree(VAULT) == before, set(tree(VAULT)) ^ set(before))
check("machine A keeps its own brain of that name", (A / "brains" / LINK.name / "a.md").is_file())
names = subprocess.run(["git", "-C", str(_TMP / "mB"), "ls-files", "-z"], capture_output=True, text=True).stdout
check("the vault's notes are not in the backup", "luong.md" not in names and "gia.md" not in names)
git_brain._auth_url = real_auth

# ---- a damaged record closes, never opens ----
good = cv._file().read_text(encoding="utf-8")
cv._file().write_text("{", encoding="utf-8")
check("damaged record: nothing is read", cg.ds_tai_lieu(LINK) == [] and cv.is_connected(LINK))
cv._file().write_text(good, encoding="utf-8")

# ---- disconnecting ----
check("disconnect", post("disconnect", path=str(LINK)).status_code == 200 and LINK.name not in listed() and not os.path.lexists(LINK))
check("a disconnected vault is found again", "Kho của tôi" in {x["name"] for x in found()["vaults"]})
check("the vault is untouched", tree(VAULT) == before)
check("a bot still pointed at the folder reads nothing", cg.ds_tai_lieu(VAULT) == [] and bot_paths.closed(VAULT / "Sản phẩm" / "gia.md", VAULT, "42"))
check("disconnecting again is refused", post("disconnect", path=str(VAULT)).status_code == 409)
(BRAINS / "Kho hai").mkdir()
r = post("connect", path=str(OTHER), read=["a"])
check("a name in use gets a number", r.json().get("name") == "Kho hai 2", r.text)
check("disconnecting one leaves the real folder of the same name", post("disconnect", path=str(OTHER)).status_code == 200 and (BRAINS / "Kho hai").is_dir())
try:
    cv._drop_link(BRAINS / "Kho hai")
    check("a real folder is never removed as a link", False)
except cv.VaultError:
    check("a real folder is never removed as a link", (BRAINS / "Kho hai").is_dir())

import chatbot_runtime  # noqa: E402
check("names kept equal to their owners", (cv.SCOPED_DIR, cv.LEARNED_DIR, cv._PER_CHAT_MEDIA) ==
      (cg.SCOPED_DIR, chatbot_runtime.LEARN_DIR, bot_paths.PER_CHAT_MEDIA))
print("\n" + (f"{len(_fails)} FAILED" if _fails else "all passed"))
sys.exit(1 if _fails else 0)
