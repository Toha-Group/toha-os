"""Obsidian vaults the owner connected to TOHA: which ones, and what customer bots may read in them (2026-12-27).

A connected vault stays where it is. TOHA puts a link to it in BRAINS_DIR, so every place that lists brains sees it
(brain_scope.py), and never treats the folder as its own:
  - no skill, loop or scaffold is installed in it, and nothing in it is moved (`is_connected`, asked by system_sync.py);
  - the GitHub backup neither copies it nor writes into it (git_brain.py leaves every link in BRAINS_DIR alone);
  - Group Brain writes in one folder of its own, `GROUP_DIR`, not beside the owner's folders;
  - disconnecting removes the link, never a file of the vault.

What customer bots may read is a list of top-level folders the owner ticked, kept in the state folder and not in the vault.
Nothing ticked, nothing read. The record outlives a disconnect with every tick gone: a bot still pointed at the folder by
its path must not find the whole vault open. `closed` is asked by the document search (chatbot_grounding.py) and by the file
tools (bot_paths.py). A bot at Full access has the owner's rights in its file tools and is not held there.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import unicodedata
from pathlib import Path
from typing import Any, Optional

import brain_scope
import media_gc

FILE = "connected_vaults.json"
GROUP_DIR = "Bộ não nhóm TOHA"
LOOSE = "."                                    # the tick for notes lying directly in the vault, in no folder
# Folders TOHA keeps for bots inside any brain. Their own rules say who reads what (bot_paths.py), so no tick is needed.
SCOPED_DIR, LEARNED_DIR = "rieng-theo-nhom", "tri-thuc-chatbot"      # chatbot_grounding.SCOPED_DIR, chatbot_runtime.LEARN_DIR
_PER_CHAT_MEDIA = frozenset({"zalo", "tool-images"})                 # bot_paths.PER_CHAT_MEDIA
_ATTACHMENTS = re.compile(media_gc._ATTACH_RE, re.IGNORECASE)
_NOTES_CAP = 999

_lock = threading.RLock()
_kept: Optional[tuple] = None                  # (signature of the file, {vault key: record})


class VaultError(Exception):
    """Said to the owner as it is: `code` picks the words (routes/vaults.py)."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code, self.detail = code, detail


def fold(name: Any) -> str:
    """A folder name as compared: macOS and Windows ignore its case, and a synced folder may spell accents another way."""
    return unicodedata.normalize("NFC", str(name)).rstrip(". ").casefold()


def _key(path: Any) -> str:
    return unicodedata.normalize("NFC", str(path)).casefold()


def _resolved(path: Any) -> Path:
    p = Path(str(path)).expanduser()
    try:
        return p.resolve()
    except (OSError, RuntimeError, ValueError):
        return p


def _file() -> Path:
    import config
    return Path(config.STATE_DIR) / FILE


def _records() -> dict:
    """{vault key: {"path", "name", "on", "read"}}. A damaged file closes every linked vault instead of opening it."""
    global _kept
    path = _file()
    try:
        st = path.stat()
        sig = (str(path), st.st_mtime_ns, st.st_size)
    except OSError:
        sig = (str(path), 0, 0)
    with _lock:
        if _kept and _kept[0] == sig:
            return _kept[1]
        rows: dict = {}
        if sig[1]:
            try:
                for row in json.loads(path.read_text(encoding="utf-8"))["vaults"]:
                    rows[_key(row["path"])] = {"path": str(row["path"]), "name": str(row.get("name") or ""),
                                               "on": bool(row.get("on")), "read": [str(x) for x in row.get("read") or []]}
            except (OSError, ValueError, KeyError, TypeError) as e:
                print(f"[vaults] {FILE}: {type(e).__name__}: {e}. Every linked vault stays closed to bots.", file=sys.stderr)
                rows = {_key(target): {"path": str(target), "name": names[0], "on": True, "read": []}
                        for target, names in brain_scope._link_names(_resolved(_brains_dir())).items()}
        _kept = (sig, rows)
        return rows


def _save(rows: dict) -> None:
    global _kept
    from private_files import staged_bytes
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps({"vaults": list(rows.values())}, ensure_ascii=False, indent=1).encode("utf-8")
    with staged_bytes(path, data) as tmp:
        os.replace(tmp, path)
    _kept = None


def _brains_dir() -> Path:
    import default_brain
    return Path(default_brain.brains_dir_from_env())


def _record(root: Any) -> Optional[dict]:
    rows = _records()
    return rows.get(_key(_resolved(root))) if rows else None


def is_connected(root: Any) -> bool:
    """Is `root` (the link or the vault itself) a vault connected now?"""
    row = _record(root)
    return bool(row and row["on"])


def group_root(root: Any) -> Path:
    """Where Group Brain keeps its notes in the brain `root`: the brain itself, or its own folder in a connected vault."""
    p = _resolved(root)
    return p / GROUP_DIR if is_connected(p) else p


# ---- what customer bots may read ----

def touches(root: Any) -> bool:
    """May `closed` say yes to anything in the brain `root`? False for nearly every brain, and cheap then."""
    rows = _records()
    if not rows:
        return False
    base = _resolved(root)
    return any(_inside(base, Path(r["path"])) or _inside(Path(r["path"]), base) for r in rows.values())


def _inside(path: Path, folder: Path) -> bool:
    return _rel_parts(path, folder) is not None


def _rel_parts(path: Path, folder: Path) -> Optional[tuple]:
    """The parts of `path` below `folder`, compared like `_key`; None when it is not in it."""
    a, b = path.parts, folder.parts
    if len(a) < len(b) or [_key(x) for x in a[:len(b)]] != [_key(x) for x in b]:
        return None
    return a[len(b):]


def closed(path: Any) -> bool:
    """Is `path` in a vault TOHA knows, outside the folders its owner ticked? The vault's own root is open (a walk starts
    there); what is in it is judged one by one."""
    rows = _records()
    if not rows:
        return False
    p = _resolved(path)
    for row in rows.values():
        parts = _rel_parts(p, Path(row["path"]))
        if not parts:
            continue
        top = fold(parts[0])
        if top == fold(GROUP_DIR):
            return True
        if top in (SCOPED_DIR, LEARNED_DIR) or _own_chat_part(parts):
            continue
        ticks = {fold(x) for x in row["read"] if x != LOOSE}
        if len(parts) == 1 and not p.is_dir():
            if LOOSE not in row["read"]:
                return True
        elif top not in ticks:
            return True
    return False


def _own_chat_part(parts: tuple) -> bool:
    """`inbox/khach/<chat>` and `attachments/zalo/<chat>`: bot_paths.py opens only the folder of the chat being answered."""
    low = [fold(x) for x in parts[:2]]
    if low[0] == "inbox":
        return True
    return len(low) > 1 and low[1] in _PER_CHAT_MEDIA and bool(_ATTACHMENTS.match(low[0].strip()))


def write_closed(path: Any) -> bool:
    """A tick is for reading: a customer bot writes nowhere in a connected vault but in its own chat's folders."""
    rows = _records()
    p = _resolved(path) if rows else None
    for row in rows.values():
        parts = _rel_parts(p, Path(row["path"]))
        if parts is not None and not (parts and _own_chat_part(parts)):
            return True
    return False


# ---- finding the vaults on this machine ----

def _obsidian_files() -> list:
    """Where Obsidian keeps its list of vaults (macOS, Windows, Linux with its Flatpak and Snap builds)."""
    home = Path.home()
    if sys.platform == "darwin":
        dirs = [home / "Library" / "Application Support"]
    elif os.name == "nt":
        dirs = [Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")]
    else:
        dirs = [Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config"),
                home / ".var" / "app" / "md.obsidian.Obsidian" / "config",
                home / "snap" / "obsidian" / "current" / ".config"]
    return [d / "obsidian" / "obsidian.json" for d in dirs]


def on_machine() -> list:
    """The vault folders Obsidian knows on this machine that TOHA can connect, by name."""
    found: dict = {}
    for file in _obsidian_files():
        try:
            vaults = json.loads(file.read_text(encoding="utf-8")).get("vaults") or {}
            paths = [v["path"] for v in vaults.values() if isinstance(v, dict) and v.get("path")]
        except (OSError, ValueError, AttributeError, TypeError):
            continue
        for raw in paths:
            p = _resolved(raw)
            if p.is_dir() and not _refusal(p):
                found.setdefault(_key(p), p)
    return sorted(found.values(), key=lambda p: (_key(p.name), _key(p)))


def found() -> list:
    """The vaults of this machine not connected yet, by name and path only: asked each time the brain list opens, so no
    folder is walked for it."""
    rows = _records()
    return [{"path": str(v), "name": v.name} for v in on_machine() if not (rows.get(_key(v)) or {}).get("on")]


def out_of_sight() -> bool:
    """TOHA runs in a container that was given no Obsidian list: the vaults of the computer outside cannot be seen."""
    import deploy_info
    return deploy_info.deploy_mode() == "docker" and not any(f.is_file() for f in _obsidian_files())


def _refusal(vault: Path) -> str:
    """A folder TOHA lives in, or that is a brain already, cannot be connected: it would hold itself."""
    import config
    for own in (_resolved(_brains_dir()), _resolved(config.STATE_DIR)):
        if _inside(own, vault) or _inside(vault, own):
            return "own_folder"
    return ""


def folders(vault: Any, read: list) -> list:
    """The top-level folders the owner may tick, with how many notes each holds. Left out: hidden folders and what a
    customer bot never opens in any brain (memory/, skills/, Group Brain's notes...)."""
    import bot_paths
    root, ticks, out, loose = _resolved(vault), {fold(x) for x in read if x != LOOSE}, [], 0
    for entry in sorted(os.scandir(root), key=lambda e: _key(e.name)):
        if entry.name.startswith(".") or entry.name == "node_modules":
            continue
        if not entry.is_dir(follow_symlinks=False):
            loose += entry.name.lower().endswith(".md")
        elif not bot_paths.closed_rel(entry.name) and fold(entry.name) not in (SCOPED_DIR, LEARNED_DIR, "attachments"):
            out.append({"name": entry.name, "notes": _count(entry.path), "read": fold(entry.name) in ticks})
    if loose:
        out.append({"name": LOOSE, "notes": loose, "read": LOOSE in read})
    return out


def _count(folder: str) -> int:
    n = 0
    for _dir, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        n += sum(f.lower().endswith(".md") for f in files)
        if n >= _NOTES_CAP:
            return _NOTES_CAP
    return n


def listing() -> list:
    """What the page shows: every vault on this machine, connected or not, with its folders and ticks."""
    rows, out, seen = _records(), [], set()
    links = {_key(t): names[0] for t, names in brain_scope._link_names(_resolved(_brains_dir())).items()}
    known = [Path(r["path"]) for r in rows.values() if r["on"]]
    for vault in on_machine() + known:
        key = _key(vault)
        if key in seen:
            continue
        seen.add(key)
        row = rows.get(key) or {"on": False, "read": [], "name": ""}
        there = vault.is_dir()
        try:
            inside = folders(vault, row["read"]) if there else []
        except OSError:
            there, inside = False, []
        out.append({"path": str(vault), "name": vault.name, "connected": row["on"], "missing": not there,
                    "brain": (links.get(key) or row["name"]) if row["on"] else "", "folders": inside,
                    "git": (vault / ".git").exists()})
    return out


# ---- connecting ----

def _is_link(path: Path) -> bool:
    return brain_scope._is_link(path)


def _make_link(target: Path, link: Path) -> None:
    if os.name == "nt":            # a junction needs no administrator rights, a symlink does
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


def _drop_link(link: Path) -> None:
    """Remove the link itself. Neither call can touch what it points to: unlink and rmdir both refuse a real folder with
    files in it."""
    if not _is_link(link):
        raise VaultError("not_link")
    if os.name == "nt":
        os.rmdir(link)
    else:
        os.unlink(link)


def _free_name(base: Path, wanted: str) -> str:
    taken = {_key(n) for n in (os.listdir(base) if base.is_dir() else [])}
    name, n = wanted, 1
    while _key(name) in taken:
        n += 1
        name = f"{wanted} {n}"
    return name


def _clean_ticks(vault: Path, read: Any) -> list:
    """Only folders that are there and may be ticked: a made-up name is dropped, never stored."""
    wanted = {LOOSE if x == LOOSE else fold(x) for x in (read if isinstance(read, list) else []) if isinstance(x, str)}
    return [f["name"] for f in folders(vault, []) if (f["name"] if f["name"] == LOOSE else fold(f["name"])) in wanted]


def _changed() -> None:
    import chatbot_grounding
    brain_scope.forget()
    chatbot_grounding.xoa_cache()


def connect(path: Any, read: Any, safe_name) -> dict:
    """Connect one vault of `on_machine()`. `safe_name` is main's rule for a brain folder's name."""
    with _lock:
        vault = next((v for v in on_machine() if _key(v) == _key(_resolved(path))), None)
        if vault is None:
            raise VaultError("unknown")
        rows = dict(_records())
        key, base = _key(vault), _resolved(_brains_dir())
        if key in rows and rows[key]["on"]:
            raise VaultError("already")
        brain_scope.forget()
        linked = brain_scope._link_names(base).get(vault)      # a link the owner made by hand: take it over
        name = linked[0] if linked else _free_name(base, safe_name(vault.name) or "Obsidian")
        # The ticks are on disk before the link: no moment where the vault is a brain with nothing said about bots.
        before = rows.get(key)
        rows[key] = {"path": str(vault), "name": name, "on": True, "read": _clean_ticks(vault, read)}
        _save(rows)
        if not linked:
            try:
                base.mkdir(parents=True, exist_ok=True)
                _make_link(vault, base / name)
            except OSError as e:
                rows[key] = {**(before or rows[key]), "on": False, "read": []}
                _save(rows)
                raise VaultError("link_failed", str(e)) from e
        _changed()
        return {"name": name, "path": str(base / name), "read": rows[key]["read"]}


def set_read(path: Any, read: Any) -> list:
    with _lock:
        rows = dict(_records())
        key = _key(_resolved(path))
        if key not in rows or not rows[key]["on"]:
            raise VaultError("not_connected")
        vault = Path(rows[key]["path"])
        if not vault.is_dir():
            raise VaultError("missing")
        rows[key] = {**rows[key], "read": _clean_ticks(vault, read)}
        _save(rows)
        _changed()
        return rows[key]["read"]


def disconnect(path: Any) -> dict:
    """Take the vault out of TOHA. Its files stay as they are, and it stays closed to bots."""
    with _lock:
        rows = dict(_records())
        key = _key(_resolved(path))
        if key not in rows or not rows[key]["on"]:
            raise VaultError("not_connected")
        base = _resolved(_brains_dir())
        links = [e for e in (base.iterdir() if base.is_dir() else ()) if _is_link(e) and _key(_link_target(e)) == key]
        for link in links:
            _drop_link(link)
        rows[key] = {**rows[key], "on": False, "read": []}
        _save(rows)
        _changed()
        return {"name": rows[key]["name"], "path": rows[key]["path"]}


def _link_target(link: Path) -> Path:
    return _resolved(link)
