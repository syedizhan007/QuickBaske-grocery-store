# Tasks: Tickets, handover and staff desk

- Plan: specs/06-tickets/plan.md

- [ ] 1 (T1–T13, X2–X4): Write offline acceptance tests; run red. | Files: tests/test_tickets.py | Done when missing implementation fails.
- [ ] 2 (T1–T3, T7, T10): Implement SQLite ticket desk and state rules. | Files: copilot/tickets.py | Done when desk tests pass.
- [ ] 3 (T1, T8, X3): Implement persistent refunds and tickets with atomic duplicate prevention. | Files: copilot/store.py | Done when restart and concurrency tests pass.
- [ ] 4 (T4–T6): Implement deterministic handover and structured triage. | Files: copilot/tickets.py, copilot/triage.py | Done when triage and priority tests pass.
- [ ] 5 (T8–T10, T12–T13): Connect customer agent and API. | Files: copilot/customer_agent.py, copilot/api.py | Done when ownership and customer workflow tests pass.
- [ ] 6 (T11–T12): Implement staff desk commands. | Files: copilot/cli.py | Done when staff workflows pass.
- [ ] 7: Run full offline suite and real local walkthrough, document results. | Done when all checks pass.

## Verification
- Full offline suite: 218 passed.
- Real Gemini + local Qdrant: Roman Urdu card question returned a Roman Urdu FAQ source; small expired milk refund returned RF-0001 for Rs 520; large kettle refund created an open Rs 6,500 ticket and paid only after staff CLI approval.
- Repeated human requests returned one ticket; staff reply appeared in customer tickets. After the duplicate-handover fix, real Gemini returned one open ticket without a contradictory error.
- Restart retained both refunds and resolved ticket; duplicate refund was refused. Real structured triage marked smoke/shock urgent.
- Remaining: complete multilingual coverage and Feature 8 evals are not yet verified. Feature 5 prerequisite PR remains draft, so this branch is stacked on it.
