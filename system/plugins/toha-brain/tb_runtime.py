"""One Group Brain worker for the whole app.

TOHA loads a plugin once per brain and again whenever a plugin file changes, so `register` runs many times. This module
stays in memory between those loads: every one of them gets the same store, engine and worker thread. Two workers on one
state file would overwrite each other's cursor.
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path
from typing import Optional

from tb_engine import GroupBrainEngine
from tb_store import GroupBrainStore

PLUGIN_SLUG = "toha-brain"
POLL_INTERVAL_SECONDS = 20.0


def state_dir() -> Path:
    import config
    return Path(config.STATE_DIR)


def brains() -> list[dict]:
    """The brains of this install as [{"id": folder, "label": shown name, "path": str}], the default one first."""
    import brain_label
    import default_brain
    base = Path(default_brain.brains_dir_from_env())
    default = default_brain.path(base)
    out = []
    try:
        children = sorted(base.iterdir(), key=_folder_order)
    except OSError:
        children = []
    for child in children:
        if child.is_dir() and not child.name.startswith("."):
            row = {"id": child.name, "label": brain_label.display(child), "path": str(child.resolve())}
            if child == default:
                out.insert(0, row)
            else:
                out.append(row)
    return out


def _folder_order(path: Path) -> str:
    return path.name.lower()


def brain_root(brain_id: str) -> Optional[Path]:
    """The folder of a listed brain, the default one for "". An unknown name gives None, never another brain."""
    listed = brains()
    if not brain_id:
        return Path(listed[0]["path"]) if listed else None
    return next((Path(b["path"]) for b in listed if b["id"] == brain_id), None)


def _timezone() -> str:
    import config
    return str((config.read_settings().get("locale") or {}).get("tz") or "Asia/Ho_Chi_Minh")


def note_lang() -> str:
    import lang_registry
    import localefmt
    return lang_registry.chon_ban_dich(localefmt.output_language(), {"vi": "vi", "en": "en"})


def _messages_after(channel: str, account_id: str, chat_id: str, after_id: int, limit: int) -> list[dict]:
    import conversations
    return conversations.messages_after(channel, account_id, chat_id, after_id, limit=limit)


def _edited_after(channel: str, account_id: str, chat_id: str, after: float) -> list[dict]:
    import conversations
    return conversations.edited_after(channel, account_id, chat_id, after)


def is_group(channel: str, account_id: str, chat_id: str) -> Optional[bool]:
    """Whether the inbox knows this chat of this account as a group. None: it does not know the chat."""
    import conversations
    kind = conversations.chat_type_of(channel, account_id, chat_id)
    return kind == "group" if kind else None


def _forget(channel: str, account_id: str, chat_id: str, ids: list[str]) -> None:
    import conversations
    conversations.empty_recalled(channel, account_id, chat_id, ids)


def _commit(root: Path, rel_paths: list[str], message: str) -> None:
    import git_brain
    if not git_brain.is_git_checkout(str(root)):
        return
    with git_brain.BrainLock(str(root), timeout=5.0) as lock:
        if lock.acquired:
            # `git add` refuses the whole list over one path that is neither on disk nor known to git.
            known = [p for p in rel_paths if (root / p).exists()
                     or git_brain._git(str(root), "ls-files", "--error-unmatch", "--", p).returncode == 0]
            git_brain.commit_paths(str(root), known, message)


def _ask_ai(system_prompt: str, prompt: str) -> str:
    import group_brain_bridge
    return group_brain_bridge.ask(system_prompt, prompt)


def _ai_paused() -> str:
    import group_brain_bridge
    return group_brain_bridge.paused()


class Runtime:
    def __init__(self):
        self.store = GroupBrainStore(state_dir() / "plugins-data" / PLUGIN_SLUG)
        self.engine = GroupBrainEngine(self.store, fetch_after=_messages_after, resolve_brain_root=brain_root,
                                       complete_fn=_ask_ai, commit_fn=_commit, get_tz=_timezone, get_lang=note_lang,
                                       ai_paused=_ai_paused, is_group=is_group, forget_fn=_forget, fetch_edited=_edited_after)
        self._lock = threading.Lock()
        self._stop: Optional[threading.Event] = None
        self._wake = threading.Event()
        self._force = False
        self.thread: Optional[threading.Thread] = None

    def _loop(self, stop: threading.Event) -> None:
        import group_brain_bridge
        while not stop.is_set():
            self._wake.clear()
            if group_brain_bridge.ready():      # only inside the running app, never in a script or a test
                force, self._force = self._force, False
                try:
                    self.engine.tick(force_distill=force)
                except Exception as exc:        # the worker must outlive any one bad round
                    print(f"[toha-brain] worker: {type(exc).__name__}: {exc}", file=sys.stderr)
            if not self._force:
                self._wake.wait(POLL_INTERVAL_SECONDS)

    def start(self) -> None:
        with self._lock:
            if self._stop is not None:
                return
            self._stop = threading.Event()
            self.thread = threading.Thread(target=self._loop, args=(self._stop,), name="toha-brain-worker", daemon=True)
            self.thread.start()

    def stop(self) -> None:
        with self._lock:
            if self._stop is None:
                return
            self._stop.set()
            self._stop = None
            self._wake.set()
            thread = self.thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.0)

    def distill_soon(self) -> None:
        """The owner pressed "Distill now": the worker does it at once, and the page does not wait for the AI."""
        self._force = True
        self._wake.set()

    @property
    def working(self) -> bool:
        return self._force or self.engine.working


_SHARED: dict = {}
_SHARED_LOCK = threading.Lock()


def shared() -> Runtime:
    """The one runtime of this process. A test that changes the state folder gets a new one."""
    key = str(state_dir())
    with _SHARED_LOCK:
        if key not in _SHARED:
            _SHARED[key] = Runtime()
        return _SHARED[key]
