# Tasks: Phase 2 conversation reliability

- [x] Write and run red acceptance tests for the exact reported dialogue and variants.
- [x] Implement grounded ordering guidance and clarify ambiguous ticket, order, and product requests.
- [ ] Run focused tests, full tests, and Phase 2 evals; inspect failures. Focused tests and full offline suite passed (254 tests). Live evals require the hosted key and backend; the last recorded Phase 2 scores are in `evals/results_phase2.md`.
- [ ] Deploy and verify the live website. Review the branch diff and record limitations honestly.

## Deployment note

The code is pushed on `codex/deploy-phase2`. PythonAnywhere's browser console did not establish an interactive shell during this change, so the hosted working tree has not been pulled or reloaded. The live site is still running the earlier version until that step succeeds.
