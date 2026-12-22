# Plan: Customer agent and backend

- Spec: specs/05-customer-agent/spec.md

## 1. Approach
Use context-scoped LangChain tools and a customer/chat-specific checkpointer thread. FastAPI owns opaque sessions, CORS and endpoints; dependencies are injectable for offline tests. Integrate existing guardrails and keep unavailable Feature 6 writes safe.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| copilot/customer_agent.py | New | Customer data, scoped tools, agent, chat result |
| copilot/api.py | New | Sessions, API routes and CORS |
| tests/test_customer_agent.py | New | Agent and ownership tests |
| tests/test_api.py | New | Offline TestClient endpoint checks |

## 3. Data
Customer ID, name, phone and order IDs come from supplied fixtures. Session token maps to customer ID in app memory. Chat result has reply, sources and ticket.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| load_customers, check_login | path, credentials | customers, bool | A1 |
| build_customer_agent | model, store, desk, search, customers | graph | A3–A7 |
| chat_once | agent, customer ID, chat ID, message | reply, sources, ticket | A6, A9 |
| create_app | optional injected dependencies | FastAPI | A1–A3, A8–A12 |

## 5. Screens
FastAPI /docs supports manual endpoint checks. Customer frontend is Feature 7.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| test_A1_login | A1-a | tests/test_api.py |
| test_A2_token | A2-a | tests/test_api.py |
| test_A3_A7_ownership | A3-a, A7-a | tests/test_customer_agent.py |
| test_A4_tool_names | A4-a | tests/test_customer_agent.py |
| test_A5_sources | A5-a | tests/test_customer_agent.py |
| test_A6_isolation | A6-a | tests/test_customer_agent.py |
| test_A8_A9_chat | A8-a, A9-a | tests/test_api.py |
| test_A10_cors | A10-a | tests/test_api.py |
| test_A11_error | A11-a | tests/test_api.py |
| test_A12_logs | A12-a | tests/test_api.py |

## 7. Risks
- A model may try to invent policy answers or cross customer boundaries; enforce ownership in tools and verify source use.
- Ticket/refund writes depend on Feature 6; do not perform or claim them before it exists.
