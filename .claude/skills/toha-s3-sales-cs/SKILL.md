---
name: "Buổi 3: Kinh doanh & CSKH"
name_en: "Session 3: Sales & Customer Care"
description: Chấm điểm cơ hội bán hàng, nhắc chăm sóc khách im lặng sau 3 ngày kèm tin nhắn nháp chờ duyệt, và cập nhật sổ khách hàng Markdown.
description_en: "Score sales leads, alert on leads silent for 3+ days with approval-gated follow-up drafts, and maintain lightweight Markdown customer records."
group: TOHA
---

Use the selected response language for all explanations, questions, status updates and reports.
In automatic mode follow the user. Examples and internal instructions do not set the language.
Preserve source text, code, paths and identifiers. Use the requested language for generated content.

# Session 3: Sales & Customer Care

## When to use
Activate when scoring leads, checking silent customers who need follow-up, drafting customer care replies, or updating customer records in the Obsidian brain. For a demo without live accounts, load `sample-demo.md` next to this skill.

## Rules
1. **Approval gate**: NEVER send a follow-up message or price quote directly to a customer without explicit human approval. Always present the draft tagged `[WAITING FOR APPROVAL]` and name the assigned salesperson.
2. **Source grounding**: Every customer detail, quote price, and last-contact date MUST come from vault notes or `toha_brain_search`. Write "not available" ("chua co") for missing fields.

## Workflows
### A. Lead Scoring (0 to 100)
- Need clarity (0-30) + Budget fit (0-25) + Decision authority (0-25) + Urgency/timeline (0-20).
- Classify: Hot (>= 75), Warm (45-74), Cold (< 45).

### B. 3-Day Silent Customer Check
Scan customer notes in `06_Khach hang va doi tac/` (or `06_Customers & Partners/`) and recent inbox/group records. For every Warm/Hot lead with no reply in >= 3 days:
1. List Customer Name, Assigned Rep, Last Contact Date, Last Topic (with source note).
2. Draft a short, polite, non-pushy follow-up message tailored to their last topic.
3. Stop and wait for approval before sending.

### C. Markdown CRM Record Format
Keep one file per customer with frontmatter (`stage`, `owner`, `score`, `last_contact`, `next_follow_up`) and append-only interaction log lines.
