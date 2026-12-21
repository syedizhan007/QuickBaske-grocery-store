# Tasks: Customer agent and backend

- Plan: specs/05-customer-agent/plan.md

- [x] 1 (A1–A12): Write offline fake model and TestClient acceptance tests and run red. | Files: tests/test_customer_agent.py, tests/test_api.py | Done when failures show missing feature.
- [x] 2 (A1–A4, A7): Load customers and implement scoped tools. | Files: copilot/customer_agent.py | Done when identity and ownership checks pass.
- [ ] 3 (A5–A6, A9, A11–A12): Complete agent source grounding, logging and Feature 6 ticket integration. | Files: copilot/customer_agent.py | Done when every policy answer is grounded, customer logs meet the Phase 1 schema, and ticket behavior works.
- [ ] 4 (A1–A3, A8–A12): Complete API integration with Feature 6 handover and persistent ticket desk. | Files: copilot/api.py | Done when all endpoint behavior meets the contract.
- [ ] 5 (A1–A12): Run full offline suite and all live manual endpoint checks. | Done when all required checks pass, including real sourced policy answers.
- [ ] 6: Review changes and prepare feature PR for merge. | Done when code and spec agree and no required feature behavior is stubbed.

## Verification so far
- Full offline suite: 161 passed. Local Qdrant thread access is covered by TestClient with fake embeddings.
- Real Gemini login as C-105 and order lookup returned QB-1005 out for delivery. Wrong login and unknown customer returned the same message. Cross-customer QB-1003 was not disclosed, and claiming C-103 still returned C-105's order.
- Real card policy search is not yet passing reliably. Gemini embeddings returned HTTP 500 INTERNAL during the API flow; the API returned a safe apology. A standalone search previously retrieved the correct page. Retest with the real provider.
- Customer refund and ticket creation are explicitly unavailable until Feature 6; no refund is paid and no fabricated ticket is reported. Flagged chats are logged, but customer ticket creation on three strikes is pending Feature 6.
- Direct-answer detection currently covers specific English policy phrases and is not a complete guarantee for all languages and phrasings. Finish stronger grounding before marking A5 complete.
