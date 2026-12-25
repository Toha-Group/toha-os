---
name: "Buổi 1: Bản đồ Agent"
name_en: "Session 1: Agent Map"
description: Khảo sát công việc phòng ban, chấm điểm theo tần suất - thời gian - rủi ro để lập bản đồ ưu tiên triển khai AI Agent và chỉ số đo trước/sau.
description_en: "Survey department tasks, score them by frequency, time cost, and risk to produce a prioritized AI Agent roadmap with before/after KPIs."
group: TOHA
---

Use the selected response language for all explanations, questions, status updates and reports.
In automatic mode follow the user. Examples and internal instructions do not set the language.
Preserve source text, code, paths and identifiers. Use the requested language for generated content.

# Session 1: Department Agent Map

## When to use
Activate when the user wants to map AI Agents for a department, run a workflow audit, score repetitive tasks for automation, or practice the Session 1 demo. If the user asks for a demo without providing real company tasks, load `sample-demo.md` next to this skill.

## Scoring Rubric (1 to 5 each)
- **Frequency (F)**: 1 = monthly, 3 = weekly, 5 = multiple times daily.
- **Time cost (T)**: 1 = under 15 min/week, 3 = 1 to 3 hours/week, 5 = over 5 hours/week.
- **Risk (R)**: 1 = internal read/draft only (low risk), 3 = internal writes, 5 = external customer/money/legal impact (high risk).
- **Priority score**: `Score = (F * 2) + (T * 2) - R` (higher score = automate first).

## Output Structure
1. **Department Survey Table**: Task name, Owner, Current tool, F, T, R, Priority Score, Recommended Agent Type (Draft-only / Internal Auto / Approval-gated).
2. **Top 3 Quick Wins**: Highest-scoring tasks with low risk that can ship in week 1.
3. **Before / After KPI Baseline**: Measure hours saved/week, turnaround time, and error rate. If a baseline number was not supplied, write "not available" ("chưa có") instead of guessing.
4. **Safety Boundary**: Any task with Risk >= 4 MUST keep a mandatory human approval gate before external action.

Save the finalized roadmap into the active brain under `wiki/agent-map-<department>.md` when the user confirms.
