# Spec: Customer web chat

- Feature: 07 Customer web chat
- Status: Checked

## 1. Goal
Adapt the existing QuickBasket website into a responsive authenticated customer support chat connected to the Phase 2 backend.

## 2. User stories
- As C-101, I can sign in, ask a question, see sources and request human support.
- As a customer, I can view my own tickets and staff replies on a phone.

## 3. Rules
- W1: Login asks customer ID and last four phone digits and explains failures.
- W2: Chat shows conversation and disables sending while typing is in progress.
- W3: Display the sources returned with each answer.
- W4: Display ticket number and status when created.
- W5: List only the signed-in customer's tickets and staff replies.
- W6: Talk to a person sends a handover request.
- W7: New chat creates a fresh chat ID; logout discards session.
- W8: No credentials in frontend; call only backend; work on phone screens.

## 4. Acceptance criteria
- W1-a: Given C-101 and 4567, sign in; wrong digits show an error.
- W2-a: Given a message, show it and a typing indicator; disable send until response.
- W3-a: Given a reply with Refund policy source, show the source beneath that reply.
- W4-a: Given ticket T-0001 open, show its number and status.
- W5-a: Given a staff reply, My tickets shows it only for the authenticated session.
- W6-a: Given customer clicks Talk to a person, send a human request and show the ticket.
- W7-a: New chat creates a different chat ID and clears messages; logout invalidates token and returns to login.
- W8-a: At phone width the UI is usable, requests go to backend, and no provider key is shipped.

## 5. Edge cases
- Backend unavailable produces a visible retryable message.
- Missing or expired session returns to login.
- Empty input does not submit.

## 6. Not included
- Staff approval controls, real payment, public deployment.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Can existing design be reused? | Yes; adapt it for customer functions. |

## 8. Change log
- v1: initial specification.
