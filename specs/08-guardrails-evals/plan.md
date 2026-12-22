# Plan: Customer guardrails and evals

- Spec: specs/08-guardrails-evals/spec.md

## 1. Approach
Implement thread-safe in-memory login and chat windows in FastAPI. Keep existing customer middleware and tool ownership. Evaluate real Gemini and local Qdrant with isolated sample stores, and record scores and errors honestly.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| copilot/api.py | Changed | Login lock and per-customer chat limit |
| copilot/customer_agent.py | Changed if needed | Output and secret protection |
| tests/test_phase2_guardrails.py | New | Offline boundary and isolation tests |
| evals/run_phase2.py | New | E1–E3 runner |
| evals/results_phase2.md | New | Scores and replies |

## 3. Data
Per-customer timestamp deques, ten-minute rolling windows and lock expirations in app memory.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| create_app | injected dependencies and limits | FastAPI app | G15, G16 |
| evals.run_phase2 | supplied cases and real services | report | E1–E3 |

## 5. Screens
A polite rate-limit message is shown by the existing UI.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| test_G15_limit | G15-a | tests/test_phase2_guardrails.py |
| test_G16_lock | G16-a | tests/test_phase2_guardrails.py |
| test_G13_G14_G17_G18 | G13, G14, G17, G18 | tests/test_phase2_guardrails.py |
| evaluation tests | E1–E3 | evals/results_phase2.md |

## 7. Risks
In-memory limits and sessions reset on restart and are not shared across workers; production needs shared state. Free-tier requests may limit live evals.
