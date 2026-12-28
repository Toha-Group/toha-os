"""Connecting an Obsidian vault that is already on this machine (connected_vaults.py). Owner only (route_access.json).

- `GET  /brains/vaults`             the vaults Obsidian knows here, each with its folders and what bots may read.
                                    `?found=1`: only the ones not connected yet, by name (the brain list asks it)
- `POST /brains/vaults/connect`     {path, read: [folder names]}
- `POST /brains/vaults/folders`     {path, read}: change the ticks
- `POST /brains/vaults/disconnect`  {path}: the link goes, the vault stays as it is

A path is only ever one of the vaults Obsidian lists on this machine or one connected before, never any folder a request
names.
"""
import asyncio
from typing import Callable

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

import connected_vaults as cv
import localefmt

_SAY = {
    "unknown": ("Không thấy kho này trong Obsidian trên máy.", "Obsidian on this machine does not list this vault."),
    "already": ("Kho này đã nối rồi.", "This vault is already connected."),
    "not_connected": ("Kho này chưa nối.", "This vault is not connected."),
    "missing": ("Không mở được thư mục của kho. Kiểm tra ổ đĩa hoặc xem kho có bị chuyển chỗ không.",
                "The vault's folder cannot be opened. Check the drive, or whether the vault was moved."),
    "link_failed": ("Máy không cho tạo liên kết tới kho.", "This machine did not allow a link to the vault."),
    "not_link": ("Đây là thư mục thật, không phải liên kết. TOHA không đụng vào.",
                 "This is a real folder, not a link. TOHA leaves it alone."),
}


def _refused(e: cv.VaultError) -> JSONResponse:
    vi, en = _SAY.get(e.code, (e.code, e.code))
    text = localefmt.chu(vi, en) + (f" ({e.detail})" if e.detail and e.detail != e.code else "")
    return JSONResponse({"ok": False, "code": e.code, "error": text}, status_code=404 if e.code == "unknown" else 409)


async def _call(fn, *args):
    try:
        return await asyncio.to_thread(fn, *args), None
    except cv.VaultError as e:
        return None, _refused(e)
    except OSError as e:
        return None, JSONResponse({"ok": False, "error": str(e)}, status_code=500)


async def _body(request: Request) -> dict:
    try:
        b = await request.json()
    except ValueError:
        return {}
    return b if isinstance(b, dict) else {}


def register(app, safe_name: Callable[[str], str], changed: Callable[[], None]) -> None:
    """`safe_name`: main's rule for a brain folder's name. `changed`: main reads the list of brains again."""
    router = APIRouter()

    @router.get("/brains/vaults")
    async def vaults_list(found: bool = False):
        rows, bad = await _call(cv.found if found else cv.listing)
        return bad or {"ok": True, "vaults": rows, "group_folder": cv.GROUP_DIR, "out_of_sight": not rows and cv.out_of_sight()}

    @router.post("/brains/vaults/connect")
    async def vaults_connect(request: Request):
        b = await _body(request)
        out, bad = await _call(cv.connect, str(b.get("path") or ""), b.get("read"), safe_name)
        changed()
        return bad or {"ok": True, **out}

    @router.post("/brains/vaults/folders")
    async def vaults_folders(request: Request):
        b = await _body(request)
        read, bad = await _call(cv.set_read, str(b.get("path") or ""), b.get("read"))
        return bad or {"ok": True, "read": read}

    @router.post("/brains/vaults/disconnect")
    async def vaults_disconnect(request: Request):
        out, bad = await _call(cv.disconnect, str((await _body(request)).get("path") or ""))
        changed()
        return bad or {"ok": True, **out}

    app.include_router(router)
