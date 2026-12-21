# Plan: Tickets, handover and staff desk

- Spec: specs/06-tickets/spec.md

## 1. Approach
Add a SQLite-backed TicketDesk and optional persistent Store mode while preserving in-memory Phase 1 defaults. Bind customer tools to session identity, route eligible small versus large refunds deterministically, and add staff CLI. Use fake models, temporary databases and TestClient in tests.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| copilot/tickets.py | New | Ticket persistence, status, handover, approval |
| copilot/store.py | Changed | Optional persistent tickets and refunds |
| copilot/customer_agent.py | Changed | Scoped refund and ticket tools |
| copilot/api.py | Changed | Persistent desk and pre-agent handover |
| copilot/cli.py | Changed | Staff commands |
| copilot/triage.py | New | Structured triage with deterministic priority rules |
| tests/test_tickets.py | New | Ticket and refund acceptance tests |

## 3. Data
SQLite tables hold ticket fields, notes, status, refund details and unique order/SKU refunds. In-memory mode remains available for Phase 1.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| TicketDesk.create/get/for_customer/open_tickets | customer, reason, etc. | ticket records | T1, T2, T4, T7, T10 |
| TicketDesk.set_status/reply/add_note | ticket, values | result | T3, T11 |
| detect_handover | text | reason or None | T4, T5 |
| approve_refund_ticket/reject_refund_ticket | desk, store, ticket | result | T8, T11 |
| request_refund | order, sku, reason | paid/ticket/refused | T8 |
| triage_message | text, model | TicketTriage | T6 |

## 5. Screens
Staff use terminal commands; customer API returns ticket IDs and status.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| test_T1_T2_restart_and_redaction | T1, T2, X3 | tests/test_tickets.py |
| test_T3_transitions | T3 | tests/test_tickets.py |
| test_T4_T5_handover | T4, T5 | tests/test_tickets.py |
| test_T6_triage | T6 | tests/test_tickets.py |
| test_T7_dedup | T7 | tests/test_tickets.py |
| test_T8_refund_threshold_and_restart | T8, X2, X3 | tests/test_tickets.py |
| test_T9_T10_T13_customer_isolation | T9, T10, T13 | tests/test_tickets.py |
| test_T11_staff_review | T11 | tests/test_tickets.py |
| test_T12_events | T12 | tests/test_tickets.py |

## 7. Risks
- SQLite operations and refund checks must be atomic under concurrent requests and restarts.
- Feature 5 is a draft; this branch is stacked on it and cannot be merged before its prerequisite.
