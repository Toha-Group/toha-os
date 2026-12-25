"""Obsidian Markdown vault writer for Group Brain (bilingual VI/EN, append-only safety)."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable

from tb_text import local_time, md_inline, norm_key, redact, safe_name, short_id

NEWEST_MARKER = "%% toha:newest %%"
AUTO_START = "%% toha:auto %%"
AUTO_END = "%% toha:auto-end %%"

CHANNEL_LABELS = {
    "vi": {"telegram": "Telegram", "zalo_personal": "Zalo ca nhan", "zalo": "Zalo", "zalo-connect": "Zalo ca nhan"},
    "en": {"telegram": "Telegram", "zalo_personal": "Personal Zalo", "zalo": "Zalo", "zalo-connect": "Personal Zalo"},
}

LABELS = {
    "vi": {
        "dirs": {
            "home": "00_Trang chu nhom.md",
            "groups": "01_Nhom chat",
            "daily": "02_Nhat ky",
            "tasks": "03_Cong viec",
            "decisions": "04_Quyet dinh",
            "knowledge": "05_Kien thuc",
            "customers": "06_Khach hang va doi tac",
            "raw": "90_Tin goc",
        },
        "tasks_file": "Viec can lam.md",
        "questions_file": "Cau hoi con bo ngo.md",
        "decisions_prefix": "Quyet dinh",
        "group_fallback": "Nhom",
        "unknown_sender": "Khong ro",
        "reply_label": "tra loi",
        "source_label": "nguon",
        "decided_by": "chot",
        "due_label": "han",
        "done_label": "xong",
        "edited_tag": "[da sua]",
        "revoked_tag": "[da thu hoi]",
        "sec_decisions": "Quyet dinh",
        "sec_tasks": "Viec moi",
        "sec_done": "Viec da xong",
        "sec_knowledge": "Kien thuc",
        "sec_customers": "Khach hang va doi tac",
        "sec_questions": "Con bo ngo",
        "topic_fallback": "Ghi chu chung",
        "customer_fallback": "Chua ro ten",
        "home_title": "Bo nao nhom",
        "home_intro": "Phan giua hai dau an ben duoi do TOHA tu cap nhat. Ban viet them o ngoai phan do.",
        "home_updated": "Cap nhat luc",
        "home_groups": "Nhom chat",
        "home_cols": "| Nhom | Kenh | Tin da ghi | Tin moi nhat |",
        "home_off": " (dang tat)",
        "home_open_tasks": "Viec dang mo",
        "home_no_tasks": "Chua co viec nao.",
        "home_open_link": "mo",
        "home_user_notes": "Ghi chu cua ban",
        "tasks_header": "# Viec can lam\n\nTick vao o khi xong. TOHA cung tu tick khi nhom chat bao da xong.\n",
        "questions_header": "# Cau hoi con bo ngo\n",
        "daily_prefix": "Nhat ky",
        "group_note_intro": "Ban co the ghi chu rieng o phan nay, TOHA khong sua.",
        "raw_group_prefix": "Nhom",
    },
    "en": {
        "dirs": {
            "home": "00_Group Brain Home.md",
            "groups": "01_Group Chats",
            "daily": "02_Daily Log",
            "tasks": "03_Tasks",
            "decisions": "04_Decisions",
            "knowledge": "05_Knowledge",
            "customers": "06_Customers & Partners",
            "raw": "90_Raw Archive",
        },
        "tasks_file": "Action Items.md",
        "questions_file": "Open Questions.md",
        "decisions_prefix": "Decisions",
        "group_fallback": "Group",
        "unknown_sender": "Unknown",
        "reply_label": "replying to",
        "source_label": "source",
        "decided_by": "decided by",
        "due_label": "due",
        "done_label": "done",
        "edited_tag": "[edited]",
        "revoked_tag": "[revoked]",
        "sec_decisions": "Decisions",
        "sec_tasks": "New tasks",
        "sec_done": "Completed tasks",
        "sec_knowledge": "Knowledge",
        "sec_customers": "Customers & partners",
        "sec_questions": "Open questions",
        "topic_fallback": "General notes",
        "customer_fallback": "Unnamed",
        "home_title": "Group Brain",
        "home_intro": "The block between the hidden markers below is updated automatically. Write your own notes outside it.",
        "home_updated": "Updated at",
        "home_groups": "Group chats",
        "home_cols": "| Group | Channel | Archived messages | Latest message |",
        "home_off": " (paused)",
        "home_open_tasks": "Open tasks",
        "home_no_tasks": "No open tasks yet.",
        "home_open_link": "open",
        "home_user_notes": "Your notes",
        "tasks_header": "# Action Items\n\nCheck items off when done. TOHA also checks them off when the group confirms completion.\n",
        "questions_header": "# Open Questions\n",
        "daily_prefix": "Daily Log",
        "group_note_intro": "You can add your own notes here; TOHA will not overwrite them.",
        "raw_group_prefix": "Group",
    },
}


def _lang_code(lang: str) -> str:
    return "en" if str(lang or "vi").lower().startswith("en") else "vi"


def wiki_link(rel_path: str, label: str = "") -> str:
    stem = rel_path[:-3] if rel_path.endswith(".md") else rel_path
    return f"[[{stem}|{label}]]" if label else f"[[{stem}]]"


def raw_block_id(msg_id: object) -> str:
    return f"m-{short_id(msg_id)}"


class GroupBrainVault:
    """Append-only Obsidian vault writer that preserves manual user edits and deletions."""

    def __init__(self, root: Path | str, tz_name: str = "Asia/Ho_Chi_Minh", lang: str = "vi"):
        self.root = Path(root).resolve()
        self.tz = tz_name or "Asia/Ho_Chi_Minh"
        self.lang = _lang_code(lang)
        self.L = LABELS[self.lang]
        self.dirs = self.L["dirs"]
        self.touched: list[str] = []

    def _mark(self, rel: str) -> None:
        norm = rel.replace("\\", "/")
        if norm not in self.touched:
            self.touched.append(norm)

    def abs_path(self, rel: str) -> Path:
        target = (self.root / rel).resolve()
        if target != self.root and not str(target).startswith(str(self.root) + os.sep):
            raise ValueError(f"Path escapes vault root: {rel}")
        return target

    def read_text(self, rel: str) -> str | None:
        target = self.abs_path(rel)
        try:
            return target.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None

    def write_text(self, rel: str, text: str) -> None:
        target = self.abs_path(rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.parent / f".toha-{os.getpid()}-{short_id(rel, 6)}.tmp"
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, target)
        self._mark(rel)

    def has_block(self, rel: str, block_id: str) -> bool:
        cur = self.read_text(rel) or ""
        return bool(re.search(rf"\^{re.escape(block_id)}\s*$", cur, re.MULTILINE))

    def append_lines(self, rel: str, header: str, lines: list[str]) -> None:
        if not lines:
            return
        cur = self.read_text(rel)
        if cur is None:
            base = header if header.endswith("\n") else header + "\n"
        else:
            base = cur if (not cur or cur.endswith("\n")) else cur + "\n"
        self.write_text(rel, base + "\n".join(lines) + "\n")

    def prepend_block(self, rel: str, header: str, block: str) -> None:
        cur = self.read_text(rel)
        if cur is None:
            cur = f"{header}\n{NEWEST_MARKER}\n"
        idx = cur.find(NEWEST_MARKER)
        if idx < 0:
            self.write_text(rel, cur.rstrip("\n") + "\n\n" + block + "\n")
            return
        cut = idx + len(NEWEST_MARKER)
        tail = cur[cut:].lstrip("\n")
        suffix = ("\n" + tail) if tail else "\n"
        self.write_text(rel, cur[:cut] + "\n\n" + block + "\n" + suffix)

    def channel_label(self, channel: str) -> str:
        return CHANNEL_LABELS[self.lang].get(channel, channel)

    def note_for(self, group: dict, state: dict) -> str:
        if group.get("note"):
            return group["note"]
        fallback = f"{self.L['group_fallback']} {self.channel_label(group.get('channel', ''))} {short_id(group['key'], 6)}"
        base = safe_name(group.get("name"), fallback)
        taken = {
            norm_key(other.get("note"))
            for other in (state.get("groups") or {}).values()
            if other is not group and other.get("note")
        }
        group["note"] = f"{base} ({short_id(group['key'], 6)})" if norm_key(base) in taken else base
        return group["note"]

    def group_file(self, group: dict) -> str:
        return f"{self.dirs['groups']}/{group['note']}.md"

    def raw_file(self, group: dict, ts: float) -> str:
        stamp = local_time(ts, self.tz)
        return f"{self.dirs['raw']}/{group['note']}/{stamp['date']}.md"

    def tasks_file(self) -> str:
        return f"{self.dirs['tasks']}/{self.L['tasks_file']}"

    def questions_file(self) -> str:
        return f"{self.dirs['tasks']}/{self.L['questions_file']}"

    def write_raw(self, group: dict, messages: list[dict]) -> None:
        by_day: dict[str, list[dict]] = {}
        for msg in messages:
            rel = self.raw_file(group, msg.get("ts", 0))
            by_day.setdefault(rel, []).append(msg)

        for rel, day_msgs in by_day.items():
            cur = self.read_text(rel) or ""
            known = set(re.findall(r"\^(m-[0-9a-f]+)\s*$", cur, re.MULTILINE))
            lines = []
            for msg in day_msgs:
                bid = raw_block_id(msg["id"])
                if bid in known:
                    continue
                known.add(bid)
                stamp = local_time(msg.get("ts", 0), self.tz)
                sender = md_inline(redact(msg.get("sender") or self.L["unknown_sender"]), 80)
                quote = ""
                if msg.get("quote"):
                    quote = f" _({self.L['reply_label']}: {md_inline(redact(msg['quote']), 160)})_"
                prefix = ""
                if msg.get("revoked"):
                    prefix = f"{self.L['revoked_tag']} "
                elif msg.get("edited"):
                    prefix = f"{self.L['edited_tag']} "
                body = md_inline(redact(msg.get("text") or ""))
                lines.append(f"- {stamp['time']} **{sender}**:{quote} {prefix}{body} ^{bid}")
            date = local_time(day_msgs[0].get("ts", 0), self.tz)["date"]
            header = (
                f"---\ntype: raw-log\ndate: {date}\n---\n"
                f"# {group['note']} - {date}\n\n"
                f"{self.L['raw_group_prefix']}: {wiki_link(self.group_file(group), group['note'])}\n"
            )
            self.append_lines(rel, header, lines)

    def source_links(self, group: dict, messages: list[dict], refs: list[int]) -> str:
        parts = []
        for idx, ref_num in enumerate(refs[:3], 1):
            msg = messages[ref_num - 1]
            raw_stem = self.raw_file(group, msg.get("ts", 0))[:-3]
            lbl = f"{self.L['source_label']} {idx}" if len(refs) > 1 else self.L["source_label"]
            parts.append(f"[[{raw_stem}#^{raw_block_id(msg['id'])}|{lbl}]]")
        return " ".join(parts)

    def apply_batch(self, state: dict, group: dict, batch: dict) -> None:
        result = batch["result"]
        messages = batch["messages"]
        batch_id = batch["id"]
        now = local_time(messages[-1].get("ts", 0), self.tz)
        first = local_time(messages[0].get("ts", 0), self.tz)
        span = (
            f"{now['date']} {first['time']}-{now['time']}"
            if first["date"] == now["date"]
            else f"{first['date']} {first['time']} -> {now['date']} {now['time']}"
        )
        group_link = wiki_link(self.group_file(group), group["note"])
        emitted = state.setdefault("notes", {})

        def once(kind: str, text: str) -> tuple[str, bool]:
            gkey = group["key"]
            block = f"{kind}-{short_id(f'{gkey}|{kind}|{norm_key(text)}')}"
            fresh = (block not in emitted) or (emitted[block] == batch_id)
            return block, fresh

        def put(rel: str, header: str, block: str, fresh: bool, line: str) -> None:
            if not fresh:
                return
            if not self.has_block(rel, block):
                self.append_lines(rel, header, [f"{line} ^{block}"])
            emitted[block] = batch_id

        page_sections: dict[str, list[str]] = {}

        def add_section(title: str, line: str) -> None:
            page_sections.setdefault(title, []).append(line)

        for dec in result.get("decisions", []):
            block, fresh = once("q", dec["text"])
            by_str = f" - {self.L['decided_by']}: {md_inline(dec['by'], 80)}" if dec.get("by") else ""
            src = self.source_links(group, messages, dec["refs"])
            if fresh:
                add_section(self.L["sec_decisions"], f"- {md_inline(dec['text'], 600)}{by_str} | {src}")
            dec_rel = f"{self.dirs['decisions']}/{self.L['decisions_prefix']} {now['month']}.md"
            put(dec_rel, f"# {self.L['decisions_prefix']} {now['month']}\n", block, fresh,
                f"- {now['date']} | {md_inline(dec['text'], 600)}{by_str} | {group_link} | {src}")

        for task in result.get("tasks", []):
            block, fresh = once("v", task["text"])
            owner_str = f" - {md_inline(task['owner'], 80)}" if task.get("owner") else ""
            due_str = f" | {self.L['due_label']}: {md_inline(task['due'], 60)}" if task.get("due") else ""
            meta = f"{owner_str}{due_str}"
            src = self.source_links(group, messages, task["refs"])
            if fresh:
                add_section(self.L["sec_tasks"], f"- {md_inline(task['text'], 600)}{meta} | {src}")
                if not any(x.get("id") == block for x in group.setdefault("tasks", [])):
                    group["tasks"].append({
                        "id": block,
                        "text": task["text"][:300],
                        "owner": task.get("owner", ""),
                        "due": task.get("due", ""),
                        "done": False,
                        "at": messages[-1].get("ts", 0),
                    })
            put(self.tasks_file(), self.L["tasks_header"], block, fresh,
                f"- [ ] {md_inline(task['text'], 600)}{meta} | {group_link} | {src}")

        for done_id in result.get("done_tasks", []):
            found = next((t for t in group.get("tasks", []) if t.get("id") == done_id), None)
            if not found:
                continue
            self.tick_task(done_id, now["date"])
            found["done"] = True
            add_section(self.L["sec_done"], f"- {md_inline(found['text'], 600)}")

        for kn in result.get("knowledge", []):
            topic = safe_name(kn.get("topic"), self.L["topic_fallback"])
            block, fresh = once("k", f"{topic}|{kn['text']}")
            src = self.source_links(group, messages, kn["refs"])
            kn_rel = f"{self.dirs['knowledge']}/{topic}.md"
            if fresh:
                add_section(self.L["sec_knowledge"], f"- {wiki_link(kn_rel, topic)}: {md_inline(kn['text'], 1200)} | {src}")
            put(kn_rel, f"# {topic}\n", block, fresh, f"- {now['date']} | {md_inline(kn['text'], 1200)} | {group_link} | {src}")
            topics = group.setdefault("topics", [])
            if not any(norm_key(x) == norm_key(topic) for x in topics):
                topics.append(topic)
                group["topics"] = topics[-60:]

        for cust in result.get("customers", []):
            cname = safe_name(cust.get("name"), self.L["customer_fallback"])
            block, fresh = once("c", f"{cname}|{cust['text']}")
            src = self.source_links(group, messages, cust["refs"])
            c_rel = f"{self.dirs['customers']}/{cname}.md"
            if fresh:
                add_section(self.L["sec_customers"], f"- {wiki_link(c_rel, cname)}: {md_inline(cust['text'], 800)} | {src}")
            put(c_rel, f"# {cname}\n", block, fresh, f"- {now['date']} | {md_inline(cust['text'], 800)} | {group_link} | {src}")

        for q in result.get("questions", []):
            block, fresh = once("h", q["text"])
            src = self.source_links(group, messages, q["refs"])
            if fresh:
                add_section(self.L["sec_questions"], f"- {md_inline(q['text'], 600)} | {src}")
            put(self.questions_file(), self.L["questions_header"], block, fresh,
                f"- [ ] {md_inline(q['text'], 600)} | {group_link} | {src}")

        batch_block = f"b-{short_id(batch_id)}"
        group_rel = self.group_file(group)
        if not self.has_block(group_rel, batch_block):
            body = [f"## {span}", "", f"{md_inline(result['summary'], 2000)} ^{batch_block}"]
            for title, sec_lines in page_sections.items():
                body.extend(["", f"**{title}**", *sec_lines])
            header = (
                f"---\ntype: group-chat\nchannel: {self.channel_label(group.get('channel', ''))}\n---\n"
                f"# {group['note']}\n\n{self.L['group_note_intro']}\n"
            )
            self.prepend_block(group_rel, header, "\n".join(body))

        daily_rel = f"{self.dirs['daily']}/{now['date']}.md"
        if not self.has_block(daily_rel, batch_block):
            self.append_lines(
                daily_rel,
                f"# {self.L['daily_prefix']} {now['date']}\n",
                [f"- {now['time']} | {group_link}: {md_inline(result['summary'], 2000)} ^{batch_block}"],
            )

        if len(emitted) > 22000:
            for old_key in list(emitted.keys())[:-20000]:
                del emitted[old_key]
        open_list = [t for t in group.get("tasks", []) if not t.get("done")]
        done_list = [t for t in group.get("tasks", []) if t.get("done")][-50:]
        group["tasks"] = (open_list + done_list)[-300:]

    def task_lines(self) -> dict[str, bool]:
        result: dict[str, bool] = {}
        content = self.read_text(self.tasks_file()) or ""
        for line in content.splitlines():
            m = re.match(r"^\s*- \[(.)\] .*\^(v-[0-9a-f]+)\s*$", line)
            if m:
                result[m.group(2)] = m.group(1) != " "
        return result

    def sync_tasks(self, group: dict) -> None:
        if not any(not t.get("done") for t in group.get("tasks", [])):
            return
        ticks = self.task_lines()
        for task in group.get("tasks", []):
            if not task.get("done") and ticks.get(task.get("id")) is not False:
                task["done"] = True

    def tick_task(self, task_id: str, date_str: str) -> None:
        rel = self.tasks_file()
        cur = self.read_text(rel)
        if not cur:
            return
        pattern = re.compile(rf"^(\s*- )\[ \] (.*) (\^{re.escape(task_id)})\s*$", re.MULTILINE)
        updated = pattern.sub(rf"\1[x] \2 | {self.L['done_label']} {date_str} \3", cur, count=1)
        if updated != cur:
            self.write_text(rel, updated)

    def write_home(self, state: dict, is_tracked: Callable[[str], bool], now_ts: float) -> None:
        ticks = self.task_lines()
        groups = sorted(
            [g for g in (state.get("groups") or {}).values() if g.get("note") and g.get("message_count", 0) > 0],
            key=lambda g: g.get("last_message_at", 0),
            reverse=True,
        )
        open_items = []
        for g in groups:
            for t in g.get("tasks", []):
                if not t.get("done") and ticks.get(t.get("id")) is False:
                    open_items.append((t, g))
        open_items.sort(key=lambda pair: pair[0].get("at", 0), reverse=True)

        def fmt_stamp(ts_val: float) -> str:
            st = local_time(ts_val, self.tz)
            return f"{st['date']} {st['time']}"

        rows = []
        for g in groups:
            target = self.group_file(g) if self.read_text(self.group_file(g)) is not None else self.raw_file(g, g.get("last_message_at", now_ts))
            stem = target[:-3] if target.endswith(".md") else target
            paused = "" if is_tracked(g["key"]) else self.L["home_off"]
            rows.append(
                f"| [[{stem}\\|{g['note']}]]{paused} | {self.channel_label(g.get('channel', ''))} | {g.get('message_count', 0)} | {fmt_stamp(g.get('last_message_at', now_ts))} |"
            )

        task_stem = self.tasks_file()[:-3]
        task_bullets = []
        for t, _g in open_items[:20]:
            owner_str = f" - {md_inline(t['owner'], 80)}" if t.get("owner") else ""
            due_str = f" | {self.L['due_label']}: {md_inline(t['due'], 60)}" if t.get("due") else ""
            task_bullets.append(
                f"- {md_inline(t['text'], 300)}{owner_str}{due_str} | [[{task_stem}#^{t['id']}|{self.L['home_open_link']}]]"
            )
        if not task_bullets:
            task_bullets = [self.L["home_no_tasks"]]

        auto = "\n".join([
            AUTO_START,
            f"{self.L['home_updated']} {fmt_stamp(now_ts)}",
            "",
            f"## {self.L['home_groups']}",
            "",
            self.L["home_cols"],
            "|---|---|---:|---|",
            *rows,
            "",
            f"## {self.L['home_open_tasks']} ({len(open_items)})",
            "",
            *task_bullets,
            AUTO_END,
        ])

        home_rel = self.dirs["home"]
        cur = self.read_text(home_rel)
        if cur is None:
            self.write_text(
                home_rel,
                f"# {self.L['home_title']}\n\n{self.L['home_intro']}\n\n{auto}\n\n## {self.L['home_user_notes']}\n\n",
            )
            return
        a = cur.find(AUTO_START)
        b = cur.find(AUTO_END)
        if a < 0 or b < a:
            return  # User removed the auto block: respect their edit
        nxt = cur[:a] + auto + cur[b + len(AUTO_END):]
        if nxt != cur:
            self.write_text(home_rel, nxt)
