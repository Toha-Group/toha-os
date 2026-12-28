"""Atomic JSON config and state persistence for the Group Brain plugin."""
from __future__ import annotations

import copy
import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Optional

from tb_text import short_id

DEFAULT_CONFIG = {
    "enabled": True,
    "batch_minutes": 15,
    "batch_size": 40,
    "zalo_risk_accepted": False,
    "groups": {},  # group_key -> {"enabled": bool, "brain": str, "channel": str, "account_id": str, "chat_id": str, "name": str}
}

DEFAULT_STATE = {
    "groups": {},  # group_key -> runtime state (cursor_id, note, name, tasks, topics, pending_messages, pending_batch, stats)
    "notes": {},   # emitted block_id -> batch_id (deleted lines stay deleted)
    "heartbeat": 0.0,
}


def group_key(channel: str, account_id: str, chat_id: str) -> str:
    return f"{str(channel).strip().lower()}:{str(account_id).strip()}:{str(chat_id).strip()}"


_TRIES = 6      # Windows: an antivirus or a sync program holds a file it just saw for some tens of milliseconds


class StoreUnreadable(RuntimeError):
    """A file of Group Brain is there but cannot be read, its spare copy neither. Never answered with the defaults: they
    mean "nothing chosen, nothing read yet", and the next save would put them over the real file."""


def _patiently(step):
    for left in range(_TRIES - 1, -1, -1):
        try:
            return step()
        except PermissionError:
            if not left:
                raise
            time.sleep(0.05)


def _write_file(path: Path, data: bytes) -> None:
    tmp = path.parent / f".{path.name}.{os.getpid()}.{short_id(time.time_ns(), 6)}.tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        _patiently(lambda: os.replace(tmp, path))
    finally:
        tmp.unlink(missing_ok=True)


def _parse(path: Path) -> dict:
    """The JSON object in `path`. FileNotFoundError when there is none, OSError or ValueError when it cannot be read."""
    data = json.loads(_patiently(lambda: path.read_text(encoding="utf-8")))
    if not isinstance(data, dict):
        raise ValueError("not a JSON object")
    return data


def _spare(path: Path) -> Path:
    return path.with_name(path.name + ".bak")


def _log(message: str) -> None:
    print(f"[toha-brain] {message}", file=sys.stderr)


class GroupBrainStore:
    """Thread-safe configuration and cursor/batch state store."""

    def __init__(self, data_dir: Path | str):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.dir / "config.json"
        self.state_path = self.dir / "state.json"
        self._lock = threading.RLock()
        self.config: Optional[dict] = None
        self.state: Optional[dict] = None
        self.reload_config()
        self.reload_state()
        self._drop_leftovers()

    def _load(self, path: Path, current: Optional[dict], fallback: dict) -> dict:
        """What `path` holds. A damaged or locked file gives what this process already knows, else its spare
        copy. A file that is not there gives the defaults."""
        try:
            data = _parse(path)
        except FileNotFoundError:
            data = {}
        except (OSError, ValueError) as exc:
            _log(f"{path.name} cannot be read ({type(exc).__name__}), using the last good copy")
            if current is not None:
                return current
            try:
                data = _parse(_spare(path))
            except (OSError, ValueError):
                raise StoreUnreadable(f"{path} is damaged or locked and has no usable copy") from exc
        return {**copy.deepcopy(fallback), **data}

    def _save(self, path: Path, payload: dict) -> None:
        """The file first, then its spare copy with the same content: a crash damages one of them at most, and what was
        taken out (a recalled message, a password) stays in neither."""
        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        _write_file(path, data)
        try:
            _write_file(_spare(path), data)
        except OSError as exc:
            _log(f"no spare copy of {path.name}: {exc}")

    def _drop_leftovers(self) -> None:
        """Half-written files of a run that was cut off: they hold chat text and nobody reads them."""
        for path in self.dir.glob(".*.json*.tmp"):
            try:
                if time.time() - path.stat().st_mtime > 3600:
                    path.unlink()
            except OSError:
                continue

    def reload_config(self) -> dict:
        with self._lock:
            self.config = self._load(self.config_path, self.config, DEFAULT_CONFIG)
            if not isinstance(self.config.get("groups"), dict):
                self.config["groups"] = {}
            return self.config

    def save_config(self) -> None:
        with self._lock:
            self._save(self.config_path, self.config)

    def reload_state(self) -> dict:
        with self._lock:
            self.state = self._load(self.state_path, self.state, DEFAULT_STATE)
            for key in ("groups", "notes"):
                if not isinstance(self.state.get(key), dict):
                    self.state[key] = {}
            return self.state

    def saved_state(self) -> dict:
        """The state as last written to disk, for readers (page, search). The worker keeps changing `self.state`
        while it runs: replacing it from another thread loses the messages waiting to be distilled."""
        raw: dict = {}
        for path in (self.state_path, _spare(self.state_path)):
            try:
                raw = _parse(path)
                break
            except (OSError, ValueError):
                continue
        return {"groups": raw["groups"] if isinstance(raw.get("groups"), dict) else {},
                "heartbeat": raw.get("heartbeat") or 0.0}

    def save_state(self) -> None:
        with self._lock:
            self._save(self.state_path, self.state)

    def beat(self) -> None:
        with self._lock:
            self.state["heartbeat"] = time.time()

    def get_group_config(self, key: str) -> Optional[dict]:
        with self._lock:
            item = self.config.get("groups", {}).get(key)
            return dict(item) if isinstance(item, dict) else None

    def set_group_config(
        self,
        channel: str,
        account_id: str,
        chat_id: str,
        *,
        enabled: bool,
        brain: str,
        name: str = "",
        zalo_risk_accepted: bool = False,
    ) -> dict:
        with self._lock:
            if zalo_risk_accepted:
                self.config["zalo_risk_accepted"] = True
            key = group_key(channel, account_id, chat_id)
            prev = self.config.setdefault("groups", {}).get(key) or {}
            entry = {
                "key": key,
                "channel": str(channel).strip().lower(),
                "account_id": str(account_id).strip(),
                "chat_id": str(chat_id).strip(),
                "enabled": bool(enabled),
                "brain": str(brain or prev.get("brain") or "").strip(),
                "name": str(name or prev.get("name") or "").strip(),
                "read_files": bool(prev.get("read_files")),
                "hear_from": float(prev.get("hear_from") or 0),
                # When it was turned on: what the group said before that is not missing.
                "on_from": float(prev.get("on_from") or 0) if prev.get("enabled") else time.time(),
            }
            self.config["groups"][key] = entry
            self.save_config()
            return dict(entry)

    def set_read_files(self, key: str, on: bool) -> bool:
        """Let the AI read the documents sent in this group, or stop it. False when the group was never set up."""
        with self._lock:
            entry = self.config.get("groups", {}).get(key)
            if not isinstance(entry, dict):
                return False
            entry["read_files"] = bool(on)
            self.save_config()
            return True

    def set_hear_voice(self, key: str, on: bool) -> bool:
        """Have the voice messages sent in this group from now on written down, or stop it. Older ones are left alone:
        each one costs a call to the listening service."""
        with self._lock:
            entry = self.config.get("groups", {}).get(key)
            if not isinstance(entry, dict):
                return False
            entry["hear_from"] = (float(entry.get("hear_from") or 0) or time.time()) if on else 0.0
            self.save_config()
            return True

    def mark_gaps(self, account_id: str, what: str, at: float) -> None:
        """`what`: "told" (the bell has every outage up to `at`) or "seen" (the owner ticked them off)."""
        with self._lock:
            row = self.config.setdefault("gaps", {}).setdefault(account_id, {})
            row[what] = max(float(row.get(what) or 0), at)
            self.save_config()

    def ensure_group_state(self, cfg_entry: dict) -> dict:
        with self._lock:
            key = cfg_entry["key"]
            groups = self.state.setdefault("groups", {})
            g = groups.get(key)
            if not isinstance(g, dict):
                g = {
                    "key": key,
                    "channel": cfg_entry["channel"],
                    "account_id": cfg_entry["account_id"],
                    "group_id": cfg_entry["chat_id"],
                    "name": cfg_entry.get("name") or "",
                    "note": "",
                    "cursor_id": 0,
                    "message_count": 0,
                    "last_message_at": 0.0,
                    "last_distilled_at": 0.0,
                    "last_error": "",
                    "fail_count": 0,
                    "retry_at": 0.0,
                    "brain_root": "",
                    "tasks": [],
                    "topics": [],
                    "pending_messages": [],
                    "pending_batch": None,
                    "failed_batches": [],
                    "recall_swept": True,       # nothing written by an older version to clean up
                }
                groups[key] = g
            else:
                if cfg_entry.get("name") and not g.get("name"):
                    g["name"] = cfg_entry["name"]
            return g
