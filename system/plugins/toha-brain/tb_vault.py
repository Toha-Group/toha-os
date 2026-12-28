"""Obsidian Markdown vault writer for Group Brain (bilingual VI/EN, append-only safety)."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable

import tb_due
import tb_profile
from tb_text import local_time, md_inline, norm_key, redact, safe_name, short_id

NEWEST_MARKER = "%% toha:newest %%"
AUTO_START = "%% toha:auto %%"
AUTO_END = "%% toha:auto-end %%"

CHANNEL_LABELS = {
    "vi": {"telegram": "Telegram", "zalo_personal": "Zalo cá nhân", "zalo": "Zalo OA", "messenger": "Messenger"},
    "en": {"telegram": "Telegram", "zalo_personal": "Personal Zalo", "zalo": "Zalo OA", "messenger": "Messenger"},
}

LABELS = {
    "vi": {
        "dirs": {
            "home": "00_Trang chủ nhóm.md",
            "groups": "01_Nhóm chat",
            "daily": "02_Nhật ký",
            "tasks": "03_Công việc",
            "decisions": "04_Quyết định",
            "knowledge": "05_Kiến thức",
            "customers": "06_Khách hàng và đối tác",
            "raw": "90_Tin gốc",
        },
        "tasks_file": "Việc cần làm.md",
        "questions_file": "Câu hỏi còn bỏ ngỏ.md",
        "decisions_prefix": "Quyết định",
        "group_fallback": "Nhóm",
        "unknown_sender": "Không rõ",
        "reply_label": "trả lời",
        "source_label": "nguồn",
        "decided_by": "chốt",
        "due_label": "hạn",
        "done_label": "xong",
        "edited_tag": "[đã sửa]",
        "revoked_tag": "[đã thu hồi]",
        "summary_removed": "[đã gỡ tóm tắt vì có tin bị thu hồi hoặc sửa]",
        "sec_decisions": "Quyết định",
        "sec_tasks": "Việc mới",
        "sec_done": "Việc đã xong",
        "sec_knowledge": "Kiến thức",
        "sec_customers": "Khách hàng và đối tác",
        "sec_questions": "Còn bỏ ngỏ",
        "file_failed": "Chưa đọc được tệp {name}, bạn mở xem giúp",
        "file_secret": "Không đọc tệp {name} vì có nhắc tới mật khẩu, mã hoặc khoá",
        "voice_failed": "Chưa nghe được tin thoại của {name}, bạn mở nghe trực tiếp",
        "voice_secret": "Không ghi lại tin thoại của {name} vì có thể có mật khẩu, mã hoặc khóa",
        "topic_fallback": "Ghi chú chung",
        "customer_fallback": "Chưa rõ tên",
        "home_title": "Bộ não nhóm",
        "home_intro": "Phần giữa hai dấu ẩn bên dưới do TOHA tự cập nhật. Bạn viết thêm ở ngoài phần đó.",
        "home_updated": "Cập nhật lúc",
        "home_groups": "Nhóm chat",
        "home_cols": "| Nhóm | Kênh | Tin đã ghi | Tin mới nhất |",
        "home_off": " (đang tắt)",
        "home_open_tasks": "Việc đang mở",
        "home_no_tasks": "Chưa có việc nào.",
        "home_open_link": "mở",
        "home_user_notes": "Ghi chú của bạn",
        "tasks_header": "# Việc cần làm\n\nTích vào ô khi xong. TOHA cũng tự tích khi nhóm chat báo đã xong.\n",
        "questions_header": "# Câu hỏi còn bỏ ngỏ\n",
        "daily_prefix": "Nhật ký",
        "group_note_intro": "Bạn ghi chú riêng ở phần này. TOHA không sửa, và bot trong nhóm không đọc được.",
        "raw_group_prefix": "Nhóm",
        "profile_suffix": "Hồ sơ",
        "profile_title": "Hồ sơ nhóm",
        "profile_intro": "Phần giữa hai dấu ẩn do TOHA tự cập nhật. Muốn sửa cho đúng thì ghi vào ô Lời dặn của nhóm ở trang Bộ não nhóm.",
        "profile_kind": "Loại nhóm",
        "profile_kinds": {"internal": "Nội bộ", "customers": "Có khách hàng", "partners": "Đối tác", "class": "Lớp học",
                          "family": "Gia đình, bạn bè", "other": "Khác"},
        "profile_people": "Ai giữ vai trò gì",
        "profile_guess": " (đoán)",
        "profile_ask": "Cần bạn cho biết",
        "kinds": {"image": "(ảnh)", "sticker": "(nhãn dán)", "file": "(tệp)", "video": "(video)",
                  "audio": "(tin thoại)"},
        "other_kind": "(tin không phải chữ)",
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
        "summary_removed": "[summary removed: a message was recalled or edited]",
        "sec_decisions": "Decisions",
        "sec_tasks": "New tasks",
        "sec_done": "Completed tasks",
        "sec_knowledge": "Knowledge",
        "sec_customers": "Customers & partners",
        "sec_questions": "Open questions",
        "file_failed": "The file {name} could not be read, please open it yourself",
        "file_secret": "The file {name} was not read because it speaks of passwords, codes or keys",
        "voice_failed": "The voice message of {name} could not be heard, please listen to it yourself",
        "voice_secret": "The voice message of {name} was not written down because it may hold a password, code or key",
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
        "group_note_intro": "Write your own notes in this part. TOHA leaves it alone, and the bot in the group cannot read it.",
        "raw_group_prefix": "Group",
        "profile_suffix": "Profile",
        "profile_title": "Group profile",
        "profile_intro": "TOHA updates the part between the hidden markers. To correct it, write in the group's Your instructions box on the Group Brain page.",
        "profile_kind": "Kind of group",
        "profile_kinds": {"internal": "Internal", "customers": "With customers", "partners": "Partners", "class": "Class",
                          "family": "Family and friends", "other": "Other"},
        "profile_people": "Who holds which role",
        "profile_guess": " (a guess)",
        "profile_ask": "TOHA needs you to say",
        "kinds": {"image": "(photo)", "sticker": "(sticker)", "file": "(file)", "video": "(video)",
                  "audio": "(voice message)"},
        "other_kind": "(not a text message)",
    },
}


def vault_lang(root: Path | str, wanted: str) -> str:
    """The language of the folders already in this brain, else `wanted`. Changing the app's language must not start a
    second set of folders beside the first one."""
    base = Path(root)
    for code, labels in LABELS.items():
        if any((base / labels["dirs"][key]).exists() for key in ("home", "tasks", "raw")):
            return code
    return wanted if wanted in LABELS else "vi"


def wiki_link(rel_path: str, label: str = "") -> str:
    stem = rel_path[:-3] if rel_path.endswith(".md") else rel_path
    return f"[[{stem}|{label}]]" if label else f"[[{stem}]]"


def raw_block_id(msg_id: object) -> str:
    return f"m-{short_id(msg_id)}"


def same_quote(said: str, texts: list[str]) -> bool:
    """Whether a quote (as written in the archive) repeats one of `texts`: a channel may cut a long quote and not every
    one gives the id of the quoted message."""
    said = re.sub(r"(?: \.\.\. \(truncated\)|\.\.\.|…)$", "", said.strip()).strip()
    return len(said) >= 5 and any(said == t or (len(said) >= 20 and t.startswith(said)) for t in texts)


class GroupBrainVault:
    """Obsidian vault writer. It only adds lines and preserves manual edits and deletions; `take_back` is the exception."""

    def __init__(self, root: Path | str, tz_name: str = "Asia/Ho_Chi_Minh", lang: str = "vi"):
        self.root = Path(root).resolve()
        self.tz = tz_name or "Asia/Ho_Chi_Minh"
        self.lang = lang if lang in LABELS else "vi"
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

    def profile_file(self, group: dict) -> str:
        return f"{self.dirs['groups']}/{group['note']} - {self.L['profile_suffix']}.md"

    def raw_file(self, group: dict, ts: float) -> str:
        stamp = local_time(ts, self.tz)
        return f"{self.dirs['raw']}/{group['note']}/{stamp['date']}.md"

    def tasks_file(self) -> str:
        return f"{self.dirs['tasks']}/{self.L['tasks_file']}"

    def questions_file(self) -> str:
        return f"{self.dirs['tasks']}/{self.L['questions_file']}"

    def _group_header(self, group: dict) -> str:
        return (
            f"---\ntype: group-chat\nchannel: {self.channel_label(group.get('channel', ''))}\n---\n"
            f"# {group['note']}\n\n{self.L['group_note_intro']}\n"
        )

    def ensure_group_file(self, group: dict) -> None:
        """Create the group's note once, so links to it open before the first AI run. Deleted later = stays deleted."""
        if group.get("note_created"):
            return
        rel = self.group_file(group)
        if self.read_text(rel) is None:
            self.write_text(rel, f"{self._group_header(group)}\n{NEWEST_MARKER}\n")
        group["note_created"] = True

    def _md_files(self, *keys: str) -> list[str]:
        out = []
        for key in keys:
            folder = self.abs_path(self.dirs[key])
            out.extend(f"{self.dirs[key]}/{p.name}" for p in sorted(folder.glob("*.md")) if p.is_file() and not p.is_symlink())
        return out

    def _raw_files(self, group: dict) -> list[str]:
        folder = f"{self.dirs['raw']}/{group['note']}"
        return [f"{folder}/{p.name}" for p in sorted(self.abs_path(folder).glob("*.md"), reverse=True)]

    def revoked_ids(self, group: dict) -> set[str]:
        """Archive ids of the messages the raw archive already shows as recalled."""
        line = re.compile(rf"\*\*: {re.escape(self.L['revoked_tag'])}(?: {re.escape(self.L['revoked_tag'])})? \^(m-[0-9a-f]+)[ \t]*$", re.MULTILINE)
        return {bid for rel in self._raw_files(group) for bid in line.findall(self.read_text(rel) or "")}

    def _raw_line(self) -> re.Pattern:
        """One message line of the raw archive, as `write_raw` writes it."""
        return re.compile(
            rf"^(?P<head>- \d\d:\d\d \*\*.*?\*\*:)(?P<quote> _\({re.escape(self.L['reply_label'])}: (?P<said>.*?)\)_)? "
            rf"(?P<body>.*) \^(?P<id>m-[0-9a-f]+)[ \t]*$", re.MULTILINE)

    def rewrite(self, state: dict, group: dict, msg: dict) -> bool:
        """Put the new text of a message edited in the chat into its archive line, and remove what the AI made from the
        old one. False when nothing changed: same text, recalled, or a line the owner deleted."""
        bid = raw_block_id(msg["id"])
        body = f"{self.L['edited_tag']} {md_inline(redact(msg['text']))}"
        for rel in self._raw_files(group):
            text = self.read_text(rel) or ""
            m = next((m for m in self._raw_line().finditer(text) if m["id"] == bid), None)
            if m is None:
                continue
            if m["body"] == body or m["body"].startswith(self.L["revoked_tag"]):
                return False
            self.write_text(rel, text[:m.start("body")] + body + text[m.end("body"):])
            self._drop_made_from(state, group, {bid}, {bid: f"{Path(rel).stem} {m['head'][2:7]}"})
            return True
        return False

    def write_heard(self, group: dict, msg: dict) -> None:
        """Put what a voice message says into its archive line, unless the line changed meanwhile (recalled, or the
        owner's own words)."""
        bid, empty = raw_block_id(msg["id"]), self.L["kinds"]["audio"]
        rel = self.raw_file(group, msg.get("ts", 0))
        text = self.read_text(rel) or ""
        m = next((m for m in self._raw_line().finditer(text) if m["id"] == bid), None)
        if m and m["body"] == empty:
            self.write_text(rel, text[:m.start("body")] + md_inline(redact(msg["text"])) + text[m.end("body"):])

    def hide_values(self, group: dict, fixes: dict[str, dict]) -> tuple[int, int]:
        """Take secrets out of what was written before the hiding rules knew them. `fixes`: archive id -> {"values": the
        texts to hide in that message, "quote": hide what it quotes}. Only the value goes, the rest of a line stays.
        Returns (lines changed, lines the owner wrote that still hold such a value: those are left alone)."""
        mark = md_inline("[redacted]")

        def swap(text: str, values: set[str]) -> str:
            for value in sorted(values, key=len, reverse=True):
                text = re.sub(rf"(?<!\w){re.escape(md_inline(value))}(?!\w)", lambda _m: mark, text)
            return text

        long = {v for fix in fixes.values() for v in fix["values"] if len(v) >= 6}
        changed = left = 0
        raw_line = self._raw_line()
        for rel in self._raw_files(group):
            lines = (self.read_text(rel) or "").split("\n")
            for i, line in enumerate(lines):
                m = raw_line.match(line)
                fix = fixes.get(m["id"]) if m else None
                if not fix:
                    continue
                quote = f" _({self.L['reply_label']}: {mark})_" if m["quote"] and fix["quote"] else m["quote"] or ""
                lines[i] = f"{m['head']}{quote} {swap(m['body'], set(fix['values']))} ^{m['id']}"
                changed += lines[i] != line.rstrip()
            self._put_lines(rel, lines)

        source = re.compile(rf"\[\[{re.escape(self.dirs['raw'] + '/' + group['note'])}/[^\]#]*#\^(m-[0-9a-f]+)\|")
        ours = re.compile(r" \^[vqkchb]-[0-9a-f]+[ \t]*$")
        page = self.group_file(group)
        link = wiki_link(page, group["note"])
        for rel in [*self._md_files("tasks", "decisions", "knowledge", "customers", "daily"), page]:
            lines = (self.read_text(rel) or "").split("\n")
            below = False
            for i, line in enumerate(lines):
                below = below or line.strip() == NEWEST_MARKER.strip()
                made_here = below if rel == page else bool(ours.search(line)) and link in line
                if not made_here:
                    left += swap(line, long) != line
                    continue
                near = {v for bid in source.findall(line) for v in (fixes.get(bid) or {"values": ()})["values"]}
                lines[i] = swap(line, long | near)
                changed += lines[i] != line
            self._put_lines(rel, lines)
        return changed, left

    def _put_lines(self, rel: str, lines: list[str]) -> None:
        text = "\n".join(lines)
        if text != (self.read_text(rel) or ""):
            self.write_text(rel, text)

    def take_back(self, state: dict, group: dict, gone: set[str]) -> tuple[set[str], list[str]]:
        """Remove messages recalled in the chat (`gone`: archive ids) and everything the AI made from them.

        Returns (archive ids of the messages concerned, the recalled texts). A message that quotes a recalled one is
        concerned too: its quote is emptied, and what the AI made from it may repeat the quote. Lines the owner wrote
        carry no source link of ours and stay."""
        raw_line = self._raw_line()
        tag = self.L["revoked_tag"]
        pages = {rel: self.read_text(rel) or "" for rel in self._raw_files(group)}
        texts, known, when = [], set(), {}
        for rel, text in pages.items():
            for m in raw_line.finditer(text):
                known.add(m["id"])
                if m["id"] in gone:
                    when[m["id"]] = f"{Path(rel).stem} {m['head'][2:7]}"
                    if not m["body"].startswith(tag):
                        texts.append(m["body"].removeprefix(f"{self.L['edited_tag']} "))
        quotes = group.get("quotes") or {}
        touched = set(gone)

        def redraw(m: re.Match) -> str:
            if m["id"] in gone:
                return f"{m['head']} {tag} ^{m['id']}"
            target = quotes.get(m["id"])
            if m["quote"] and m["said"] != tag and (target in gone or (target not in known and same_quote(m["said"], texts))):
                touched.add(m["id"])
                when[m["id"]] = f"{day} {m['head'][2:7]}"
                return f"{m['head']} _({self.L['reply_label']}: {tag})_ {m['body']} ^{m['id']}"
            return m.group(0)

        for rel, text in pages.items():
            day = Path(rel).stem
            new = raw_line.sub(redraw, text)
            if new != text:
                self.write_text(rel, new)
        self._drop_made_from(state, group, touched, when)
        return touched, texts

    def _drop_made_from(self, state: dict, group: dict, ids: set[str], when: dict[str, str]) -> None:
        """Take the AI's lines that link to the raw messages `ids` out of the notes, and the summaries that covered them."""
        if tb_profile.forget(group, ids):
            self.write_profile(group)
        source = re.compile(rf"\[\[{re.escape(self.dirs['raw'] + '/' + group['note'])}/[^\]#]*#\^(m-[0-9a-f]+)\|")
        own_block = re.compile(r" \^([vqkch]-[0-9a-f]+)[ \t]*$")
        blocks: set[str] = set()
        for rel in self._md_files("tasks", "decisions", "knowledge", "customers"):
            text = self.read_text(rel) or ""
            kept = []
            for line in text.split("\n"):
                block = own_block.search(line)
                if block and ids.intersection(source.findall(line)):
                    blocks.add(block[1])
                else:
                    kept.append(line)
            new = "\n".join(kept)
            if new == text:
                continue
            title = Path(rel).stem
            if new.strip() == f"# {title}" and rel.startswith((self.dirs["knowledge"] + "/", self.dirs["customers"] + "/")):
                self.abs_path(rel).unlink()     # nothing but our own heading is left, and the name came from the message
                self._mark(rel)
            else:
                self.write_text(rel, new)
            if not source.search(new):
                group["topics"] = [t for t in group.get("topics") or [] if norm_key(t) != norm_key(title)]
        emitted = state.setdefault("notes", {})
        for block in blocks:
            emitted.pop(block, None)            # said again by somebody else later, it may be noted again
        lost = [t for t in group.get("tasks") or [] if t.get("id") in blocks]
        group["tasks"] = [t for t in group.get("tasks") or [] if t.get("id") not in blocks]

        batches = {b for b, members in (group.get("batches") or {}).items() if ids.intersection(members)}
        listed = {m for members in (group.get("batches") or {}).values() for m in members}
        unlisted = [stamp for bid, stamp in when.items() if bid not in listed]      # distilled before 1.0.2
        self._clean_group_page(group, ids, source, blocks, {f"- {md_inline(t.get('text'), 600)}" for t in lost}, batches, unlisted)
        for rel in self._md_files("daily") if batches else ():
            text = self.read_text(rel) or ""
            new = re.sub(r"^(- \d\d:\d\d \| \[\[[^\]]*\]\]:) .* \^(b-[0-9a-f]+)[ \t]*$",
                         lambda m: f"{m[1]} {self.L['summary_removed']} ^{m[2]}" if m[2] in batches else m[0], text, flags=re.MULTILINE)
            if new != text:
                self.write_text(rel, new)

    def _clean_group_page(self, group: dict, ids: set[str], source: re.Pattern, blocks: set[str], done_lines: set[str],
                          batches: set[str], unlisted: list[str]) -> None:
        rel = self.group_file(group)
        text = self.read_text(rel)
        if text is None or NEWEST_MARKER not in text:
            return
        head, marker, tail = text.partition(NEWEST_MARKER)      # above the marker is the owner's part
        span = re.compile(r"^## (\d{4}-\d\d-\d\d) (\d\d:\d\d)(?:-| -> (\d{4}-\d\d-\d\d) )(\d\d:\d\d)$")
        task_link = re.compile(r"#\^(v-[0-9a-f]+)\|")
        out: list[str] = []
        covered = False
        for line in tail.split("\n"):
            when = span.match(line)
            if when:
                first, last = f"{when[1]} {when[2]}", f"{when[3] or when[1]} {when[4]}"
                covered = any(first <= stamp <= last for stamp in unlisted)
            summary = re.search(r" \^(b-[0-9a-f]+)[ \t]*$", line)
            if summary:
                if covered:
                    batches.add(summary[1])
                if summary[1] in batches:
                    line = f"{self.L['summary_removed']} ^{summary[1]}"
            elif line.startswith("- ") and (ids.intersection(source.findall(line)) or blocks.intersection(task_link.findall(line))
                                            or line in done_lines):
                continue
            out.append(line)
        titles = {f"**{self.L[k]}**" for k in ("sec_decisions", "sec_tasks", "sec_done", "sec_knowledge", "sec_customers", "sec_questions")}
        tidy: list[str] = []
        for i, line in enumerate(out):
            if line in titles and not (i + 1 < len(out) and out[i + 1].startswith("- ")):
                if tidy and not tidy[-1]:
                    tidy.pop()
                continue
            tidy.append(line)
        new = head + marker + "\n".join(tidy)
        if new != text:
            self.write_text(rel, new)

    def write_raw(self, group: dict, messages: list[dict]) -> None:
        self.ensure_group_file(group)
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
                    quote = f" _({self.L['reply_label']}: {md_inline(redact(msg['quote']), 160).replace(')_', ') _')})_"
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
        for idx, ref_num in enumerate(refs, 1):      # every source: a recall finds its lines by these links
            msg = messages[ref_num - 1]
            raw_stem = self.raw_file(group, msg.get("ts", 0))[:-3]
            lbl = f"{self.L['source_label']} {idx}" if len(refs) > 1 else self.L["source_label"]
            parts.append(f"[[{raw_stem}#^{raw_block_id(msg['id'])}|{lbl}]]")
        return " ".join(parts)

    def apply_batch(self, state: dict, group: dict, batch: dict) -> None:
        result = batch["result"]
        messages = batch["messages"]
        if not result.get("summary") and not result.get("done_tasks"):
            return      # small talk only: the raw archive already has it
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

        def once_open(task: dict) -> tuple[str, bool]:
            """`once` for a task: one that was ticked is over, so the same words said later are a new task ("send the
            weekly report"). A line the owner deleted, or a task still open, is not noted again."""
            said_at = max(messages[n - 1].get("ts", 0) for n in task["refs"])
            finished = {t["id"]: t.get("done_at") or 0 for t in group.get("tasks", []) if t.get("done")}
            block, fresh = once("v", task["text"])
            turn = 1
            while not fresh and ticks.get(block) and said_at > finished.get(block, 0):
                turn += 1
                block, fresh = once("v", f"{task['text']} #{turn}")
            return block, fresh

        def put(rel: str, header: str, block: str, fresh: bool, line: str) -> None:
            if not fresh:
                return
            if not self.has_block(rel, block):
                self.append_lines(rel, header, [f"{line} ^{block}"])
            emitted[block] = batch_id

        page_sections: dict[str, list[str]] = {}
        ticks = self.task_lines()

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
            block, fresh = once_open(task)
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
                        "due_date": self._due_date(task, messages),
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
            found["done"], found["done_at"] = True, messages[-1].get("ts", 0)
            add_section(self.L["sec_done"], f"- {md_inline(found['text'], 600)} | "
                                            f"[[{self.tasks_file()[:-3]}#^{done_id}|{self.L['home_open_link']}]]")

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
        covers = group.setdefault("batches", {})
        covers[batch_block] = [raw_block_id(m["id"]) for m in messages]
        for old in list(covers)[:-300]:
            del covers[old]
        group_rel = self.group_file(group)
        if not self.has_block(group_rel, batch_block):
            body = [f"## {span}", "", f"{md_inline(result['summary'], 2000)} ^{batch_block}"]
            for title, sec_lines in page_sections.items():
                body.extend(["", f"**{title}**", *sec_lines])
            self.prepend_block(group_rel, self._group_header(group), "\n".join(body))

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

    def apply_profile(self, group: dict, batch: dict) -> None:
        messages = batch["messages"]
        if tb_profile.merge(group, batch["result"].get("profile") or {},
                            lambda refs: [raw_block_id(messages[n - 1]["id"]) for n in refs],
                            lambda refs: self.source_links(group, messages, refs)):
            self.write_profile(group)

    def write_profile(self, group: dict) -> None:
        """The group's profile note. A note the owner deleted stays deleted, and so does a removed auto block."""
        p, L, rel = group.get("profile") or {}, self.L, self.profile_file(group)
        body = [AUTO_START, f"{L['raw_group_prefix']}: {wiki_link(self.group_file(group), group['note'])}"]
        if p.get("kind"):
            body.append(f"{L['profile_kind']}: {L['profile_kinds'][p['kind']]}")
        if p.get("about"):
            body += ["", f"{md_inline(p['about'], 400)} | {p['about_links']}"]
        if p.get("people"):
            body += ["", f"## {L['profile_people']}", ""]
            body += [f"- **{md_inline(row['name'], 80)}**: {md_inline(row['role'], 100)}"
                     f"{'' if row['sure'] else L['profile_guess']} | {row['links']}" for row in p["people"].values()]
        if p.get("ask"):
            body += ["", f"## {L['profile_ask']}", "", *(f"- {md_inline(q['text'], 250)}" for q in p["ask"])]
        auto = "\n".join([*body, AUTO_END])
        cur = self.read_text(rel)
        if cur is None:
            if not group.get("profile_created"):
                self.write_text(rel, f"# {L['profile_title']} {group['note']}\n\n{L['profile_intro']}\n\n{auto}\n")
                group["profile_created"] = True
            return
        a, b = cur.find(AUTO_START), cur.find(AUTO_END)
        if 0 <= a < b and (new := cur[:a] + auto + cur[b + len(AUTO_END):]) != cur:
            self.write_text(rel, new)

    def task_lines(self) -> dict[str, bool]:
        result: dict[str, bool] = {}
        content = self.read_text(self.tasks_file()) or ""
        for line in content.splitlines():
            m = re.match(r"^\s*- \[(.)\] .*\^(v-[0-9a-f]+)\s*$", line)
            if m:
                result[m.group(2)] = m.group(1) != " "
        return result

    def _due_date(self, task: dict, messages: list[dict]) -> str:
        due = task.get("due_date") or ""
        said = local_time(max(messages[n - 1].get("ts", 0) for n in task["refs"]), self.tz)["date"]
        return due if due and tb_due.believable(due, said) else ""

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

    def _is_mine(self, group: dict) -> bool:
        """Whether this group is archived in this brain: another brain's groups are not named on this one's home page."""
        root = group.get("brain_root")
        return Path(root).resolve() == self.root if root else self.abs_path(f"{self.dirs['raw']}/{group['note']}").is_dir()

    def write_home(self, state: dict, is_tracked: Callable[[str], bool], now_ts: float) -> None:
        ticks = self.task_lines()
        groups = sorted(
            [g for g in (state.get("groups") or {}).values()
             if g.get("note") and g.get("message_count", 0) > 0 and self._is_mine(g)],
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
