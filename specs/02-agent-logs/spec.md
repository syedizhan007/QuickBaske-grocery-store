# Spec: Support chat agent and logs

- Feature: 02 Support chat agent and logs
- Status: Checked

## 1. Goal

Let QuickBasket staff handle routine questions from a terminal and follow what happened in a chat afterward. Ground replies in store information, keep follow-ups in their own chat, and record events without exposing private data.

## 2. User stories

- As a support staff member, I want the assistant to look up orders and products so its replies reflect store records.
- As a customer, I want follow-ups answered in the same language, with context from my chat.
- As a staff reviewer, I want a readable record of tool activity, decisions and errors so I can follow a case without seeing private data.

## 3. Rules

| ID | Rule |
|---|---|
| R24 | Provide exactly five actions: look up an order, find products, check refund eligibility, record a staff-approved refund, and create a ticket. Use the store's existing rules. |
| R25 | Use the store policy, verify each order fact with an action, and check eligibility before promising a refund. Use the customer's English, Urdu or Roman Urdu. Keep replies about QuickBasket and create a ticket when needed. |
| R26 | Remember prior messages within a chat. A fresh chat starts without the earlier conversation. |
| R27 | Show tool progress in the terminal and show the completed reply after checking it. The staff commands new and exit start a fresh chat and close the session. |
| R28 | A tool exception yields an apology and an offer to create a ticket, and the chat can continue. |
| R29 | Read model choice and credentials from settings. |
| L1 | Append one JSON event per line to the chat log. |
| L2 | Record ISO time, level, event name and the chat ID when available. |
| L3 | Track incoming and outgoing messages, tool calls, decisions, input blocks, blocked replies, flagged chats and errors. The blocking events are emitted by Feature 3 protections. |
| L4 | Redact private data and API keys before writing logs. Message excerpts are capped at 500 characters. Blocked-input excerpts are capped at 200. |
| L5 | Record tool name, masked arguments, outcome and duration. |
| L6 | Record the staff refund decision and its reason. A proposed refund waits for the decision before executing. |
| L7 | Count incoming and outgoing messages, tool calls, tool errors, blocked events, approved and rejected refunds, and errors. |
| L8 | Staff can see the totals or a readable recent excerpt from the terminal. |

## 4. Acceptance criteria

- **R24-a** Given a store and a tool call for each of the five supported actions, when the agent handles each call, then the matching store method receives the documented arguments and the model receives a text result. An unknown order returns “not found”.
- **R25-a** Given a customer asks whether delivery is free, when the model receives the request, then the instructions include the supplied policy, the store date, tool-backed order facts, pre-refund checks, the supported languages, QuickBasket scope and ticket escalation.
- **R26-a** Given a customer first mentions qb1005, when a follow-up is sent to the same chat and then to a fresh chat, then only the shared chat receives the earlier message.
- **R27-a** Given a terminal session with an order question and a tool call, followed by new, a follow-up, and exit, when staff run chat, then progress precedes the completed reply, the follow-up starts without the first message, and exit ends the session.
- **R28-a** Given the product search raises an exception, when the agent tries that tool, then it receives an error response directing it to apologise and offer a ticket, returns a reply, and logs the failure.
- **R29-a** Given a supplied offline model and a staff log command, when the agent and the logs command run, then the agent uses the supplied model and the logs command starts without loading a model or key.
- **L1-a** Given a new log path and two events, when they are written, then the parent folder is created and the file has exactly two readable JSON lines in order.
- **L2-a** Given a warning in chat qb-demo, when logged, then it contains ISO time, WARNING level, event name and the thread identifier.
- **L3-a** Given the eight defined event types, when they are logged at their contract levels, then each event and level survives a read from disk.
- **L4-a** Given messages and nested data containing sample phone numbers, CNIC, email, card and an API-key value, when logged, then each is redacted before it reaches disk. Message excerpts are at most 500 characters and input-block excerpts are at most 200.
- **L5-a** Given a ticket tool call with a synthetic phone in its summary, when the agent runs the call, then its log has the tool name, masked arguments, success, elapsed milliseconds and chat ID, and the same turn logs input and final output.
- **L6-a** Given a valid simulated refund awaits staff review, when staff approve or reject it with a reason, then the decision is logged in that thread and only approval can create a refund. The resumed customer turn has one input event and one output event.
- **L7-a** Given a log with normal events, a failed tool, two kinds of block, approvals, a rejection and an error, when summarized, then the eight counters match and a missing file returns all zeros.
- **L8-a** Given a log with three events, when staff run logs and logs --last 2, then the CLI reports counts and shows two readable recent entries in chronological order.

## 5. Edge cases

- A valid-looking unknown order returns a readable result (R24-a).
- A new chat has no earlier message history, even while the same terminal session is open (R26-a).
- A tool exception records one failed tool call and an error (R28-a, L5-a).
- A missing log returns zero counters (L7-a).
- A rejected refund leaves store records unchanged (L6-a).

## 6. Not included

- Feature 3 input blocks, strike escalation, prompt-leak checks, full model input/output PII middleware, model and refund call limits, and evals.
- Ticket triage, a web frontend, a backend API and persistent conversation storage.

## 7. Questions and client answers

| Question | Answer from the supplied requirements |
|---|---|
| Does a new chat retain context? | R26 says each chat has its own history. Store tickets and refunds belong to the store instance under R18. |
| Should staff see partial reply tokens? | R27 and Technical Requirements section 7 require tool progress and a final reply after checks. |
| Should a refund action run before approval? | The R24 tool table requires staff approval for issue. L6 requires a decision and reason in the log. |
| What should the logs CLI show if nothing has been written? | The contract defines an all-zero summary for a missing log. |

## 8. Change log

- v1 (2026-12-18) Checked against the Feature 2 section of the assignment, R24–R29, L1–L8, and Technical Requirements sections 4–8.
