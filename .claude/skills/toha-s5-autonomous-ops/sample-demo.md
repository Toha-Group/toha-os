# Sample Demo Data - Session 5 (Cross-Department Autonomous Ops)

Trigger event: New client signed (`ABC Logistics`, package: Business Onboarding 20 seats, kickoff target: next Monday, deposit: 50% on signing).

3-Agent Handoff Trace:
1. **Sales Agent**: Extracts deal scope, contacts (Mr. Nam), and signed terms into `06_Khach hang va doi tac/ABC Logistics.md`.
2. **Operations Agent**: Prepares kickoff checklist, assigns PM Huy, drafts welcome message for the client Zalo group -> pauses at `[APPROVAL REQUIRED]` for PM Huy to review before sending.
3. **Accounting Assistant**: Prepares 50% deposit invoice checklist and 7-day payment reminder task -> pauses at `[APPROVAL REQUIRED]` for Accounting lead before issuing invoice.
