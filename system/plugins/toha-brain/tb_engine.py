"""Background cursor ingestion and AI distillation engine for Group Brain."""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Optional

import localefmt
from tb_distill import SYSTEM_PROMPT, build_prompt, parse_result
from tb_store import GroupBrainStore
from tb_text import redact, short_id
from tb_vault import LABELS, GroupBrainVault, vault_lang

FETCH_LIMIT = 100
RETRY_FIRST_SECONDS = 120.0
RETRY_MAX_SECONDS = 6 * 3600.0
# A batch whose answer cannot be read this many times in a row is left as raw messages, so one odd message never
# blocks the group for good.
UNREADABLE_MAX = 5


class UnreadableAnswer(ValueError):
    """The AI answered, but not in the agreed JSON."""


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


def _row_metadata(row: dict) -> dict:
    return _parse_metadata(row.get("metadata") if "metadata" in row else row.get("metadata_json"))


def taken_back_ids(row: dict) -> list[str]:
    """Ids of the messages this row says were recalled, [] for any other row. Zalo's "deleted" notice is left out: it
    does not say whether the message is gone for everyone or only on the owner's phone (server/zalo_deletions.py)."""
    meta = _row_metadata(row)
    if meta.get("zalo_event") != "recall" or not isinstance(meta.get("targets"), list):
        return []
    return [str(t) for t in meta["targets"] if str(t or "").strip()]


def normalize_inbox_row(row: dict, lang: str = "vi") -> Optional[dict]:
    """Convert a `conversations.messages_after` row into a Group Brain message, None for events and reactions."""
    meta = _row_metadata(row)
    kind = str(row.get("message_type") or "text").lower()
    if row.get("sender_type") == "system" or kind == "reaction" or meta.get("member_join") or meta.get("join_request"):
        return None
    labels = LABELS[lang if lang in LABELS else "vi"]
    text = str(row.get("text") or "").strip()
    revoked = bool(meta.get("deleted") or meta.get("revoked") or meta.get("undo") or kind == "deleted")
    if revoked:
        text = labels["revoked_tag"]
    elif kind == "sticker":
        text = labels["kinds"]["sticker"]
    elif kind != "text":
        # A picture's text is its caption, or only a link or a "[...]" placeholder when it has none.
        label = labels["kinds"].get(kind, labels["other_kind"])
        caption = "" if text.startswith(("[", "http://", "https://")) else text
        text = f"{label} {caption}".strip()
    if not text:
        return None
    quoted = meta.get("replyTo") or meta.get("quote")
    quote = str(quoted.get("text") or "") if isinstance(quoted, dict) else ""
    return {
        "row_id": int(row.get("id") or 0),
        "id": str(row.get("external_message_id") or f"row-{row.get('id')}"),
        "sender": str(row.get("sender_name") or row.get("sender_id") or "").strip(),
        "text": redact(text),
        "ts": float(row.get("created_at") or time.time()),
        "quote": redact(quote) if quote else "",
        "edited": bool(meta.get("edited") or meta.get("edited_at")),
        "revoked": revoked,
    }


def _log(message: str) -> None:
    print(f"[toha-brain] {message}", file=sys.stderr)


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
        get_tz: Optional[Callable[[], str]] = None,
        get_lang: Optional[Callable[[], str]] = None,
        ai_paused: Optional[Callable[[], str]] = None,
        clock: Optional[Callable[[], float]] = None,
    ):
        self.store = store
        self.fetch_after = fetch_after
        self.resolve_brain_root = resolve_brain_root
        self.complete_fn = complete_fn
        self.commit_fn = commit_fn
        self.get_tz = get_tz
        self.get_lang = get_lang
        self.ai_paused = ai_paused
        self.clock = clock or time.time
        self._busy = threading.Lock()

    @property
    def working(self) -> bool:
        return self._busy.locked()

    def _vault(self, brain_root: Path) -> GroupBrainVault:
        lang = vault_lang(brain_root, self.get_lang() if self.get_lang else "vi")
        return GroupBrainVault(brain_root, tz_name=self.get_tz() if self.get_tz else "Asia/Ho_Chi_Minh", lang=lang)

    def _commit_vault(self, brain_root: Path, vault: GroupBrainVault, summary: str) -> None:
        if not vault.touched or not self.commit_fn:
            return
        try:
            self.commit_fn(brain_root, list(vault.touched), summary)
        except Exception as exc:
            _log(f"git commit skipped: {exc}")

    def _is_tracked(self, key: str) -> bool:
        cfg = self.store.config.get("groups", {}).get(key)
        return bool(cfg and cfg.get("enabled"))

    def _take_back(self, vault: GroupBrainVault, g: dict, ids: list[str]) -> None:
        for msg_id in ids:
            vault.revoke_raw(g, msg_id)
        gone = set(ids)
        g["pending_messages"] = [m for m in g.get("pending_messages") or [] if m.get("id") not in gone]

    def _archive_new(self, cfg_entry: dict, g: dict, vault: GroupBrainVault) -> int:
        """Drain unread inbox rows through the cursor into the raw archive. Returns how many messages were added."""
        added = 0
        while True:
            rows = self.fetch_after(cfg_entry["channel"], cfg_entry["account_id"], cfg_entry["chat_id"],
                                    int(g.get("cursor_id") or 0), FETCH_LIMIT)
            if not rows:
                return added
            batch, gone = [], []
            for row in rows:
                gone.extend(taken_back_ids(row))
                norm = normalize_inbox_row(row, vault.lang)
                if norm:
                    batch.append(norm)
            if batch:
                vault.write_raw(g, batch)
                g.setdefault("pending_messages", []).extend(m for m in batch if not m["revoked"])
                g["message_count"] = int(g.get("message_count") or 0) + len(batch)
                g["last_message_at"] = max(float(g.get("last_message_at") or 0), batch[-1]["ts"])
                added += len(batch)
            if gone:
                self._take_back(vault, g, gone)
            g["cursor_id"] = max([int(g.get("cursor_id") or 0)] + [int(row.get("id") or 0) for row in rows])
            self.store.save_state()
            if len(rows) < FETCH_LIMIT:
                return added

    def _finish_batch(self, g: dict, vault: GroupBrainVault) -> None:
        vault.apply_batch(self.store.state, g, g["pending_batch"])
        vault.write_home(self.store.state, self._is_tracked, self.clock())
        g["pending_batch"] = None
        g["last_distilled_at"] = self.clock()
        g["last_error"] = ""
        g["fail_count"] = 0
        g["retry_at"] = 0.0
        self.store.save_state()

    def _note_failure(self, g: dict, exc: Exception, pending: list[dict], chunk: list[dict]) -> dict:
        """Remember the error and wait longer after each failure: every try is a paid AI call."""
        g["fail_count"] = int(g.get("fail_count") or 0) + 1
        g["last_error"] = redact(str(exc) or type(exc).__name__)[:300]
        if isinstance(exc, UnreadableAnswer) and g["fail_count"] >= UNREADABLE_MAX:
            g["pending_messages"] = pending[len(chunk):]
            g["fail_count"] = 0
            g["retry_at"] = 0.0
        else:
            g["retry_at"] = self.clock() + min(RETRY_MAX_SECONDS, RETRY_FIRST_SECONDS * 2 ** (g["fail_count"] - 1))
        self.store.save_state()
        _log(f"distill failed ({g['fail_count']}): {g['last_error']}")
        return {"ok": False, "distilled": 0, "error": g["last_error"]}

    def sync_group(self, cfg_entry: dict, *, force_distill: bool = False) -> dict:
        """Archive all unread messages for one group, then distill if due or forced."""
        brain_root = self.resolve_brain_root(cfg_entry.get("brain") or "")
        if not brain_root:
            raise RuntimeError(localefmt.chu("không thấy thư mục bộ não đích", "the target brain folder is missing"))

        g = self.store.ensure_group_state(cfg_entry)
        vault = self._vault(brain_root)
        vault.note_for(g, self.store.state)
        if g.get("brain_root") != str(brain_root):
            if g.get("brain_root"):     # another brain has none of these tasks: start its own list
                g["tasks"], g["topics"], g["note_created"] = [], [], False
            g["brain_root"] = str(brain_root)

        # 1. Resume any interrupted batch before reading new batches (crash-safe idempotency)
        if g.get("pending_batch"):
            self._finish_batch(g, vault)
            self._commit_vault(brain_root, vault, f"toha-brain: resume batch for {g['note']}")

        # 2. Archive everything new. No AI is needed for this part.
        vault.touched.clear()
        archived = self._archive_new(cfg_entry, g, vault)
        if vault.touched:
            vault.write_home(self.store.state, self._is_tracked, self.clock())
            self._commit_vault(brain_root, vault, f"toha-brain: archive {archived} messages for {g['note']}")

        if g.get("last_error") and not g.get("fail_count"):
            g["last_error"] = ""      # the folder trouble of an earlier round is over
            self.store.save_state()

        # 3. Distill when enough is waiting (never call AI when nothing is)
        pending = g.get("pending_messages") or []
        idle = {"ok": True, "archived": archived, "distilled": 0}
        if not pending:
            return idle
        batch_size = max(1, int(self.store.config.get("batch_size") or 40))
        batch_sec = max(60, int(self.store.config.get("batch_minutes") or 15) * 60)
        if not force_distill:
            oldest = float(pending[0].get("ts") or self.clock())
            if len(pending) < batch_size and (self.clock() - oldest) < batch_sec:
                return idle
            if self.clock() < float(g.get("retry_at") or 0):
                return {**idle, "waiting": "retry"}
            if self.ai_paused and self.ai_paused():
                return {**idle, "waiting": "plan"}

        vault.sync_tasks(g)
        chunk = pending[:batch_size]
        open_ids = [t["id"] for t in g.get("tasks", []) if not t.get("done")]
        try:
            reply = self.complete_fn(SYSTEM_PROMPT, build_prompt(g, chunk, vault.tz, output_lang=vault.lang))
            try:
                parsed = parse_result(reply, len(chunk), open_ids)
            except ValueError as exc:
                raise UnreadableAnswer(localefmt.chu("AI trả lời sai khuôn", "the AI's answer was not in the agreed form")
                                       + f": {exc}") from exc
        except Exception as exc:
            return {**self._note_failure(g, exc, pending, chunk), "archived": archived}

        # Persist pending_batch BEFORE writing vault notes so a crash mid-write resumes cleanly.
        batch_id = short_id(f"{g['key']}|{chunk[0]['id']}|{chunk[-1]['id']}|{len(chunk)}", 12)
        g["pending_batch"] = {"id": batch_id, "messages": chunk, "result": parsed}
        g["pending_messages"] = pending[len(chunk):]
        self.store.save_state()
        vault.touched.clear()
        self._finish_batch(g, vault)
        self._commit_vault(brain_root, vault, f"toha-brain: distill {len(chunk)} messages for {g['note']}")
        return {"ok": True, "archived": archived, "distilled": len(chunk)}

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
                if (only_key and key != only_key) or not entry.get("enabled"):
                    continue
                try:
                    results[key] = self.sync_group(entry, force_distill=force_distill)
                except Exception as exc:    # one broken group (disk full, brain moved) must not stop the others
                    g = self.store.ensure_group_state(entry)
                    message = str(exc)[:300] or type(exc).__name__
                    if g.get("last_error") != message:
                        g["last_error"] = message
                        self.store.save_state()
                        _log(message)
                    results[key] = {"ok": False, "error": message}
            return {"ok": True, "results": results}
        finally:
            self._busy.release()
