# Spec: Customer agent and backend

- Feature: 05 Customer agent and backend
- Status: Checked

## 1. Goal
Provide authenticated customers a support agent that sees only their own data and answers policy questions from the indexed help center.

## 2. User stories
- As Hina, I can log in and see only my own order and chat history.
- As a customer, I can ask a policy question and see the source of the answer.

## 3. Rules
- A1: Login uses customer ID and last four phone digits; all wrong credentials get the same response.
- A2: Successful login issues an unguessable session token; protected endpoints require it.
- A3: Customer identity is derived only from the session, not chat or model arguments.
- A4: Provide exactly search_help, get_my_orders, get_order, find_products, check_refund, request_refund, create_ticket and check_my_tickets.
- A5: Help answers use search results and cite sources, no-result answers do not guess; use tools for orders and speak the customer language.
- A6: Conversation memory is isolated by customer and chat ID.
- A7: Another customer's order and an unknown order produce the same response.
- A8: Expose login, logout, chat, tickets and health endpoints.
- A9: Chat returns reply, sources and any ticket number and status.
- A10: Invalid tokens receive 401 and browser CORS permits only configured origin.
- A11: Tool or search errors receive an apology and ticket offer, without a server crash.
- A12: Customer activity logs include customer ID, mask personal data and never include tokens.

## 4. Acceptance criteria
- A1-a: Given C-105 and 9011, login succeeds; wrong ID and wrong digits return the same 401 message.
- A2-a: Given a valid login, token authorizes requests; missing, invalid or logged out token receives 401.
- A3-a: Given session C-105, a message claiming C-103 cannot access QB-1003.
- A4-a: The model receives exactly the eight named tools; customer IDs are never tool inputs.
- A5-a: Given a help search result for delivery fee, reply and source reflect the search; an unsuccessful search is not invented.
- A6-a: Given two customers using chat-1, their model histories remain separate; a new chat has no previous context.
- A7-a: Given C-105, looking up QB-1003 and QB-9999 yields the same not-found form for each ID.
- A8-a: Health, login, logout, chat and tickets implement the documented endpoint shapes.
- A9-a: Given a search or ticket tool result, chat response exposes only sources and ticket from this turn.
- A10-a: Missing/bad bearer tokens are refused, permitted CORS origin works, other origins are not authorized.
- A11-a: Given failing search or model, chat responds with a safe apology and offer of a ticket, not HTTP 500.
- A12-a: Given a customer chat or login, customer log lines have customer ID and never contain the session token or phone digits.

## 5. Edge cases
- Unknown customer ID and unknown order reveal no existence information.
- Empty, invalid, or reused logged-out token is rejected.
- Feature 6 implements persistent ticketing and refund processing; pending that work these operations fail safely and never claim payment or ticket creation.

## 6. Not included
- Feature 6 persistence, customer refund processing, ticket desk and handover; Feature 8 new rate and login limits.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Where does customer identity come from? | Authenticated session only. |

## 8. Change log
- v1: initial specification.
