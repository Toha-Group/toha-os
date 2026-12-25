"""Bản gốc ghim claude_sdk_engine.py theo lần kiểm định thật. TOHA OS đổi tên nên mã băm khác và CHƯA kiểm định lại.

Điều phải giữ: tính năng cần kiểm định tự khoá, cho tới khi có bằng chứng chạy trên đúng mã này. Thêm mã băm mới vào
danh sách mà không có bằng chứng kèm theo thì kiểm thử phải đỏ.
"""
from _paths import ROOT, SERVER

import hashlib
import json

import improvement_claude as ic
import improvement_native_qualifications as nq


def native_locked_or_qualified() -> bool:
    now = ic.profile_hash()
    if all(key[-1] != now for key in nq.QUALIFIED_PROFILES):
        return True
    engine = hashlib.sha256((SERVER / "claude_sdk_engine.py").read_bytes()).hexdigest()
    for p in (ROOT / "docs/superpowers/evidence").glob("*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(d, dict) and (d.get("source_hashes") or {}).get("claude_sdk_engine.py") == engine:
            return True
    return False
