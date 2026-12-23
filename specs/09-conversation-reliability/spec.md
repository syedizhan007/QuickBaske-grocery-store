# Spec: Phase 2 conversation reliability

## Goal
Make the customer chat answer the user's actual request across Roman Urdu and English while preserving Phase 2 help, order, ticket, and privacy rules.

## Contract
- A5: Help answers must come from the relevant help section, include its source, and match the customer's language. The bot must not reuse an unrelated store introduction for ordering instructions.
- A6: Short follow-ups use the same chat's context; another chat or customer sees none of it.
- A3, A7, G14: Order and customer facts come only from the authenticated account's verified data.
- T4, T5: A vague mention of a ticket asks for clarification. A request for a person and the other specified handover reasons still create a ticket.
- Order creation and live product tracking are not supported by the assignment. Explain the boundary instead of claiming an action or showing an unrelated sample order.
- Vague product questions ask for a name or order ID. Mixed requests respond to every part.

## Acceptance examples
- `order kese kerna hai` and `bhai order kese kro mee` explain the three ordering steps from `About QuickBasket › How ordering works`, in Roman Urdu, with the source.
- `i buy ticket for you` asks whether a support ticket is meant and does not create one.
- `mere ko aj ticket or order kerna hai kerdo gy` explains that this chat can open a support ticket after the issue is supplied and cannot place a new order.
- `where is my prodect` asks for the product or order ID and does not substitute the demo order's status.
- Existing handover, refund, source, and privacy acceptance tests remain green.
