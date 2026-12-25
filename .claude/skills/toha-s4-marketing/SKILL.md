---
name: "Buổi 4: Phòng Marketing"
name_en: "Session 4: Marketing Department"
description: Lập lịch nội dung, duyệt bài theo giọng thương hiệu, cảnh báo chỉ số quảng cáo bất thường theo quy trình Ý tưởng -> Chờ duyệt -> Lên lịch.
description_en: "Build a content calendar, review drafts against brand voice, and flag ad-metric anomalies using an Idea -> Review -> Approval -> Schedule pipeline."
group: TOHA
---

Use the selected response language for all explanations, questions, status updates and reports.
In automatic mode follow the user. Examples and internal instructions do not set the language.
Preserve source text, code, paths and identifiers. Use the requested language for generated content.

# Session 4: Marketing Department Pipeline

## When to use
Activate when planning a weekly content calendar, drafting or reviewing social/blog posts against brand voice, or reviewing ad performance metrics. If running a classroom demo without live pages/ad accounts, load `sample-demo.md` next to this skill.

## Rules
1. **Publish & spend approval gate**: NEVER publish a post or change an ad budget without explicit user approval. Move items strictly through: `Idea -> Draft -> Brand Review -> [WAITING FOR APPROVAL] -> Approved / Scheduled`.
2. **Real numbers only**: Every CTR, CPA, ROAS, or spend figure MUST cite the report file or tool output. If metrics are absent, write "not available" ("chua co").

## Workflows
### A. Content Calendar
Generate a Markdown table: Date, Channel, Pillar, Hook/Title, CTA, Status (`Idea` / `Draft` / `Waiting Approval` / `Scheduled`), Owner.

### B. Brand-Voice Review Checklist
Check every draft against:
- Clear target audience pain point in the first 2 lines.
- Matches brand tone (check `wiki/` or `memory/` brand notes first).
- Zero unverified claims, zero forbidden compliance phrases.
- Single clear CTA.

### C. Ad Anomaly Alert
Flag campaigns where CPA rises > 25% vs 7-day average, spend paces > 120% of daily cap, or CTR drops > 30%. Recommend pause/creative refresh options and wait for human sign-off.
