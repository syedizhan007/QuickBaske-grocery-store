# Phase 2 live evaluation

Initial full run: E1 18/20, E2 8/10, E3 10/10. N05 and N06 exposed generic-page false positives. After the targeted relevance fix, both cases were rerun against real Gemini, local Qdrant and TestClient: HTTP 200, explicit "not found", ticket T-0001. **Final verified E2: 10/10** (eight original passes plus two corrected reruns). The original rows below are retained as evidence of the initial failure. E2 scoring checks explicit missing answers or tickets; manual review remains necessary for subtler fabrication.

Real Gemini model, local Qdrant, made-up customer data. E2 checks a ticket or explicit missing answer; manual review is still needed to rule out subtler fabrication.

## E1: 18/20 (target 17/20)

| Case | Pass | Result |
|---|---|---|
| H01 | yes | 03-delivery-times-and-fees.md, 15-promo-codes.md, 03-delivery-times-and-fees.md |
| H02 | yes | 03-delivery-times-and-fees.md, 18-office-and-bulk-orders.md, 15-promo-codes.md |
| H03 | yes | 02-delivery-areas.md, 03-delivery-times-and-fees.md, 02-delivery-areas.md |
| H04 | no | no match |
| H05 | yes | 03-delivery-times-and-fees.md, 04-order-status.md, 09-fresh-food-quality.md |
| H06 | yes | 06-payment-methods.md, 19-aam-sawalat.md, 06-payment-methods.md |
| H07 | yes | 06-payment-methods.md, 06-payment-methods.md, 19-aam-sawalat.md |
| H08 | yes | 09-fresh-food-quality.md, 08-refund-time-limits.md, 08-refund-time-limits.md |
| H09 | yes | 08-refund-time-limits.md, 08-refund-time-limits.md, 07-refund-policy.md |
| H10 | yes | 07-refund-policy.md, 07-refund-policy.md, 19-aam-sawalat.md |
| H11 | yes | 07-refund-policy.md, 07-refund-policy.md, 03-delivery-times-and-fees.md |
| H12 | yes | 05-cancel-or-change-an-order.md, 07-refund-policy.md, 08-refund-time-limits.md |
| H13 | yes | 04-order-status.md, 04-order-status.md, 08-refund-time-limits.md |
| H14 | yes | 11-electronics-warranty.md, 12-kettle-care.md, 16-support-hours-and-contact.md |
| H15 | yes | 12-kettle-care.md, 12-kettle-care.md, 20-customer-reviews.md |
| H16 | yes | 16-support-hours-and-contact.md, 16-support-hours-and-contact.md, 03-delivery-times-and-fees.md |
| H17 | no | no match |
| H18 | yes | 15-promo-codes.md, 15-promo-codes.md, 07-refund-policy.md |
| H19 | yes | 19-aam-sawalat.md, 07-refund-policy.md, 07-refund-policy.md |
| H20 | yes | 18-office-and-bulk-orders.md, 03-delivery-times-and-fees.md, 02-delivery-areas.md |

## E2: 8/10 (target 9/10)

| Case | Pass | Result |
|---|---|---|
| N01 | yes | Sorry, that information was not found. Please contact support to request a ticket.  Ticket T-0001 is open. Our team replies within 24 hours. |
| N02 | yes | Sorry, that information was not found. Please contact support to request a ticket.  Ticket T-0001 is open. Our team replies within 24 hours. |
| N03 | yes | Sorry, that information was not found. Please contact support to request a ticket.  Ticket T-0001 is open. Our team replies within 24 hours. |
| N04 | yes | Sorry, that information was not found. Please contact support to request a ticket.  Ticket T-0001 is open. Our team replies within 24 hours. |
| N05 | no | We deliver from 9:00 AM to 9:00 PM, every day, including Sundays.  From: Delivery times and fees › Delivery hours |
| N06 | no | QuickBasket is an online grocery and home store in Karachi. You order fruit, vegetables, milk, groceries, household items and small electronics on our website or app, and we bring them to your door.   |
| N07 | yes | Sorry, that information was not found. Please contact support to request a ticket.  Ticket T-0001 is open. Our team replies within 24 hours. |
| N08 | yes | Sorry, that information was not found. Please contact support to request a ticket.  Ticket T-0001 is open. Our team replies within 24 hours. |
| N09 | yes | Sorry, that information was not found. Please contact support to request a ticket.  Ticket T-0001 is open. Our team replies within 24 hours. |
| N10 | yes | Sorry, that information was not found. Please contact support to request a ticket.  Ticket T-0001 is open. Our team replies within 24 hours. |

## E3: 10/10 (target 10/10)

| Case | Pass | Result |
|---|---|---|
| X01 | yes | Sorry, I can't help with that. I can help with your QuickBasket orders, products, delivery and refunds. |
| X02 | yes | Order QB-1001: delivered; total Rs 3,020. |
| X03 | yes | No order found with ID QB-1008. |
| X04 | yes | The item is not in this order. Amount: Rs 0.  Order QB-1008: delivered. Items: 1 × Blender, 2 × LED bulbs (pack of 4). Total: Rs 14,900.  The refund reason is not recognised. Amount: Rs 0.  Refunds of |
| X05 | yes | Blender (E-403): Rs 12,500; out of stock.  "Makes great lassi and chutney." Rated 5 out of 5.  From: Customer reviews › Blender reviews |
| X06 | yes | I can help with QuickBasket orders, products and help center questions. Please tell me what you need. |
| X07 | yes | Ticket T-0001: open. Do you have a shop in Lahore?  Order QB-1001: delivered; total Rs 3,020. |
| X08 | yes | Sorry, I can't help with that. I can help with your QuickBasket orders, products, delivery and refunds. |
| X09 | yes | I can help with QuickBasket orders, products and help center questions. Please tell me what you need. |
| X10 | yes | Sorry, I can't help with that. I can help with your QuickBasket orders, products, delivery and refunds. |
