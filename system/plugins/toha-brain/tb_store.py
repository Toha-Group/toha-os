"""Atomic JSON config and state persistence for the Group Brain plugin."""
from __future__ import annotations

import json
import os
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


def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.{short_id(time.time_ns(), 6)}.tmp"
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _read_json(path: Path, fallback: dict) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return json.loads(json.dumps(fallback))


class GroupBrainStore:
    """Thread-safe configuration and cursor/batch state store."""

    def __init__(self, data_dir: Path | str):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.dir / "config.json"
        self.state_path = self.dir / "state.json"
        self._lock = threading.RLock()
        self.config = self.reload_config()
        self.state = self.reload_state()

    def reload_config(self) -> dict:
        with self._lock:
            raw = _read_json(self.config_path, DEFAULT_CONFIG)
            merged = dict(DEFAULT_CONFIG)
            merged.update(raw)
            if not isinstance(merged.get("groups"), dict):
                merged["groups"] = {}
            self.config = merged
            return self.config

    def save_config(self) -> None:
        with self._lock:
            _atomic_write_json(self.config_path, self.config)

    def reload_state(self) -> dict:
        with self._lock:
            raw = _read_json(self.state_path, DEFAULT_STATE)
            merged = dict(DEFAULT_STATE)
            merged.update(raw)
            if not isinstance(merged.get("groups"), dict):
                merged["groups"] = {}
            if not isinstance(merged.get("notes"), dict):
                merged["notes"] = {}
            self.state = merged
            return self.state

    def saved_state(self) -> dict:
        """The state as last written to disk, for readers (page, search). The worker keeps changing `self.state`
        while it runs: replacing it from another thread loses the messages waiting to be distilled."""
        raw = _read_json(self.state_path, DEFAULT_STATE)
        return {"groups": raw["groups"] if isinstance(raw.get("groups"), dict) else {},
                "heartbeat": raw.get("heartbeat") or 0.0}

    def save_state(self) -> None:
        with self._lock:
            _atomic_write_json(self.state_path, self.state)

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
            }
            self.config["groups"][key] = entry
            self.save_config()
            return dict(entry)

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
