"""Background cursor ingestion and AI distillation engine for Group Brain."""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Optional

import localefmt
import tb_due
import tb_gaps
import tb_profile
from tb_distill import SYSTEM_PROMPT, build_prompt, parse_result, service_problem
from tb_store import GroupBrainStore
from tb_text import (FOLLOW_SECONDS, hidden_values, hide_alone, hide_follow_up, local_time, looks_like_secret, names_secret,
                     points_back, redact, short_id, speaks_of_secrets)
from tb_vault import LABELS, GroupBrainVault, raw_block_id, vault_lang

FETCH_LIMIT = 100
RETRY_FIRST_SECONDS = 120.0
RETRY_MAX_SECONDS = 6 * 3600.0
# A used-up plan comes back after hours, not minutes.
SERVICE_RETRY_FIRST_SECONDS = 900.0
# A batch whose answer cannot be read this many times is set aside, so one odd message never blocks the group. It is
# kept: tried again by itself once, later, and each time the owner presses "Distill now".
UNREADABLE_MAX = 5
GAPS_EVERY_SECONDS = 300.0
VOICE_TRIES = 3        # then the owner is asked to listen to it; the other messages do not wait longer than that
VOICE_RETRY_SECONDS = 120.0
VOICE_CODE_WORDS = 12   # a password was just spoken of and somebody says no more than this: it may be the password
MAX_FILES = 3          # documents read in one AI call; the messages from the next one on go into another call
REMIND_RETRY_SECONDS = 600.0    # the bell did not take a notice: not every round, still the same morning
SET_ASIDE_RETRY_SECONDS = 6 * 3600.0
REMEMBERED_IDS = 2000
# Raise it when the hiding rules learn something: every group's old messages are then read again (`_clean_old_secrets`).
HIDING_RULES = 4
NAMED_AFTER_SECONDS = 120.0     # "476128", then "mã OTP đó"


class UnreadableAnswer(ValueError):
    """The AI answered, but not in the agreed JSON."""


class ServiceProblem(RuntimeError):
    """The AI service answered with a sentence about the plan, the account or itself. The messages are fine: they wait."""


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
    msg = _plain_row(row, lang)
    return msg and {**msg, "text": redact(msg["text"]), "quote": redact(msg["quote"])}


def _plain_row(row: dict, lang: str) -> Optional[dict]:
    """`normalize_inbox_row` with secrets still readable. Never stored, never sent."""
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
    quote_id = ""
    if isinstance(quoted, dict):
        quote_id = str(quoted.get("msgId") or quoted.get("globalMsgId") or quoted.get("id") or "").strip()
    return {
        "row_id": int(row.get("id") or 0),
        "id": str(row.get("external_message_id") or f"row-{row.get('id')}"),
        "sender": str(row.get("sender_name") or row.get("sender_id") or "").strip(),
        "sender_id": str(row.get("sender_id") or row.get("sender_name") or "").strip(),
        "text": text,
        "ts": float(row.get("created_at") or time.time()),
        "quote": quote,
        "quote_id": quote_id,
        "edited": bool(meta.get("edited") or meta.get("edited_at")),
        "revoked": revoked,
        "by_bot": row.get("sender_type") == "ai",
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
        is_group: Optional[Callable[[str, str, str], Optional[bool]]] = None,
        forget_fn: Optional[Callable[[str, str, str, list[str]], None]] = None,
        fetch_edited: Optional[Callable[[str, str, str, float], list[dict]]] = None,
        clock: Optional[Callable[[], float]] = None,
        owner_says: Optional[Callable[[str, str, str], list[str]]] = None,
        read_file: Optional[Callable[[str, str, str, str], Optional[str]]] = None,
        hear_voice: Optional[Callable[[str, str, str, str], Optional[dict]]] = None,
        tell_owner: Optional[Callable[..., str]] = None,
        outages: Optional[Callable[[str], list]] = None,
        mention: Optional[Callable[[str, str], bool]] = None,
        notice_filed: Optional[Callable[[str], bool]] = None,
    ):
        self.store = store
        self.fetch_after = fetch_after
        self.resolve_brain_root = resolve_brain_root
        self.complete_fn = complete_fn
        self.commit_fn = commit_fn
        self.get_tz = get_tz
        self.get_lang = get_lang
        self.ai_paused = ai_paused
        self.is_group = is_group        # whether a chat is a group: None when the inbox does not know it, raises when unreadable
        self.forget_fn = forget_fn      # empties recalled messages in the inbox
        self.fetch_edited = fetch_edited    # messages edited in the chat after a moment, the oldest edit first
        self.clock = clock or time.time
        self.read_file = read_file          # the text of a document sent in a group, "" when it cannot be read, None when it is none
        self.hear_voice = hear_voice        # what a voice message says: {"text"} or {"why"}, None when it is none
        self.outages = outages              # when a personal Zalo account was not connected: [(from, to)]
        self.mention = mention              # a quiet line in the owner's bell
        self._gaps_at = 0.0
        self.tell_owner = tell_owner        # a notice for the owner, see server/group_brain_bridge.py
        self.notice_filed = notice_filed    # whether the bell has the notice of this key
        self.owner_says = owner_says        # what the owner says about a group, in the owner's own words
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

    def _take_back(self, cfg_entry: dict, g: dict, vault: GroupBrainVault, ids: list[str]) -> None:
        """Messages recalled in the chat leave the archive, the notes, everything waiting and the inbox."""
        gone = {raw_block_id(i) for i in ids}
        remembered = dict.fromkeys([*(g.get("recalled") or []), *sorted(gone)])
        g["recalled"] = list(remembered)[-REMEMBERED_IDS:]
        waiting = g.get("pending_batch")
        if waiting:     # an app that stopped half way may have written part of it already
            g.setdefault("batches", {})[f"b-{short_id(waiting['id'])}"] = [raw_block_id(m["id"]) for m in waiting["messages"]]
        touched, _texts = vault.take_back(self.store.state, g, gone)

        def clean(messages: list[dict]) -> list[dict]:
            left = [m for m in messages if raw_block_id(m["id"]) not in gone]
            return [{**m, "quote": ""} if raw_block_id(m["id"]) in touched else m for m in left]

        g["pending_messages"] = clean(g.get("pending_messages") or [])
        g["failed_batches"] = [{**f, "messages": left} for f in g.get("failed_batches") or [] if (left := clean(f["messages"]))]
        if waiting:
            self._strip_batch(waiting, touched, vault)
        if self.forget_fn:
            self.forget_fn(cfg_entry["channel"], cfg_entry["account_id"], cfg_entry["chat_id"], ids)

    @staticmethod
    def _strip_batch(batch: dict, touched: set[str], vault: GroupBrainVault) -> None:
        """Drop from an AI answer what rests on recalled messages. The messages stay in place, emptied: the answer refers
        to them by position. The summary covers all of them, so it goes too."""
        hit = {n for n, m in enumerate(batch["messages"], 1) if raw_block_id(m["id"]) in touched}
        if not hit:
            return
        batch["messages"] = [{**m, "text": "", "quote": ""} if n in hit else m for n, m in enumerate(batch["messages"], 1)]
        result, facts = batch["result"], False
        for key in ("decisions", "tasks", "knowledge", "customers", "questions"):
            result[key] = [item for item in result.get(key) or [] if not hit.intersection(item["refs"])]
            facts = facts or bool(result[key])
        tb_profile.strip(result, hit)
        result["summary"] = vault.L["summary_removed"] if facts else ""

    def _sweep_old_recalls(self, cfg_entry: dict, g: dict, vault: GroupBrainVault) -> None:
        """Once per group: versions before 1.0.2 emptied only the raw line of a recalled message."""
        if g.get("recall_swept"):
            return
        ids = [i for row in self._all_rows(cfg_entry) for i in taken_back_ids(row)]
        if ids:
            self._take_back(cfg_entry, g, vault, ids)
        left = vault.revoked_ids(g) - {raw_block_id(i) for i in ids}     # the inbox no longer has the notice
        if left:
            vault.take_back(self.store.state, g, left)
        g["recall_swept"] = True
        self.store.save_state()

    def _all_rows(self, cfg_entry: dict):
        after = 0
        while rows := self.fetch_after(cfg_entry["channel"], cfg_entry["account_id"], cfg_entry["chat_id"], after, FETCH_LIMIT):
            yield from rows
            last = max(int(row.get("id") or 0) for row in rows)
            if len(rows) < FETCH_LIMIT or last <= after:
                return
            after = last

    def _clean_old_secrets(self, cfg_entry: dict, g: dict, vault: GroupBrainVault) -> None:
        """Messages archived under older hiding rules, or by an older version after a rollback, are read again from the
        inbox with today's rules, before any of them can go to the AI. Only the values go: from the messages that wait,
        from a saved answer, and from the lines this plugin wrote. Every step gives the same result when run twice, and
        the mark is saved last, so a run that was cut off starts over."""
        upto = int(g.get("cursor_id") or 0)
        if g.get("secrets_checked") == [HIDING_RULES, upto]:
            return
        fresh = {"recalled": g.get("recalled") or []}
        fixes: dict[str, dict] = {}
        clean: dict[str, dict] = {}
        plain: dict[str, dict] = {}
        before: list[dict] = []

        def note(msg: dict) -> None:
            bid = raw_block_id(msg["id"])
            values = hidden_values(plain[bid]["text"], msg["text"])
            quote = msg["quote"] == "[redacted]" and plain[bid]["quote"] != ""
            if values or quote:
                fixes[bid], clean[bid] = {"values": values, "quote": quote}, msg

        seen: set[str] = set()
        for row in self._all_rows(cfg_entry):
            if int(row.get("id") or 0) > upto:
                break
            old = _plain_row(row, vault.lang)
            if not old or old["revoked"]:
                continue
            bid = raw_block_id(old["id"])
            seen.add(bid)
            plain[bid] = old
            msg = {**old, "text": redact(old["text"]), "quote": redact(old["quote"])}
            earlier = self._hide_secrets(fresh, msg, before)
            for changed in (earlier, msg):
                if changed:
                    note(changed)
            before.append(msg)
            if len(before) > 50:
                plain.pop(raw_block_id(before.pop(0)["id"]), None)

        waiting = g.get("pending_batch")
        kept = [g.get("pending_messages") or [], *(f["messages"] for f in g.get("failed_batches") or []),
                *([waiting["messages"]] if waiting else [])]
        lost: dict = {}
        doubtful = 0
        for m in sorted((m for messages in kept for m in messages), key=lambda m: (int(m.get("row_id") or 0), float(m.get("ts") or 0))):
            bid = raw_block_id(m["id"])
            if bid in clean:
                m.update(text=clean[bid]["text"], quote=clean[bid]["quote"])
                continue
            text = m["text"] = redact(m.get("text"))
            m["quote"] = redact(m.get("quote"))
            if bid in seen or "[redacted" in text:
                continue
            # The inbox no longer has it: judge by what waits beside it. A value nobody named is not sent either, and
            # the archive keeps it for the owner to look at.
            m["text"] = hide_follow_up(lost, str(m.get("sender_id") or m.get("sender") or ""), text, float(m.get("ts") or 0))
            if m["text"] != text:
                fixes[bid] = {"values": hidden_values(text, m["text"]), "quote": False}
            elif looks_like_secret(text):
                m["text"] = hide_alone(text, bare=False)
                doubtful += 1

        values = {v for fix in fixes.values() for v in fix["values"]}
        long = sorted((v for v in values if len(v) >= 6), key=len, reverse=True)

        def strip(value):
            if isinstance(value, str):
                for secret in long:
                    value = value.replace(secret, "[redacted]")
                return value
            if isinstance(value, list):
                return [strip(x) for x in value]
            return {k: strip(v) for k, v in value.items()} if isinstance(value, dict) else value

        if waiting:
            waiting["result"] = strip(waiting["result"])
        for task in g.get("tasks") or []:
            task["text"] = strip(task.get("text") or "")
        g["topics"] = [topic for topic in g.get("topics") or [] if strip(topic) == topic]
        if long and g.get("profile"):
            g["profile"] = strip(g["profile"])
            vault.write_profile(g)
        lines = left = 0
        if fixes:
            lines, left = vault.hide_values(g, fixes)
        if lines or left or doubtful:
            was = g.get("old_secrets") or {}
            g["old_secrets"] = {"at": self.clock(), "hidden": int(was.get("hidden") or 0) + lines, "left": left,
                                "doubtful": int(was.get("doubtful") or 0) + doubtful}
        g["hidden_ids"] = list(dict.fromkeys([*(g.get("hidden_ids") or []), *(fresh.get("hidden_ids") or [])]))[-REMEMBERED_IDS:]
        g["secret_named"] = fresh.get("secret_named") or lost
        if seen or not upto:        # an inbox that could not be read now is read again next round
            g["secrets_checked"] = [HIDING_RULES, upto]
        self.store.save_state()

    def _hide_secrets(self, g: dict, msg: dict, before: list[dict]) -> Optional[dict]:
        """What `redact` cannot see in one message alone: a value sent after its name, and a quote of a hidden message.
        Returns the message of `before` (the oldest first) that this one says was a secret, now hidden, None if none."""
        earlier = None
        hidden = g.setdefault("hidden_ids", [])
        clean = msg["text"]
        if not msg["revoked"]:
            clean = hide_follow_up(g.setdefault("secret_named", {}), msg["sender_id"], msg["text"], msg["ts"])
        if clean != msg["text"]:
            msg["text"] = clean
            hidden.append(raw_block_id(msg["id"]))
        elif not msg["revoked"] and names_secret(clean):
            earlier = self._named_too_late(msg, before)
            if earlier:
                hidden.append(raw_block_id(earlier["id"]))
        del hidden[:-REMEMBERED_IDS]
        if msg["quote"]:
            target = raw_block_id(msg["quote_id"]) if msg["quote_id"] else ""
            if target and target in (g.get("recalled") or []):
                msg["quote"] = ""
            elif target in hidden or looks_like_secret(msg["quote"]) or (
                    not target and hidden and hide_alone(msg["quote"], bare=False) != msg["quote"]):
                msg["quote"] = "[redacted]"
            if target:
                quotes = g.setdefault("quotes", {})
                quotes[raw_block_id(msg["id"])] = target
                for old in list(quotes)[:-REMEMBERED_IDS]:
                    del quotes[old]
        return earlier

    @staticmethod
    def _named_too_late(msg: dict, before: list[dict]) -> Optional[dict]:
        """The sender's message right before `msg`, when it was the secret `msg` names: "476128", then "mã OTP đó", or a
        name that reached the inbox after its value."""
        last = next((m for m in reversed(before) if m.get("sender_id") == msg["sender_id"]), None)
        if not last or abs(msg["ts"] - last["ts"]) > NAMED_AFTER_SECONDS or not (points_back(msg["text"]) or msg["ts"] < last["ts"]):
            return None
        clean = hide_alone(last["text"], bare=False) if looks_like_secret(last["text"]) else last["text"]
        if clean == last["text"]:
            return None
        last["text"] = clean
        return last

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
                    before = [*(g.get("pending_messages") or [])[-50:], *batch]
                    texts = {id(m): m["text"] for m in before}
                    earlier = self._hide_secrets(g, norm, before)
                    if earlier and not any(m is earlier for m in batch):        # its line is in the archive already
                        vault.hide_values(g, {raw_block_id(earlier["id"]): {
                            "values": hidden_values(texts[id(earlier)], earlier["text"]), "quote": False}})
                    batch.append(norm)
            if batch:
                vault.write_raw(g, batch)
                g.setdefault("pending_messages", []).extend(m for m in batch if not m["revoked"])
                g["message_count"] = int(g.get("message_count") or 0) + len(batch)
                g["last_message_at"] = max(float(g.get("last_message_at") or 0), batch[-1]["ts"])
                added += len(batch)
            if gone:
                self._take_back(cfg_entry, g, vault, gone)
            g["cursor_id"] = max([int(g.get("cursor_id") or 0)] + [int(row.get("id") or 0) for row in rows])
            g["secrets_checked"] = [HIDING_RULES, g["cursor_id"]]
            self.store.save_state()
            if len(rows) < FETCH_LIMIT:
                return added

    def _apply_edits(self, cfg_entry: dict, g: dict, vault: GroupBrainVault) -> None:
        """A message edited after it was archived: its line gets the new text, what the AI made from the old text goes,
        and the message waits for the AI again."""
        if not self.fetch_edited:
            return
        rows = self.fetch_edited(cfg_entry["channel"], cfg_entry["account_id"], cfg_entry["chat_id"], float(g.get("edits_seen") or 0))
        for row in rows:
            msg = normalize_inbox_row(row, vault.lang)
            bid = raw_block_id(msg["id"]) if msg else ""
            if msg and not msg["revoked"] and bid not in (g.get("recalled") or []):
                if bid in (g.get("hidden_ids") or []):
                    msg["text"] = hide_alone(msg["text"])       # a code sent wrong and corrected is still a code
                self._apply_edit(g, vault, msg, bid)
            g["edits_seen"] = max(float(g.get("edits_seen") or 0), float(_row_metadata(row).get("edited_at") or 0))
        if rows:
            self.store.save_state()

    def _apply_edit(self, g: dict, vault: GroupBrainVault, msg: dict, bid: str) -> None:
        waiting = g.get("pending_batch")
        if waiting:     # an app that stopped half way may have written part of it already
            g.setdefault("batches", {})[f"b-{short_id(waiting['id'])}"] = [raw_block_id(m["id"]) for m in waiting["messages"]]
        if not vault.rewrite(self.store.state, g, msg):
            return
        if waiting:
            self._strip_batch(waiting, {bid}, vault)
        lists = [g.setdefault("pending_messages", []), *(f["messages"] for f in g.get("failed_batches") or [])]
        for messages in lists:
            for m in messages:
                if raw_block_id(m["id"]) == bid:
                    m.update(text=msg["text"], edited=True)
                    return
        g["pending_messages"].append({**msg, "quote": ""})

    def _archive(self, cfg_entry: dict, g: dict, vault: GroupBrainVault, brain_root: Path) -> int:
        vault.touched.clear()
        archived = self._archive_new(cfg_entry, g, vault)
        self._apply_edits(cfg_entry, g, vault)
        if vault.touched:
            vault.write_home(self.store.state, self._is_tracked, self.clock())
            self._commit_vault(brain_root, vault, f"toha-brain: archive {archived} messages for {g['note']}")
        return archived

    def _finish_batch(self, g: dict, vault: GroupBrainVault, brain_root: Path) -> None:
        count = len(g["pending_batch"]["messages"])
        vault.touched.clear()
        vault.apply_batch(self.store.state, g, g["pending_batch"])
        vault.apply_profile(g, g["pending_batch"])
        vault.write_home(self.store.state, self._is_tracked, self.clock())
        g["pending_batch"] = None
        g["last_distilled_at"] = self.clock()
        g["last_error"] = ""
        g["fail_count"] = g["unreadable"] = 0
        g["retry_at"] = 0.0
        self.store.save_state()
        self._commit_vault(brain_root, vault, f"toha-brain: distill {count} messages for {g['note']}")

    def _note_failure(self, g: dict, exc: Exception, chunk: list[dict], failed: Optional[dict]) -> dict:
        """Remember the error and wait longer after each failure: every try is a paid AI call."""
        error = redact(str(exc) or type(exc).__name__)[:300]
        unreadable = isinstance(exc, UnreadableAnswer)
        tries = int(g.get("fail_count") or 0) + 1
        if unreadable and failed is not None:
            asked = {m["id"] for m in chunk}
            rest = [m for m in failed["messages"] if m["id"] not in asked]
            failed.update(messages=chunk, error=error, at=self.clock(), tries=int(failed.get("tries") or 0) + 1)
            if rest:        # not sent this time, so not tried; it waits as long, the next answer may be as bad
                g["failed_batches"].append({**failed, "messages": rest, "tries": 0})
        else:
            g["fail_count"], g["last_error"] = tries, error
            first = SERVICE_RETRY_FIRST_SECONDS if isinstance(exc, ServiceProblem) else RETRY_FIRST_SECONDS
            g["retry_at"] = self.clock() + min(RETRY_MAX_SECONDS, first * 2 ** min(tries - 1, 20))
            g["unreadable"] = int(g.get("unreadable") or 0) + (1 if unreadable else 0)
            if g["unreadable"] >= UNREADABLE_MAX:
                self._remove_pending(g, chunk)
                if chunk:
                    g.setdefault("failed_batches", []).append({"messages": chunk, "error": error, "at": self.clock(), "tries": 1})
                g["fail_count"] = g["unreadable"] = 0
                g["retry_at"] = 0.0
        self.store.save_state()
        _log(f"distill failed ({tries}): {error}")
        return {"ok": False, "distilled": 0, "error": error}

    @staticmethod
    def _remove_pending(g: dict, chunk: list[dict]) -> None:
        taken = {m["id"] for m in chunk}
        g["pending_messages"] = [m for m in g.get("pending_messages") or [] if m["id"] not in taken]

    def _check_is_group(self, cfg_entry: dict, g: dict) -> None:
        """Only group chats are archived, whatever the settings file says. Raises with the reason for the page."""
        if self.is_group is None:
            return
        known = self.is_group(cfg_entry["channel"], cfg_entry["account_id"], cfg_entry["chat_id"])
        if known:
            return
        if known is False:      # nothing of a private chat may wait here for the AI
            if g.get("pending_messages") or g.get("pending_batch") or g.get("failed_batches"):
                g["pending_messages"], g["pending_batch"], g["failed_batches"] = [], None, []
                self.store.save_state()
            raise RuntimeError(localefmt.chu("Đây là chat riêng, Bộ não nhóm chỉ ghi nhóm chat. Hãy tắt dòng này.",
                                             "This is a private chat, Group Brain only archives group chats. Turn this row off."))
        raise RuntimeError(localefmt.chu("Không thấy nhóm này trong hộp thư", "This group is not in the inbox"))

    def _files_of(self, cfg_entry: dict, chunk: list[dict]) -> tuple[dict, dict, int]:
        """The documents in `chunk`, for a group whose files the owner lets Group Brain read: ({message id: text},
        {message id: why it was not read}, how many messages of `chunk` this AI call takes). The texts are fetched for
        this one call and kept nowhere: a recalled one is already gone from the inbox."""
        texts: dict = {}
        unread: dict = {}
        if not self.read_file or not cfg_entry.get("read_files"):
            return texts, unread, len(chunk)
        labels = tuple(lang["kinds"]["file"] for lang in LABELS.values())
        for n, msg in enumerate(chunk):
            if msg.get("by_bot") or not str(msg.get("text") or "").startswith(labels):
                continue
            if len(texts) + len(unread) >= MAX_FILES:
                return texts, unread, n
            try:
                text = self.read_file(cfg_entry["channel"], cfg_entry["account_id"], cfg_entry["chat_id"], msg["id"])
            except Exception as exc:        # the messages are still worth reading without it
                _log(f"file not read: {type(exc).__name__}")
                text = ""
            if text is None:
                continue
            if not text.strip():
                unread[msg["id"]] = "file_failed"
            elif speaks_of_secrets(f"{msg['text']}\n{text}"):
                unread[msg["id"]] = "file_secret"
            else:
                texts[msg["id"]] = redact(text)
        return texts, unread, len(chunk)

    def _hear_voices(self, cfg_entry: dict, g: dict, vault: GroupBrainVault, brain_root: Path, chunk: list[dict]) -> str:
        """Write down the voice messages of `chunk` sent since the owner asked for it. "heard": messages changed, look
        them up again. "wait": one could not be heard just now. "": nothing left to hear. Each result is saved at once:
        hearing may cost money, so no message is heard twice."""
        labels = {lang["kinds"]["audio"] for lang in LABELS.values()}
        vault.touched.clear()
        heard = failed = 0
        for msg in chunk:
            since = float((self.store.get_group_config(cfg_entry["key"]) or {}).get("hear_from") or 0)
            if not self.hear_voice or not since or failed >= VOICE_TRIES:
                break
            if msg.get("voice") or msg.get("by_bot") or msg["text"] not in labels or msg["ts"] < since:
                continue
            try:
                got = self.hear_voice(cfg_entry["channel"], cfg_entry["account_id"], cfg_entry["chat_id"], msg["id"]) or {"why": "none"}
            except Exception as exc:
                _log(f"voice message not heard: {type(exc).__name__}")
                got = {"why": "error"}
            said, why = str(got.get("text") or "").strip(), str(got.get("why") or "")
            g["voice_problem"] = "no_ear" if why == "thieu_key" else ""
            if said:
                self._keep_voice(g, vault, msg, said, chunk)
            elif why in ("none", "thieu_key", "khong_nghe_ro", "rong"):     # no words, or nobody to hear them
                msg["voice"] = "none"
            else:
                msg["voice_tries"] = int(msg.get("voice_tries") or 0) + 1
                if why == "qua_lon" or msg["voice_tries"] >= VOICE_TRIES:
                    msg["voice"] = "voice_failed"
                else:
                    failed += 1
            heard += 1
            self.store.save_state()
        self._commit_vault(brain_root, vault, f"toha-brain: write down voice messages for {g['note']}")
        return "wait" if failed else "heard" if heard else ""

    def _keep_voice(self, g: dict, vault: GroupBrainVault, msg: dict, said: str, chunk: list[dict]) -> None:
        """Keep the words of one voice message, unless they may be a secret: a machine writes a spoken code down in too
        many ways to hide only the code. The messages around it are read again knowing what was said: it may name the
        password that was typed next to it."""
        around = {id(m): m for m in [*(g.get("pending_messages") or []), *chunk]}
        around = sorted(around.values(), key=lambda m: int(m.get("row_id") or 0))
        at = next(n for n, m in enumerate(around) if m is msg)
        texts = {id(m): m["text"] for m in around}
        spoken = {**msg, "text": said}
        self._hide_secrets(g, spoken, around[:at])
        waiting: dict = {}
        hide_follow_up(waiting, msg["sender_id"], said, msg["ts"])
        for m in around[at + 1:]:
            m["text"] = hide_follow_up(waiting, m["sender_id"], m["text"], m["ts"])
        fixes = {raw_block_id(m["id"]): {"values": hidden_values(texts[id(m)], m["text"]), "quote": False}
                 for m in around if m["text"] != texts[id(m)]}
        if fixes:
            vault.hide_values(g, fixes)
            g["hidden_ids"] = [*(g.get("hidden_ids") or []), *fixes][-REMEMBERED_IDS:]
        named_near = any(-FOLLOW_SECONDS <= m["ts"] - msg["ts"] <= NAMED_AFTER_SECONDS
                         and (speaks_of_secrets(m["text"]) or names_secret(m["text"]) or "[redacted" in m["text"])
                         for m in around if m is not msg)
        if (spoken["text"] != said or redact(said) != said or speaks_of_secrets(said) or looks_like_secret(said)
                or (named_near and len(said.split()) <= VOICE_CODE_WORDS)):
            msg["voice"] = "voice_secret"
            return
        msg.update(text=f"{msg['text']} {said}", voice="heard")
        vault.write_heard(g, msg)

    @staticmethod
    def _note_unread(result: dict, chunk: list[dict], unread: dict, vault: GroupBrainVault) -> None:
        """Name the documents nobody read, and the voice messages nobody heard, among the open questions: they leave the
        notes with their message, like the rest."""
        label = vault.L["kinds"]["file"]
        for n, msg in enumerate(chunk, 1):
            if msg["id"] in unread:
                name = str(msg["text"]).removeprefix(label).strip()[:120] or label
                result["questions"].append({"text": vault.L[unread[msg["id"]]].format(name=name), "refs": [n]})
            elif msg.get("voice") in ("voice_failed", "voice_secret"):
                name = msg.get("sender") or vault.L["unknown_sender"]
                result["questions"].append({"text": vault.L[msg["voice"]].format(name=name), "refs": [n]})
        if not result["summary"] and result["questions"]:
            result["summary"] = result["questions"][0]["text"]

    # What the state remembers of the notices to the owner, so that a restart changes nothing ("due_notice"):
    #   wait_until  no new try before this moment, set before each try and gone once the bell has the notice
    #   sent        a notice that Telegram took and the bell did not, or whose fate is not known (the app stopped, no
    #               answer in time), so that Telegram may have it: from then on only its place in the bell is asked for.
    #               Its key, the day, and its tasks as [group key, task id, due date, stage]
    def _tell_due(self) -> None:
        """Tell the owner about the open tasks that are nearly due: once a day, in as many notices as the list needs."""
        if not self.tell_owner or not self.store.config.get("remind", True):
            return
        now = local_time(self.clock(), self.get_tz() if self.get_tz else "Asia/Ho_Chi_Minh")
        box = self._due_box()
        # A wait longer than we ever set means that the clock was wrong then.
        if now["time"] < tb_due.FROM_HOUR or 0 < box["wait_until"] - self.clock() <= REMIND_RETRY_SECONDS:
            return
        today, sent = now["date"], box["sent"]
        if not sent and self.store.state.get("reminded_on") == today:
            return
        groups = [self.store.ensure_group_state(e) for e in (self.store.config.get("groups") or {}).values() if e.get("enabled")]
        for g in groups:        # a box the owner ticked in Obsidian counts
            if g.get("brain_root") and any(tb_due.stage(t, today) for t in g.get("tasks") or []):
                self._vault(Path(g["brain_root"])).sync_tasks(g)
        told = False
        if sent:
            if not self._settle_due(sent, groups, today):
                return
            told = sent["day"] == today and any(tb_due.is_told(t, s) for s, _g, t in self._sent_tasks(sent, groups))
        while found := tb_due.collect(groups, today)[:tb_due.MAX_LINES]:
            if not self._send_due(found, today):
                return
            told = True
        if told:
            self.store.state["reminded_on"] = today
            self.store.save_state()

    def gaps(self) -> list[dict]:
        return tb_gaps.find(self.store.config, self.outages, self.clock()) if self.outages else []

    def _tell_gaps(self) -> None:
        """Say once, in the bell, when messages of the archived groups may be missing."""
        now = self.clock()
        if not self.mention or 0 <= now - self._gaps_at < GAPS_EVERY_SECONDS:
            return
        self._gaps_at = now
        tz = self.get_tz() if self.get_tz else "Asia/Ho_Chi_Minh"

        def at(ts: float) -> str:
            t = local_time(ts, tz)
            return f"{t['time']} {t['date'][8:10]}/{t['date'][5:7]}"
        for gap in reversed(self.gaps()):
            told = float(((self.store.config.get("gaps") or {}).get(gap["account_id"]) or {}).get("told") or 0)
            if gap["to"] <= told or gap["to"] < now - tb_gaps.RING_WITHIN:
                continue
            names = ", ".join(" ".join(n.split())[:60] for n in gap["groups"][:5]) + (", ..." if len(gap["groups"]) > 5 else "")
            if not self.mention(localefmt.chu(
                    f"Nhóm Zalo có thể thiếu tin từ {at(gap['from'])} đến {at(gap['to'])}. TOHA mất kết nối Zalo lúc đó và Zalo "
                    f"không gửi lại đủ tin cũ. Bạn mở nhóm trên điện thoại xem lại khoảng này: {names}.",
                    f"Zalo groups may miss messages from {at(gap['from'])} to {at(gap['to'])}. TOHA was not connected to Zalo then "
                    f"and Zalo did not send all the old messages again. Please check that time on your phone: {names}."),
                    f"group-brain-gap:{gap['account_id']}:{int(gap['to'])}"):
                return
            self.store.mark_gaps(gap["account_id"], "told", gap["to"])

    def _due_box(self) -> dict:
        box = self.store.state.get("due_notice")
        box = box if isinstance(box, dict) else {}
        wait, sent = box.get("wait_until"), box.get("sent")
        good = isinstance(sent, dict) and isinstance(sent.get("key"), str) and isinstance(sent.get("tasks"), list)
        return {"wait_until": float(wait) if isinstance(wait, (int, float)) else 0.0,
                "sent": {"day": "", **sent} if good else None}

    def _save_due(self, sent: Optional[dict], wait: bool) -> None:
        box = {"wait_until": self.clock() + REMIND_RETRY_SECONDS if wait else 0.0, "sent": sent}
        self.store.state["due_notice"] = box if wait or sent else {}
        self.store.save_state()

    @staticmethod
    def _sent_tasks(sent: dict, groups: list[dict]) -> list[tuple[str, dict, dict]]:
        """The tasks of an earlier notice that are still there with the same deadline."""
        known = {(g["key"], t["id"], t.get("due_date")): (g, t) for g in groups for t in g.get("tasks") or []}
        rows = [r for r in sent["tasks"] if isinstance(r, list) and len(r) == 4]
        return [(r[3], *known[tuple(r[:3])]) for r in rows if tuple(r[:3]) in known]

    def _settle_due(self, sent: dict, groups: list[dict], today: str) -> bool:
        """Find out what became of an earlier notice. False when its place in the bell is still missing: wait again."""
        self._save_due(sent, wait=True)
        tasks = self._sent_tasks(sent, groups)
        if self.notice_filed and self.notice_filed(sent["key"]):
            for s, _g, t in tasks:
                tb_due.mark_told(t, s)
        elif (now := [x for x in tasks if tb_due.stage(x[2], today) == x[0]]):
            return self._send_due(now, today, sent)
        self._save_due(None, wait=False)
        return True

    def _send_due(self, found: list[tuple[str, dict, dict]], today: str, again: Optional[dict] = None) -> bool:
        """One notice. True once the bell has it, and only then its tasks count as told. `again`: Telegram has or
        may have this one already, only the bell is missing."""
        when = {"late": localefmt.chu("Quá hạn", "Overdue"), "today": localefmt.chu("Hôm nay", "Today"),
                "soon": localefmt.chu("Ngày mai", "Tomorrow")}
        lines = [tb_due.line(when[s], t, g["note"], localefmt.chu("nhóm nói", "the group said")) for s, g, t in found]
        rows = [[g["key"], t["id"], t["due_date"], s] for s, g, t in found]
        sent = again or {"key": "group-brain-due:" + short_id("\n".join(sorted("|".join(r) for r in rows)), 20),
                         "day": today, "tasks": rows}
        self._save_due(sent, wait=True)
        outcome = self.tell_owner(localefmt.chu("Việc trong nhóm sắp tới hạn. Tích xong trong Obsidian thì TOHA thôi nhắc.",
                                                "Group tasks that are nearly due. Tick them in Obsidian and TOHA stops reminding.")
                                  + "\n" + "\n".join(lines), sent["key"], **({"bell_only": True} if again else {}))
        if outcome and outcome != "outside":
            for s, _g, t in found:
                tb_due.mark_told(t, s)
            self._save_due(None, wait=False)
            return True
        self._save_due(sent if outcome or again else None, wait=True)       # "": nobody has it, start afresh
        _log("due tasks: the bell did not take the notice, next try in 10 minutes")
        return False

    def _distill(self, cfg_entry: dict, g: dict, vault: GroupBrainVault, brain_root: Path, chunk: list[dict],
                 failed: Optional[dict] = None) -> dict:
        """One AI call for `chunk`: the oldest waiting messages, or those of the set-aside batch `failed`. With more
        documents in it than one call reads, only its first part is taken."""
        vault.sync_tasks(g)
        open_ids = [t["id"] for t in g.get("tasks", []) if not t.get("done")]
        problem, parsed = None, {}
        files, unread, taken = self._files_of(cfg_entry, chunk)
        chunk, rest = chunk[:taken], chunk[taken:]
        try:
            says = self.owner_says(cfg_entry["channel"], cfg_entry["account_id"], cfg_entry["chat_id"]) if self.owner_says else []
            reply = self.complete_fn(SYSTEM_PROMPT, build_prompt(g, chunk, vault.tz, output_lang=vault.lang, owner_says=says,
                                                                   files=files))
            sentence = service_problem(reply)
            if sentence:
                raise ServiceProblem(sentence)
            try:
                parsed = parse_result(reply, len(chunk), open_ids, tb_profile.codes(g, chunk),
                                      {n for n, m in enumerate(chunk, 1) if m.get("by_bot")})
            except ValueError as exc:
                raise UnreadableAnswer(localefmt.chu("AI trả lời sai khuôn", "the AI's answer was not in the agreed form")
                                       + f": {exc}") from exc
            dropped = parsed.pop("dropped")
            if dropped and not (failed.get("tries") if failed is not None else g.get("unreadable")):
                # Ask once more for the whole answer; nothing is written yet, so nothing can be written twice. The second
                # time the good items are kept: the messages themselves are in the archive either way.
                raise UnreadableAnswer(localefmt.chu(f"AI trả lời hỏng một phần ({dropped} mục thiếu nội dung hoặc nguồn)",
                                                     f"part of the AI's answer was bad ({dropped} items without text or source)"))
        except Exception as exc:
            problem = exc
        if problem is not None:
            return self._note_failure(g, problem, chunk, failed)

        self._note_unread(parsed, chunk, unread, vault)
        # Persist pending_batch BEFORE writing vault notes so a crash mid-write resumes cleanly.
        batch_id = short_id(f"{g['key']}|{chunk[0]['id']}|{chunk[-1]['id']}|{len(chunk)}", 12)
        g["pending_batch"] = {"id": batch_id, "messages": chunk, "result": parsed}
        if failed is None:
            self._remove_pending(g, chunk)
        else:
            g["failed_batches"] = [{**f, "messages": rest, "tries": 0} if f is failed else f
                                   for f in g["failed_batches"] if f is not failed or rest]
        self.store.save_state()
        self._archive(cfg_entry, g, vault, brain_root)      # a message may have been recalled while the AI was working
        self._finish_batch(g, vault, brain_root)
        return {"ok": True, "distilled": len(chunk)}

    def _distill_all(self, key: str, g: dict, vault: GroupBrainVault, brain_root: Path, ids: set[str], forced: bool,
                     set_aside: bool, done: dict) -> dict:
        """Send the messages `ids`, waiting or set aside, in as many calls as their documents need. They are looked up
        again before every call: a recall may have rewritten the lists, and the owner may have changed the settings."""
        while True:
            failed = None
            if set_aside:
                failed = next((f for f in g["failed_batches"] if any(m["id"] in ids for m in f["messages"])), None)
            chunk = failed["messages"] if failed else [] if set_aside else [m for m in g["pending_messages"] if m["id"] in ids]
            if not chunk:
                return done
            cfg_entry = self.store.get_group_config(key) or {}
            if not (self.store.config.get("enabled", True) and cfg_entry.get("enabled")):
                return {**done, "waiting": "off"}
            if self.resolve_brain_root(cfg_entry.get("brain") or "") != brain_root:
                return {**done, "waiting": "brain"}         # the next round starts with the other brain
            if not forced and self.ai_paused and self.ai_paused():
                return {**done, "waiting": "plan"}
            heard = self._hear_voices(cfg_entry, g, vault, brain_root, chunk)
            if heard == "wait":
                g["retry_at"] = self.clock() + VOICE_RETRY_SECONDS
                self.store.save_state()
                return {**done, "waiting": "voice"}
            if heard:       # a message may have been recalled while others were being heard
                self._archive(cfg_entry, g, vault, brain_root)
                continue
            res = self._distill(cfg_entry, g, vault, brain_root, chunk, failed)
            done["distilled"] += res["distilled"]
            if not res["ok"]:
                return {**done, "ok": False, "error": res["error"]}

    def sync_group(self, cfg_entry: dict, *, force_distill: bool = False) -> dict:
        """Archive all unread messages for one group, then distill if due or forced."""
        g = self.store.ensure_group_state(cfg_entry)
        self._check_is_group(cfg_entry, g)
        brain_root = self.resolve_brain_root(cfg_entry.get("brain") or "")
        if not brain_root:
            raise RuntimeError(localefmt.chu("không thấy thư mục bộ não đích", "the target brain folder is missing"))

        vault = self._vault(brain_root)
        vault.note_for(g, self.store.state)
        if g.get("brain_root") != str(brain_root):
            if g.get("brain_root"):     # another brain has none of these tasks: start its own list
                g["tasks"], g["topics"], g["note_created"] = [], [], False
                g["profile"], g["profile_created"] = {}, False
            g["brain_root"] = str(brain_root)

        # 1. Archive everything new, recalls included. No AI is needed for this part.
        vault.touched.clear()
        self._sweep_old_recalls(cfg_entry, g, vault)
        self._clean_old_secrets(cfg_entry, g, vault)
        if vault.touched:
            vault.write_home(self.store.state, self._is_tracked, self.clock())
            self._commit_vault(brain_root, vault, f"toha-brain: remove recalled messages and secrets for {g['note']}")
        archived = self._archive(cfg_entry, g, vault, brain_root)

        # 2. Write an answer the last run saved but did not finish writing (crash-safe idempotency)
        if g.get("pending_batch"):
            self._finish_batch(g, vault, brain_root)

        if g.get("last_error") and not g.get("fail_count"):
            g["last_error"] = ""      # the folder trouble of an earlier round is over
            self.store.save_state()

        # 3. Distill when enough is waiting (never call AI when nothing is)
        pending = g.get("pending_messages") or []
        done = {"ok": True, "archived": archived, "distilled": 0}
        batch_size = max(1, int(self.store.config.get("batch_size") or 40))
        batch_sec = max(60, int(self.store.config.get("batch_minutes") or 15) * 60)
        due = bool(pending) and (force_distill or len(pending) >= batch_size
                                 or self.clock() - float(pending[0].get("ts") or self.clock()) >= batch_sec)
        set_aside = [f for f in g.get("failed_batches") or []
                     if force_distill or (f.get("tries", 0) < 2 and self.clock() - f["at"] >= SET_ASIDE_RETRY_SECONDS)]
        if not due and not set_aside:
            return done
        if not force_distill and self.clock() < float(g.get("retry_at") or 0):
            return {**done, "waiting": "retry"}
        # Set-aside batches: the least tried first, so one that always fails does not stand in the way of the others.
        set_aside = sorted(set_aside, key=lambda f: f.get("tries", 0))[:None if force_distill else 1]
        batches = [({m["id"] for m in f["messages"]}, True) for f in set_aside]
        if due:
            batches.insert(0, ({m["id"] for m in pending[:batch_size]}, False))
        for ids, aside in batches:
            done = self._distill_all(cfg_entry["key"], g, vault, brain_root, ids, force_distill, aside, done)
            if not done["ok"] or done.get("waiting"):
                break
        return done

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
            try:
                self._tell_due()
            except Exception as exc:
                _log(f"due tasks: {type(exc).__name__}: {exc}")
            try:
                self._tell_gaps()
            except Exception as exc:
                _log(f"outages: {type(exc).__name__}: {exc}")
            return {"ok": True, "results": results}
        finally:
            self._busy.release()
