"""What the running app and the Group Brain plugin (system/plugins/toha-brain) lend each other: the plugin must not import
main, and the server must work without the plugin.

Before `wire` (a test, a script that only loads the plugins) `ready()` is False and the plugin's worker does nothing:
only the app itself may read the inbox and write into the owner's notes on its own.
"""
from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path
from typing import Awaitable, Callable, Optional

ASK_TIMEOUT_S = 600.0

_deps: dict = {"ask": None, "paused": None, "loop": None, "notify": None}


def wire(*, ask: Callable[[str, str], Awaitable[str]], paused: Callable[[], str],
         loop: asyncio.AbstractEventLoop, notify: Optional[Callable[..., Awaitable[str]]] = None) -> None:
    """`ask(system_prompt, prompt)`: one text-only turn of the background model. `paused()`: why the work TOHA starts
    on its own must wait, "" when it may run. `loop`: the server's event loop, where the engines live.
    `notify(text, key, bell_only=False)`: a notice for the owner, see `tell_owner`."""
    _deps.update(ask=ask, paused=paused, loop=loop, notify=notify)


_profile: dict = {"of": None}


def lend_profile(fn: Callable[[str, str, str], str]) -> None:
    """The plugin's `fn(channel, account id, chat id)`: the profile of a group, "" when there is none."""
    _profile["of"] = fn


def group_profile(channel: str, account_id: str, chat_id: str) -> str:
    return str(_profile["of"](channel, account_id, chat_id) or "") if _profile["of"] else ""


def unwire() -> None:
    _deps.update(ask=None, paused=None, loop=None, notify=None)


def ready() -> bool:
    loop: Optional[asyncio.AbstractEventLoop] = _deps["loop"]
    return _deps["ask"] is not None and loop is not None and not loop.is_closed()


def paused() -> str:
    return str(_deps["paused"]() or "") if _deps["paused"] else ""


def _on_loop(work, timeout: float):
    turn = asyncio.run_coroutine_threadsafe(work, _deps["loop"])
    try:
        return turn.result(timeout)
    except BaseException:
        turn.cancel()
        raise


def tell_owner(text: str, key: str, bell_only: bool = False) -> str:
    """Tell the owner something. "kept": the bell has it (or the owner turned these notices off). "outside": only the
    owner's Telegram has it, ask again with `bell_only`. "": nobody has it. After an error the caller does not know:
    `notice_filed(key)` does. The bell takes one notice per `key`."""
    if not ready() or not _deps["notify"]:
        return ""
    return _on_loop(_deps["notify"](text, key, **({"bell_only": True} if bell_only else {})), 60) or ""


def notice_filed(key: str) -> bool:
    import inbox
    return inbox.filed(key)


async def _read(attachment: dict) -> str:
    import chat_files
    import zalo_attachments
    with tempfile.TemporaryDirectory(prefix="toha-group-file-") as folder:
        saved, _why = await zalo_attachments.fetch_file(attachment, Path(folder))
        ok, text = await chat_files.read_file(saved) if saved else (False, "")
        return text if ok else ""


def read_file(attachment: dict) -> Optional[str]:
    """The text of a document someone sent, "" when it cannot be read, None when it is another kind of file. Fetched
    under the same limits as a file a customer sends to a bot (public https, 20 MB, 60 seconds), into a folder that is
    gone again when this returns."""
    import chat_files
    name = str(attachment.get("name") or "")
    if not ready() or Path(name).suffix.lower() not in (*chat_files.doc_text.SUFFIXES, *chat_files.TEXT_SUFFIXES):
        return None
    return _on_loop(_read(attachment), 150)


def ask(system_prompt: str, prompt: str, timeout: float = ASK_TIMEOUT_S) -> str:
    """The model's answer, asked from a worker thread. Raises when the model is not ready, fails or takes too long."""
    if not ready():
        raise RuntimeError("background engine not ready")
    return str(_on_loop(_deps["ask"](system_prompt, prompt), timeout) or "")
