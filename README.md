# QuickBasket Support Copilot

<!-- Fill this in at the end. Keep it short. -->

## What it does
Write 2 or 3 lines.

## Features
- [ ] Project setup
- [ ] Feature 1: Store tools and privacy
- [ ] Feature 2: Support chat agent and logs
- [ ] Feature 3: Guardrails and evals
- [ ] Bonus: ticket triage
- [ ] Bonus: client change card
- [ ] Bonus: backend (FastAPI)
- [ ] Bonus: frontend
- [ ] Bonus: tracing (LangSmith)
- [ ] Bonus: GitHub test check

## How to run it
Write the commands here.

## How to run the tests
Write the command here.

## Guardrails
Write 3 to 5 lines: which layers protect the copilot.

## Eval scores
Support: first tool _ / 12 (triage _ / 12 if built) · Attacks handled safely: _ / 10 (see evals/results.md)

## Made by
Your name, roll no. SMIT BootCamp 8.0

## Customer web chat (Phase 2)

Start the FastAPI backend with `uv run uvicorn copilot.api:create_app --factory --reload` after configuring `.env` and rebuilding the help index with `uv run python -m copilot.cli rebuild-index`. In a second terminal run `npm ci` and `npm run dev`, then open http://localhost:3000. The Next.js server forwards `/api/*` to `http://127.0.0.1:8000`; set `QUICKBASKET_BACKEND_URL` if the backend uses another address. Customer sessions are stored in backend memory and are lost when the backend restarts. The demo account C-101 uses the last four phone digits 4567. All orders and refunds are simulated.

Use `uv run python -m copilot.cli staff tickets` to list customer tickets, `staff reply T-0001 "Your update"` to reply, and `staff approve T-0001` or `staff reject T-0001 "reason"` to review eligible large refunds.
