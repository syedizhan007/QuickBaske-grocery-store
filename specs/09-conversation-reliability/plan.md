# Plan: Phase 2 conversation reliability

1. Add a dialogue regression test covering the user's exact examples and close variants. Run it red.
2. Route only clear, low-risk intents before the model: unsupported order placement, ticket clarification, vague product tracking, and ordering instructions. Keep the eight agent tools and authenticated customer scope intact.
3. Retrieve ordering instructions through the help search; use the correct section and source. If search is unavailable or no relevant section passes, apologize and offer a ticket.
4. Run focused and full offline tests, existing Phase 2 evals where practical, then test the deployed backend with the same questions.

## Files
- `copilot/api.py`: dialogue routing and response composition.
- `copilot/customer_agent.py`: grounding and no-tool fallback if needed.
- `tests/test_api.py`, `tests/test_customer_agent.py`: acceptance and regressions.
- `evals/`: record coverage and results if evals are run.
