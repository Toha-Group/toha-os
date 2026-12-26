"""Strict per-group scoped search over Obsidian Group Brain notes."""
from __future__ import annotations

import os
import re
from pathlib import Path

from tb_text import fold
from tb_vault import LABELS, NEWEST_MARKER

MAX_FILES = 3000
MAX_FILE_BYTES = 2 * 1024 * 1024
_BLOCK_SUFFIX_RE = re.compile(r"\s*\^[a-z]-[0-9a-f]+\s*$")
_TOKEN_SPLIT_RE = re.compile(r"[^a-z0-9]+")


def _norm_chat_id(value: object) -> str:
    raw = str(value or "").strip().lower()
    for prefix in ("telegram:", "zalo:", "zalo_personal:", "group:"):
        if raw.startswith(prefix):
            raw = raw[len(prefix):]
    return raw


def scope_for(caller: dict | None, state: dict) -> dict:
    """Resolve search visibility.

    - Inside a group chat: ONLY that group's own notes (even if the owner asks, because everyone in
      the group reads the answer).
      The same chat id under two accounts is two archives: the account the message came in on decides, and without
      one an id that fits several is refused rather than guessed.
    - Outside a group chat: only the owner may search across all groups; strangers are denied.
    """
    info = caller or {}
    is_group = bool(info.get("is_group"))
    channel = str(info.get("channel") or "").strip().lower()
    chat_id = _norm_chat_id(info.get("chat_id"))
    if is_group or (chat_id and channel in ("telegram", "zalo", "zalo_personal") and info.get("chat_type") == "group"):
        account = str(info.get("account_id") or "").strip()
        found = [g for g in (state.get("groups") or {}).values()
                 if str(g.get("channel") or "").lower() == channel and _norm_chat_id(g.get("group_id")) == chat_id
                 and (not account or str(g.get("account_id") or "").strip() == account)]
        if len(found) == 1 and found[0].get("note"):
            return {"kind": "group", "group": found[0]}
        if len(found) > 1:
            return {"kind": "deny", "reason": "Several accounts archive a group with this id, and this turn does not say which one."}
        return {"kind": "deny", "reason": "This group is not archived in Group Brain yet."}
    if info.get("is_owner") is True:
        return {"kind": "all"}
    return {"kind": "deny", "reason": "Only the owner may search the full Group Brain."}


def _walk_md(directory: Path, out: list[Path]) -> None:
    if not directory.is_dir() or directory.is_symlink():
        return
    try:
        entries = sorted(os.scandir(directory), key=lambda e: e.name)
    except OSError:
        return
    for entry in entries:
        if len(out) >= MAX_FILES or entry.name.startswith("."):
            continue
        if entry.is_symlink():
            continue
        p = Path(entry.path)
        if entry.is_dir(follow_symlinks=False):
            _walk_md(p, out)
        elif entry.is_file(follow_symlinks=False) and entry.name.endswith(".md"):
            out.append(p)


def search_vault(root: Path | str, scope: dict, query: str, limit: int = 12) -> list[dict]:
    """Search Markdown notes within `scope`, folding Vietnamese diacritics and blocking symlinks."""
    if not scope or scope.get("kind") == "deny":
        return []
    terms = []
    seen_terms = set()
    for token in _TOKEN_SPLIT_RE.split(fold(query)):
        if len(token) > 1 and token not in seen_terms:
            seen_terms.add(token)
            terms.append(token)
            if len(terms) >= 12:
                break
    if not terms:
        return []

    root_path = Path(root).resolve()
    files: list[Path] = []
    if scope["kind"] == "group":
        note_name = scope["group"]["note"]
        for lang_cfg in LABELS.values():
            dirs = lang_cfg["dirs"]
            cand = root_path / dirs["groups"] / f"{note_name}.md"
            if cand.is_file() and not cand.is_symlink():
                files.append(cand)
            _walk_md(root_path / dirs["raw"] / note_name, files)
    else:
        # Only what Group Brain wrote: the rest of the vault has its own search and its own rules.
        for lang_cfg in LABELS.values():
            for key, folder in lang_cfg["dirs"].items():
                if key != "home":
                    _walk_md(root_path / folder, files)

    raw_prefixes = tuple(f"{cfg['dirs']['raw']}/" for cfg in LABELS.values())
    hits = []
    for file_path in files:
        try:
            if file_path.stat().st_size > MAX_FILE_BYTES:
                continue
            text = file_path.read_text(encoding="utf-8")
        except OSError:
            continue
        rel = file_path.relative_to(root_path).as_posix()
        is_raw = rel.startswith(raw_prefixes)
        if scope["kind"] == "group" and not is_raw:
            # The owner writes private remarks at the top of the group's note; the whole group would read them here.
            text = text.partition(NEWEST_MARKER)[2]
        title_folded = fold(file_path.stem)
        for line in text.splitlines():
            if len(line) < 4 or line.startswith("%%") or line.startswith("---"):
                continue
            hay = fold(line)
            matched = sum(1 for t in terms if t in hay)
            if not matched:
                continue
            score = (matched / len(terms)) + (0.2 if any(t in title_folded for t in terms) else 0.0) + (0.0 if is_raw else 0.15)
            cleaned = _BLOCK_SUFFIX_RE.sub("", line)[:700]
            hits.append({"note": rel, "text": cleaned, "score": score})

    hits.sort(key=lambda h: (-h["score"], h["note"]))
    deduped = []
    seen = set()
    cap = max(1, min(30, int(limit or 12)))
    for h in hits:
        k = (h["note"], h["text"])
        if k in seen:
            continue
        seen.add(k)
        deduped.append({"note": h["note"], "text": h["text"]})
        if len(deduped) >= cap:
            break
    return deduped
