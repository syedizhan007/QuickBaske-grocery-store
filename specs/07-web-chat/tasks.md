# Tasks: Customer web chat

- Plan: specs/07-web-chat/plan.md

- [x] 1 (W1–W8): Adapt existing UI and implement login, chat, sources and ticket views. | Done when connected to FastAPI.
- [x] 2 (W1–W8): Browser checklist: login success/failure, chat/loading, sources, human ticket, staff reply, new chat, logout, phone viewport and secrets check. | Done when each is verified.
- [x] 3: Document startup and run build plus regression tests. | Done when all pass.

## Verification so far
- Production Next.js build succeeded using the locally installed Next binary.
- Phone-sized browser workflow with mocked API: login failure/success, chat, source, ticket, My tickets, handover, new chat and logout passed.
- Real browser + FastAPI + Gemini: C-105 logged in and saw QB-1005 out for delivery.
- Staff reply in browser with a real desk remains to be checked; final customer guardrails and live evals are Feature 8.

- Real mobile browser + FastAPI + Gemini: customer login, order lookup, human ticket, staff CLI reply and My tickets passed. No provider key names or key prefix found in app files.
