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

## Follow-up verification
- Offline regression: 165 passed, including no-tool direct-answer fallback in Roman Urdu and customer-scoped tool timing and safe failure logs.
- Customer-facing answers with no tool result now use a generic support prompt instead of unchecked model content. This does not prove all model responses using unrelated tools are grounded.
- Real Gemini order lookup returned QB-1005 correctly. The API flow for card payment still returned a safe help-center-unavailable response; an earlier provider diagnostic reported Gemini embeddings 500 INTERNAL. A separate direct Gemini embedding check returned 768 dimensions. Further live investigation is required.
- The Feature 6 ticket desk, persistent refunds and flagged-chat handover remain unimplemented; ticket/refund operations continue to fail safely.

## Latest follow-up
- Full offline regression: 168 passed. Tool calls now include customer ID, result and timing; errors use safe messages and Qdrant keys are redacted from logs.
- A supplied ticket desk is called with session-derived customer ID; invalid reasons and other customers' orders are rejected. Real persistent desk remains a Feature 6 dependency.
- Live card question with real embeddings and local Qdrant through the API still produced an unavailable response. A direct embedding query succeeded; an earlier API attempt observed a Gemini embeddings 500 INTERNAL. The live result is not a pass.
- The no-tool fallback avoids ungrounded direct replies, but answers after unrelated tools may still be ungrounded. Full policy grounding remains open.

## Current verification
- Full offline suite: 173 passed.
- The live card search issue was caused by LangChain TextAccessor (a str subclass): Gemini SDK serialized it as empty content. Converting customer text to a plain str fixed it. A full real Gemini + local Qdrant FastAPI login/chat returned HTTP 200, a correct card-payment reply and sources.
- Tests now prevent invented order details after an order-not-found result, invented tickets or refunds after refusal, and fabricated success after a tool error.
- Remaining: persistent ticket desk, flagged-chat handover and refund processing are Feature 6 dependencies; policy claims after unrelated successful tools still need stronger grounding. Do not mark this spec done or merge until resolved.

## Grounding follow-up
- Full offline suite: 179 passed. Replies now use selected fields from tool results or a retrieved help excerpt rather than unverified model claims. Failed tools and refused operations remain safe.
- Known instruction-bearing help lines are removed before entering model context and customer output. Corrected replies replace the model draft in conversation history. This filter is not a proof against every possible injection.
- Live Gemini + local Qdrant + API: English card policy returned the correct source excerpt; C-105 order lookup returned QB-1005 out for delivery.
- Live Roman Urdu `Kya card se payment kar sakte hain?` returned not found: correct page score 0.671 is below local cutoff 0.7. The unrelated Lahore query scored 0.679, so lowering the threshold alone would also admit it. Evaluate retrieval and multilingual behavior in E1/E2. Extractive answers preserve source language and may not match the customer's language.
- Remaining: Feature 6 persistent desk, handover and refund operations; reliable multilingual answers and retrieval. Keep unchecked and draft.
