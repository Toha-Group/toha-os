"""What the running app lends to the Group Brain plugin (system/plugins/toha-brain), which must not import main.

Before `wire` (a test, a script that only loads the plugins) `ready()` is False and the plugin's worker does nothing:
only the app itself may read the inbox and write into the owner's notes on its own.
"""
from __future__ import annotations

import asyncio
from typing import Awaitable, Callable, Optional

ASK_TIMEOUT_S = 600.0

_deps: dict = {"ask": None, "paused": None, "loop": None}


def wire(*, ask: Callable[[str, str], Awaitable[str]], paused: Callable[[], str],
         loop: asyncio.AbstractEventLoop) -> None:
    """`ask(system_prompt, prompt)`: one text-only turn of the background model. `paused()`: why the work TOHA starts
    on its own must wait, "" when it may run. `loop`: the server's event loop, where the engines live."""
    _deps.update(ask=ask, paused=paused, loop=loop)


def unwire() -> None:
    _deps.update(ask=None, paused=None, loop=None)


def ready() -> bool:
    loop: Optional[asyncio.AbstractEventLoop] = _deps["loop"]
    return _deps["ask"] is not None and loop is not None and not loop.is_closed()


def paused() -> str:
    return str(_deps["paused"]() or "") if _deps["paused"] else ""


def ask(system_prompt: str, prompt: str, timeout: float = ASK_TIMEOUT_S) -> str:
    """The model's answer, asked from a worker thread. Raises when the model is not ready, fails or takes too long."""
    if not ready():
        raise RuntimeError("background engine not ready")
    turn = asyncio.run_coroutine_threadsafe(_deps["ask"](system_prompt, prompt), _deps["loop"])
    try:
        return str(turn.result(timeout) or "")
    except BaseException:
        turn.cancel()
        raise
