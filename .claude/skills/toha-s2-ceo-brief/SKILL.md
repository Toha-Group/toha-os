---
name: "Buổi 2: Trợ lý Giám đốc"
name_en: "Session 2: CEO Assistant"
description: Lập báo cáo sáng 7h lấy từ Bộ não nhóm (kèm nguồn tin gốc), biên bản họp chuẩn và soạn thư/tin nhắn chờ duyệt.
description_en: "Generate a 7 AM morning briefing from Group Brain with source links, structured meeting minutes, and draft replies waiting for approval."
group: TOHA
---

Use the selected response language for all explanations, questions, status updates and reports.
In automatic mode follow the user. Examples and internal instructions do not set the language.
Preserve source text, code, paths and identifiers. Use the requested language for generated content.

# Session 2: CEO Assistant (Morning Brief, Minutes, Approval-Gated Drafts)

## When to use
Activate when the user asks for a morning CEO briefing, meeting minutes, or an executive email/message draft. If no real Group Brain notes exist yet and the user asks for a demo, load `sample-demo.md` next to this skill.

## Rules (Non-negotiable)
1. **Always cite sources**: Use `toha_brain_search` and recent vault notes (`02_Nhật ký/`, `03_Công việc/`, `04_Quyết định/`, or English equivalents). Every bullet point and every figure MUST cite the note/message link. If data is missing for a section, write "not available" ("chưa có") and never invent numbers. In a scheduled job `toha_brain_search` refuses to answer (no person is asking): read those note files directly instead.
2. **Approval gate**: Draft emails, Zalo messages, or Telegram replies are saved as DRAFTS only. NEVER send an external message without explicit confirmation from the user.

## Workflows
### A. 7 AM Morning Brief
Produce four concise sections:
1. **Decisions finalized yesterday** (with decision maker and source link).
2. **Overdue or due-today tasks** (owner, due date, source link).
3. **Open blockers / unanswered questions** requiring CEO input.
4. **Suggested top 3 priorities for today**.

### B. Meeting Minutes
Extract: Date, Attendees, Agenda, Key Decisions (who decided), Action Items (Task, Owner, Due Date), and Open Risks. Save to `02_Nhật ký/` or `sources/`.

### C. Executive Drafts
Present the recipient, subject/channel, and proposed text clearly marked `[WAITING FOR APPROVAL]` before any send tool may be called.
