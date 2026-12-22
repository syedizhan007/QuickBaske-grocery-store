# Spec: Tickets, handover and staff desk

- Feature: 06 Tickets
- Status: Checked

## 1. Goal
Persist support tickets and simulated refunds, hand complex cases to staff, and pay only eligible small customer refunds.

## 2. User stories
- As Ayesha, I want an eligible Rs 520 milk refund without waiting for staff.
- As Sana, I want my Rs 6,500 kettle case reviewed by staff and tracked after restart.

## 3. Rules
- X2/T8: Eligible customer refunds up to Rs 1,000 are recorded immediately; larger ones require a staff ticket. The staff copilot retains its own approval.
- X3/T1: SQLite persists tickets and refunds, including duplicate-refund prevention across restarts.
- X4/T6: Every new ticket is triaged; failure falls back to safe defaults; safety and legal priorities cannot be downgraded.
- T2: Ticket records include customer, optional order, category, priority, status, reason, redacted summaries, timestamps, staff reply, internal note and optional refund details.
- T3: Enforce the documented status transitions, with closed final.
- T4/T5: Detect safety, legal and human requests in that priority order, with all documented phrases and whitespace/case handling.
- T7: At most one unresolved ticket per customer/order or per customer/reason without order; repeated handover appends a note.
- T9: Ticket creation tells the customer number, status and 24-hour response target.
- T10: Customer tickets include only their own permitted fields, no internal notes.
- T11: Staff can list urgent-first, inspect, reply, transition, approve and reject with reason. Approval rechecks eligibility.
- T12: Emit ticket_created, ticket_updated, escalated, refund_paid and refund_ticket events without secrets or unmasked personal data.
- T13: No customer API or customer tool can approve refunds or alter ticket statuses.

## 4. Acceptance criteria
- T1/X3-a: Given a file database, when T-0001 and RF-0001 are created and objects restart, both remain and a duplicate refund is refused.
- T2-a: Given C-101, QB-1001 and a phone in chat summary, when a ticket is created, then every field exists and personal data is masked.
- T3-a: Given an open ticket, open to in_progress succeeds, in_progress to open fails, and closed cannot transition.
- T4/T5-a: Given "kettle gave a shock and smoke", "lawyer", and "AGENT   SE BAAT", detection returns safety, legal, and asked_for_human respectively.
- T6-a: Given safety and model triage normal priority, new ticket is urgent; given model failure, defaults remain and ticket is not lost.
- T7-a: Given C-103 asks twice about QB-1003, both requests return the same ticket; another customer has a separate ticket.
- T8-a: Given C-101 QB-1001 F-102 expired on 2026-12-21, request returns a paid Rs 520 refund once.
- T8-b: Given an eligible refund of Rs 999, Rs 1,000, or Rs 1,001, only the first two are paid without staff.
- T8-c: Given C-103 QB-1003 E-401 and eligible reason, a refund over Rs 1,000 creates a high ticket without paying.
- T9-a: Given T-0001 is created, customer receives ID, open status and 24-hour response wording.
- T10/T13-a: Given C-101 and C-103 have separate tickets, each sees only own public fields and no customer route can approve or change statuses.
- T11-a: Given a pending large refund, staff approval rechecks rules, pays once if eligible, resolves ticket; rejection requires a reason and never pays.
- T12-a: Given ticket/refund actions, logs contain the required events, customer ID, and redacted personal data.

## 5. Edge cases
- Missing/invalid order or refund line creates no payment.
- Repeated and concurrent attempts for the same item create at most one payment.
- SQLite restarts and concurrent staff approval cannot bypass the duplicate check.
- Feature 1-3 tests and staff approval behavior stay unchanged without db_path.

## 6. Not included
- Real payment processing, customer staff privileges or customer web page.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Who approves over Rs 1,000? | Staff through the terminal, after eligibility is rechecked. |

## 8. Change log
- v1: initial specification.
