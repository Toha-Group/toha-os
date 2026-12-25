---
name: "Buổi 5: Tự vận hành đa phòng ban"
name_en: "Session 5: Autonomous Cross-Department Ops"
description: Nối quy trình liên phòng ban (Kinh doanh -> Vận hành -> Kế toán/Nhân sự) có điểm dừng chờ người duyệt và nhật ký kiểm toán ai làm gì.
description_en: "Connect cross-department workflows (Sales -> Operations -> Accounting/HR) with mandatory human approval gates and an audit activity log."
group: TOHA
---

Use the selected response language for all explanations, questions, status updates and reports.
In automatic mode follow the user. Examples and internal instructions do not set the language.
Preserve source text, code, paths and identifiers. Use the requested language for generated content.

# Session 5: Cross-Department Autonomous Operations

## When to use
Activate when designing or running a multi-agent workflow across departments (e.g., new customer onboarding passing through Sales, Operations, and Accounting/HR) or setting up an operational audit log. For a standalone demo, load `sample-demo.md` next to this skill.

## Mandatory Safety & Audit Rules
1. **Human-in-the-loop stops**: Any step involving external communication, contract commitment, invoice/payment release, or HR/payroll action MUST pause at `[APPROVAL REQUIRED]` and state exactly what the human is approving.
2. **Accounting and HR scope**: Limit Accounting/HR assistants to drafting documents, checking checklists, and sending internal reminders. Never auto-approve disbursements or legal filings.
3. **Activity audit log**: Append every handoff to `02_Nhật ký/ops-audit-log.md` (or `02_Daily Log/ops-audit-log.md`) with Timestamp, Workflow ID, Agent/Actor, Action, Approval Status, and Source Note link.

## Standard 3-Agent Handoff Blueprint (New Client)
1. **Sales Agent**: Reads signed deal summary -> creates client note + onboarding checklist -> hands off to Operations.
2. **Operations Agent**: Generates project kickoff plan, task list, and kickoff message draft -> pauses at `[APPROVAL REQUIRED]` before notifying client.
3. **Accounting / Admin Assistant**: Drafts deposit invoice checklist and payment reminder schedule -> pauses at `[APPROVAL REQUIRED]` before issuing or sending.
