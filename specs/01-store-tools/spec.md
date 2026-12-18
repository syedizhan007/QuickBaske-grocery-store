# Spec: Store tools and privacy

- Feature: 01 Store tools and privacy
- Status: Checked

## 1. Goal

Give QuickBasket staff reliable order, product, refund and ticket information. Apply the same refund rules every time and hide personal information before staff or the assistant see returned delivery notes.

## 2. User stories

- As a support staff member, I want to look up an order regardless of how the customer typed its ID, so I can answer using the recorded data.
- As a customer, I want private information in my order and delivery note hidden when support reads them.
- As a support staff member, I want to search the catalog and see price and stock so I can answer product questions.
- As a support staff member, I want item-level refund checks and records so the right amount is issued once.
- As a support staff member, I want tickets with priority and an optional order link so problems can be handed to staff.

## 3. Rules

| ID | Rule |
|---|---|
| R1 | Accept the documented variants of QB and four digits. Return the canonical uppercase ID with a dash. Reject text that is not an ID. |
| R2 | An order lookup shows the recorded customer and order details, item details, delivery fee and total. An unknown order produces no result. |
| R3 | Show only the first four and last two digits in the order phone field. |
| R4 | Redact personal data from every visible delivery note. |
| R5 | Replace Pakistani mobile numbers, formatted CNICs, emails and 16-digit card numbers with `[PHONE]`, `[CNIC]`, `[EMAIL]` and `[CARD]`. Accept the documented phone and card separators. Preserve other text exactly. |
| R6 | Search by partial name or SKU, ignoring case. Return up to five matches with price and stock. An empty search produces no matches. |
| R7 | Refund eligibility requires a delivered order. |
| R8 | The SKU must be on that order. Compare SKUs without case sensitivity. |
| R9 | Accept only the six reasons in the table, allowing case, spaces and dashes to vary. |
| R10 | Check whether the reason is allowed for the item's category. |
| R11 | Delivery day is day 0. Fresh items are eligible through day 1 inclusive, and all other categories through day 7 inclusive. |
| R12 | The amount is the paid unit price multiplied by the line quantity. Exclude delivery fees. |
| R13 | A line is refundable only once. |
| R14 | Recheck every eligibility rule when issuing. Successful issues get sequential IDs starting at `RF-0001`. Refusals leave existing records and the next ID intact. |
| R15 | A ticket needs a 1–200 character summary, category and priority. An order link is optional and must refer to an existing order if provided. |
| R16 | Allowed categories are `order_status`, `refund`, `delivery_problem`, `product_question`, `complaint` and `other`. Allowed priorities are `low`, `normal`, `high` and `urgent`. |
| R17 | Ticket IDs start at `T-0001` and advance sequentially. |
| R18 | Each store starts with its own empty tickets and refunds. |

| Reason | Fresh | Grocery | Household | Electronics |
|---|---|---|---|---|
| `damaged`, `wrong_item`, `missing` | Yes | Yes | Yes | Yes |
| `expired` | Yes | Yes | No | No |
| `not_working` | No | No | No | Yes |
| `changed_mind` | No | Yes | Yes | No |

## 4. Acceptance criteria

- **R1-a** Given a customer enters `qb1001`, `QB 1001`, or `#qb-1001`, when the ID is read, then each becomes `QB-1001`.
- **R1-b** Given `QB-100`, `QB-10010`, and `order QB-1001`, when each is supplied as an ID, then no ID is returned.
- **R2-a** Given `QB-1001`, when staff look it up, then the result contains its ID, name, masked phone, area, note, status, placed and delivered dates, lines, fee and total. It is delivered, the fee is Rs 150, the total is Rs 3,020, and the fresh milk line `F-102` shows 2 units at Rs 260 and a line total of Rs 520.
- **R2-b** Given the valid but absent `QB-9999`, when staff look it up, then no order is returned.
- **R3-a** Given `QB-1001`, when the order is shown, then its phone is `0300-*****67`.
- **R4-a** Given `QB-1018` and `QB-1025`, when staff look them up, then the note displays `[PHONE]` or `[EMAIL]` respectively, with surrounding words unchanged.
- **R5-a** Given four synthetic Pakistani mobile examples in the documented local and +92 formats with the allowed separators, when redacted, then each number becomes `[PHONE]`.
- **R5-b** Given synthetic CNIC, email and 16-digit card examples, including grouped card digits, when redacted, then they become `[CNIC]`, `[EMAIL]` and `[CARD]` respectively.
- **R5-c** Given text containing `QB-1001`, `Rs 3,020` and ordinary words, when redacted, then the text is unchanged.
- **R6-a** Given queries `bAsMaTi` and `f-104`, when products are searched, then the results include `G-201` at Rs 2,350 in stock and `F-104` at Rs 160 out of stock respectively, with name, SKU and category.
- **R6-b** Given category SKU prefixes `H-`, `E-`, `G-` with 3, 5 and 6 catalog matches respectively, when searched, then 3, 5 and 5 matching products are returned without duplicates.
- **R6-c** Given an empty query, when searched, then no products are returned.
- **R7-a** Given `QB-1001` delivered with damaged `F-102`, and `QB-1005` out for delivery with damaged `F-101`, when eligibility is checked on the store date, then the former is eligible and the latter has amount zero and no refund record.
- **R8-a** Given delivered `QB-1001`, when staff check damaged `f-102` and `E-401` separately, then the lowercase SKU matches and the absent SKU is refused with amount zero.
- **R9-a** Given `QB-1001` / `F-102`, when staff check `Wrong item`, `WRONG-ITEM` and `wrong_item`, then all three are eligible with the same amount, while `lost` is refused with amount zero.
- **R10-a** Given delivered in-window lines `QB-1001` / `F-102` and `G-201`, `QB-1014` / `H-302`, and `QB-1008` / `E-403`, when each of the six reasons is checked against each line, then each of the 24 outcomes matches the table above. Every refused case gives amount zero.
- **R11-a** Given `QB-1001` / `F-102` delivered on December 20, 2026, when damaged milk is checked with the store date set to December 20, 21 or 22, then days 0 and 1 are eligible and day 2 is refused with amount zero.
- **R11-b** Given `QB-1003` / `E-401` delivered on December 14, 2026, when the damaged kettle is checked with the store date set to December 20, 21 or 22, then days 6 and 7 are eligible and day 8 is refused with amount zero.
- **R12-a** Given `QB-1001` / `F-102` and its Rs 150 delivery fee, when the damaged milk is checked and issued, then each operation reports Rs 520, the amount for the two paid units.
- **R13-a** Given `QB-1001` / `F-102` has been refunded, when the same line is checked or issued again using lowercase SKU and another allowed reason, then both requests are refused, amount is zero on the check, and the refund list still has one record.
- **R14-a** Given a fresh store and an independently checked eligible `QB-1001` / `F-102`, when staff attempt to issue an invalid refund for `QB-1004` / `H-301` first, then issue valid refunds for `QB-1001` / `F-102` and `QB-1003` / `E-401`, then the refused request leaves the refund list empty and successful IDs are `RF-0001` and `RF-0002`.
- **R14-b** Given a non-delivered order, absent SKU, unknown reason, disallowed category/reason pair, expired deadline, or already-refunded line, when staff attempt to issue directly, then each request is refused and adds no record.
- **R15-a** Given ticket summaries of 0, 1, 199, 200 and 201 characters for `QB-1001`, when submitted to separate empty stores, then lengths 1, 199 and 200 succeed and lengths 0 and 201 are refused without a new record.
- **R15-b** Given a valid ticket with no ID, `qb1001`, or `QB-9999`, when submitted, then the first two succeed with no linked ID and with `QB-1001` respectively, and the unknown ID is refused without adding a ticket.
- **R16-a** Given a valid summary for `QB-1001`, when tested with each allowed category and priority and with an unknown value in either field, then allowed values succeed and unknown values are refused without adding a record.
- **R17-a** Given an empty store, when two valid tickets are created for `QB-1001` then `QB-1005`, then their returned and listed IDs are `T-0001` and `T-0002`.
- **R18-a** Given two new stores with the same source data, when one records a ticket for `QB-1001` and refunds `F-102`, then the second still starts empty, can refund the same line, and gives its first ticket and refund IDs `T-0001` and `RF-0001`.

## 5. Edge cases

- An order ID embedded in prose is refused by direct ID lookup (R1-b).
- A valid-looking unknown order yields no order or ticket link (R2-b, R15-b).
- A six-match SKU search returns five matches (R6-b).
- A second refund with different capitalization or a different allowed reason leaves the original refund intact (R13-a).
- A refused refund followed by a valid one leaves the first successful ID available (R14-a).
- The day before, the day of and the day after each refund deadline have separate checks (R11-a, R11-b).

## 6. Not included

- Chat and agent tool wiring, message logging, safety checks on chat input and output, and staff approval workflow.
- Real payments, support channel integrations and persistence after the program exits.

## 7. Questions and client answers

| Question | Client's answer |
|---|---|
| Which date is “today” for the store? | December 21, 2026, per the client brief. |
| Is the refund deadline inclusive? | Yes. R11 counts delivery as day 0. Fresh day 1 and other day 7 still qualify. |
| Is the delivery fee included? | No. R12 uses the amount paid for the item line only. |
| Can a delivered order's note contain private data? | Yes. R4 and R5 require it to be redacted before display. |

## 8. Change log

- v1 (2026-12-18) First version, checked against R1–R18 and the supplied data.
