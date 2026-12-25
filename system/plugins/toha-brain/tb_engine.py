"""Background cursor ingestion and AI distillation engine for Group Brain."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from tb_distill import SYSTEM_PROMPT, build_prompt, parse_result
from tb_store import GroupBrainStore
from tb_text import redact, short_id
from tb_vault import GroupBrainVault


def _parse_metadata(raw) -> dict:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except ValueError:
            return {}
    return {}


def normalize_inbox_row(row: dict) -> Optional[dict]:
    """Convert a `conversations.messages_after` row into a normalized Group Brain message."""
    meta = _parse_metadata(row.get("metadata") if "metadata" in row else row.get("metadata_json"))
    text = str(row.get("text") or "").strip()
    revoked = bool(meta.get("deleted") or meta.get("revoked") or meta.get("undo") or row.get("message_type") == "deleted")
    edited = bool(meta.get("edited") or meta.get("edited_at"))
    if not text:
        mtype = str(row.get("message_type") or "").lower()
        if revoked:
            text = "(message revoked)"
        elif mtype and mtype != "text":
            text = f"({mtype})"
        else:
            return None
    msg_id = row.get("external_message_id") or f"row-{row.get('id')}"
    quote = ""
    if isinstance(meta.get("quote"), dict):
        quote = str(meta["quote"].get("text") or "")
    elif isinstance(meta.get("reply_to_text"), str):
        quote = meta["reply_to_text"]
    return {
        "row_id": int(row.get("id") or 0),
        "id": str(msg_id),
        "sender": str(row.get("sender_name") or row.get("sender_id") or "").strip(),
        "text": redact(text),
        "ts": float(row.get("created_at") or time.time()),
        "quote": redact(quote) if quote else "",
        "edited": edited,
        "revoked": revoked,
    }


class GroupBrainEngine:
    """Syncs group messages from Inbox to Obsidian raw logs, then distills batches with AI."""

    def __init__(
        self,
        store: GroupBrainStore,
        *,
        fetch_after: Callable[[str, str, str, int, int], list[dict]],
        resolve_brain_root: Callable[[str], Optional[Path]],
        complete_fn: Callable[[str, str], str],
        commit_fn: Optional[Callable[[Path, list[str], str], None]] = None,
        get_tz: Callable[[], str] = lambda: "Asia/Ho_Chi_Minh",
        get_lang: Callable[[], str] = lambda: "vi",
        clock: Callable[[], float] = time.time,
        log_fn: Callable[[str], None] = lambda _m: None,
    ):
        self.store = store
        self.fetch_after = fetch_after
        self.resolve_brain_root = resolve_brain_root
        self.complete_fn = complete_fn
        self.commit_fn = commit_fn
        self.get_tz = get_tz
        self.get_lang = get_lang
        self.clock = clock
        self.log = log_fn
        self._busy = threading.Lock()

    def _commit_vault(self, brain_root: Path, vault: GroupBrainVault, summary: str) -> None:
        if not vault.touched or not self.commit_fn:
            return
        try:
            self.commit_fn(brain_root, list(vault.touched), summary)
        except Exception as exc:
            self.log(f"git commit skipped: {exc}")

    def _is_tracked(self, key: str) -> bool:
        cfg = self.store.config.get("groups", {}).get(key)
        return bool(cfg and cfg.get("enabled"))

    def sync_group(self, cfg_entry: dict, *, force_distill: bool = False) -> dict:
        """Archive all unread messages for one group, then distill if due or forced."""
        brain_root = self.resolve_brain_root(cfg_entry.get("brain") or "")
        if not brain_root:
            return {"ok": False, "error": "Target brain folder not found"}

        g = self.store.ensure_group_state(cfg_entry)
        tz = self.get_tz()
        lang = self.get_lang()
        vault = GroupBrainVault(brain_root, tz_name=tz, lang=lang)
        vault.note_for(g, self.store.state)

        # 1. Resume any interrupted batch before reading new batches (crash-safe idempotency)
        if g.get("pending_batch"):
            vault.apply_batch(self.store.state, g, g["pending_batch"])
            vault.write_home(self.store.state, self._is_tracked, self.clock())
            g["pending_batch"] = None
            g["last_distilled_at"] = self.clock()
            g["last_error"] = ""
            self.store.save_state()
            self._commit_vault(brain_root, vault, f"toha-brain: resume batch for {g['note']}")

        # 2. Drain all unread messages from Inbox via cursor (handles >1,000 messages cleanly)
        archived_now = 0
        while True:
            rows = self.fetch_after(
                cfg_entry["channel"],
                cfg_entry["account_id"],
                cfg_entry["chat_id"],
                int(g.get("cursor_id") or 0),
                100,
            )
            if not rows:
                break
            batch_msgs = []
            max_row_id = int(g.get("cursor_id") or 0)
            for row in rows:
                rid = int(row.get("id") or 0)
                if rid > max_row_id:
                    max_row_id = rid
                norm = normalize_inbox_row(row)
                if norm:
                    batch_msgs.append(norm)
            if batch_msgs:
                vault.write_raw(g, batch_msgs)
                g.setdefault("pending_messages", []).extend(batch_msgs)
                g["message_count"] = int(g.get("message_count") or 0) + len(batch_msgs)
                g["last_message_at"] = max(float(g.get("last_message_at") or 0), batch_msgs[-1]["ts"])
                archived_now += len(batch_msgs)
            g["cursor_id"] = max_row_id
            self.store.save_state()
            if len(rows) < 100:
                break

        if archived_now > 0:
            vault.write_home(self.store.state, self._is_tracked, self.clock())
            self.store.save_state()
            self._commit_vault(brain_root, vault, f"toha-brain: archive {archived_now} messages for {g['note']}")

        # 3. Check whether AI distillation should run (never call AI when pending is empty)
        pending = g.get("pending_messages") or []
        if not pending:
            return {"ok": True, "archived": archived_now, "distilled": 0}

        batch_size = max(1, int(self.store.config.get("batch_size") or 40))
        batch_sec = max(60, int(self.store.config.get("batch_minutes") or 15) * 60)
        oldest_ts = float(pending[0].get("ts") or self.clock())
        due = force_distill or len(pending) >= batch_size or (self.clock() - oldest_ts) >= batch_sec
        if not due:
            return {"ok": True, "archived": archived_now, "distilled": 0}

        vault.sync_tasks(g)
        chunk = pending[:batch_size]
        open_ids = [t["id"] for t in g.get("tasks", []) if not t.get("done")]
        prompt = build_prompt(g, chunk, tz, output_lang=lang)
        try:
            raw_reply = self.complete_fn(SYSTEM_PROMPT, prompt)
            parsed = parse_result(raw_reply, len(chunk), open_ids)
        except Exception as exc:
            g["last_error"] = str(exc)[:300]
            self.store.save_state()
            return {"ok": False, "archived": archived_now, "distilled": 0, "error": g["last_error"]}

        batch_id = short_id(f"{g['key']}|{chunk[0]['id']}|{chunk[-1]['id']}|{len(chunk)}", 12)
        batch_obj = {"id": batch_id, "messages": chunk, "result": parsed}
        # Persist pending_batch BEFORE writing vault notes so a crash mid-write resumes cleanly.
        g["pending_batch"] = batch_obj
        g["pending_messages"] = pending[len(chunk):]
        self.store.save_state()

        vault2 = GroupBrainVault(brain_root, tz_name=tz, lang=lang)
        vault2.apply_batch(self.store.state, g, batch_obj)
        vault2.write_home(self.store.state, self._is_tracked, self.clock())
        g["pending_batch"] = None
        g["last_distilled_at"] = self.clock()
        g["last_error"] = ""
        self.store.save_state()
        self._commit_vault(brain_root, vault2, f"toha-brain: distill {len(chunk)} messages for {g['note']}")
        return {"ok": True, "archived": archived_now, "distilled": len(chunk)}

    def tick(self, *, force_distill: bool = False, only_key: str = "") -> dict:
        if not self._busy.acquire(blocking=False):
            return {"ok": True, "skipped": "busy"}
        try:
            self.store.reload_config()
            self.store.beat()
            if not self.store.config.get("enabled", True):
                return {"ok": True, "skipped": "disabled"}
            results = {}
            for key, entry in list((self.store.config.get("groups") or {}).items()):
                if only_key and key != only_key:
                    continue
                if not entry.get("enabled"):
                    continue
                results[key] = self.sync_group(entry, force_distill=force_distill)
            return {"ok": True, "results": results}
        finally:
            self._busy.release()
