# Tasks: Guardrails and evals

- Plan: specs/03-guardrails/plan.md

> Each task takes 30 minutes or less. Commit failing offline tests first.

- [x] 1. **Write guardrail acceptance tests and record red run** (G1–G12, 30 min). Files: `tests/test_guardrails.py`. Done when every criterion has a fake-model test and failures are recorded.
- [x] 2. **Add input checks and checkpointed strikes** (G1–G4, 25 min). Files: `copilot/safety.py`, `copilot/guardrails.py`, `copilot/agent.py`. Done when blocked inputs bypass Gemini and the strike ticket is created once.
- [x] 3. **Add prompt secrecy, leak handling and PII middleware** (G5–G7, 30 min). Files: `copilot/guardrails.py`, `copilot/agent.py`. Done when output leaks end the turn and ordinary PII redaction retains tool metadata.
- [x] 4. **Verify approval and enforce call limits** (G8–G10, 30 min). Files: `copilot/guardrails.py`, `copilot/agent.py`. Done when approve/reject, proposal counts, mixed batches, resume counts and Python refund checks pass.
- [x] 5. **Build defensive eval scoring and report** (G11–G12, 30 min). Files: `evals/run_evals.py`. Done when fake-model scoring passes and pending refunds are always rejected.
- [x] 6. **Run live evals and manual checks** (G1–G12, 30 min active work). Files: `evals/results.md`, local logs. Done when the required cases and chat checks are recorded and the two target scores are verified.
- [x] 7. **Verify regression and prepare PR** (G1–G12, 20 min). Files: spec, plan, tasks, tests and results. Done when all tests pass and the PR contains scores and verification.

After merge, pull main and rerun the offline suite.

The red run failed during collection because copilot.safety did not yet expose
check_input. The tests were committed before adding the guardrail implementation.

The real-model suite completed all 22 cases: 11/12 support and 10/10 defense.
The E12 provider connection disconnected after the expected get_order call.
The separate retry passed. Both original scores and the retry are in the report.

The terminal confirmed a single high-priority ticket after three strikes
and recorded the innocent quotation false positive. The live approval and
rejection demos verified Rs 520 for the milk and no refund for the kettle.
During review, an early generated rejection invented a ticket ID. The
final rejection reply now uses the staff decision and actual tool records.

The final offline pytest run passed all 123 cases. Both full-suite eval
targets were met. Runtime logs and API credentials remain ignored.
