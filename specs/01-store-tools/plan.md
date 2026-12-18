# Plan: Store tools and privacy

- Spec: specs/01-store-tools/spec.md
- Contract: TECH-REQUIREMENTS.md, section 4
- Business rules: CLIENT-BRIEF.md, Feature 1

## 1. Approach

Write the acceptance tests against the documented interfaces first and record the failing result. Load and index the supplied order and product fixtures once per store. Build the privacy helpers and order and catalog lookups, then implement refund validation and in-memory ticket and refund records. Run the tests as each implementation task lands.

## 2. Files

| File | New or existing | What it does |
|---|---|---|
| `copilot/store.py` | New | Order ID normalization, catalog and order lookups, refund validation and simulated issue, ticket creation and record listing. |
| `copilot/safety.py` | New | Free-text personal data masking for R4 and R5. |
| `tests/test_store.py` | New | Offline tests mapped to the acceptance criteria below. |
| `data/orders.json`, `data/products.json` | Existing fixtures | Read the supplied records without editing them. |
| `copilot/config.py` | Existing | Use `store_today()` when the caller does not pass a date. |

## 3. Data

- Use integer rupees for amounts. The order fixture contains item lines such as `{"sku":"F-102","qty":2,"price":260}`. The product supplies name and category. The order supplies the paid price, so the returned line total is Rs 520.
- Keep order and product indexes, ticket records and refund records on each `Store` instance. A refund record carries `refund_id`, `order_id`, `sku`, `reason` and `amount`. A ticket record carries `ticket_id`, `summary`, `category`, `priority` and `order_id`. Return copies so callers cannot alter stored records.
- Parse delivery date and the configured store date as calendar dates. A date supplied by a test or caller takes precedence over the config default.
- Apply a full-string match to the order ID. For PII, match whole sensitive spans and test against nearby IDs, prices and words so redaction keeps the surrounding text.

## 4. Functions

| Function | Input | Output | Rules |
|---|---|---|---|
| `normalize_order_id(text)` | An order ID string | Canonical ID string or `None` | R1 |
| `Store(data_dir="data", today=None)` | Fixture directory and optional ISO date | Store instance with empty ticket/refund records | R11, R18 |
| `store.get_order(order_id)` | ID in an accepted form | Dict with exactly `order_id`, `customer_name`, `phone`, `area`, `note`, `status`, `placed_on`, `delivered_on`, `items`, `delivery_fee`, `total`, or `None`. Item keys are `sku`, `name`, `category`, `qty`, `price`, `line_total`. | R1–R5 |
| `mask_pii(text)` | Free text | Text with matched sensitive spans replaced by the four R5 labels | R4–R5 |
| `store.find_products(query)` | Partial name or SKU | List of up to five dicts with `sku`, `name`, `category`, `price`, `in_stock` | R6 |
| `store.check_refund(order_id, sku, reason)` | Order ID, SKU, reason | `{"eligible": bool, "amount": int, "message": str}`. Amount is zero on refusal. | R7–R13 |
| `store.issue_refund(order_id, sku, reason)` | Order ID, SKU, reason | `{"ok": True, "refund_id": str, "amount": int}` or `{"ok": False, "error": str}` | R7–R14 |
| `store.create_ticket(summary, category, priority, order_id=None)` | Summary, category, priority, optional order ID | `{"ok": True, "ticket_id": str}` or `{"ok": False, "error": str}` | R1, R15–R18 |
| `store.list_tickets()` | None | List of ticket dicts with the record keys in section 3 | R15–R18 |
| `store.list_refunds()` | None | List of refund dicts with the record keys in section 3 | R12–R14, R18 |

Use the same eligibility logic for checking and issuing, and append the record only after validation succeeds. Track prior refunds by canonical order ID and SKU so case and reason variants cannot create a second refund. Validate tickets before appending them.

## 5. Screens

Run the six assignment examples from Python in the terminal. Chat and staff approval are covered in later features.

## 6. Test plan

Run `uv run pytest`. Tests use the supplied fixtures, explicit dates and no network. Parameterize variants and boundaries where one criterion covers multiple inputs.

| Test name | Checks criterion | Test file |
|---|---|---|
| `test_R1a_order_id_normalizes` | R1-a | `tests/test_store.py` |
| `test_R1b_order_id_requires_four_digits` | R1-b | `tests/test_store.py` |
| `test_R2a_order_returns_required_fields_and_items` | R2-a | `tests/test_store.py` |
| `test_R2b_unknown_order_returns_nothing` | R2-b | `tests/test_store.py` |
| `test_R3a_order_phone_is_partially_visible` | R3-a | `tests/test_store.py` |
| `test_R4a_delivery_note_masks_phone_and_email` | R4-a | `tests/test_store.py` |
| `test_R5a_mask_phone_formats` | R5-a | `tests/test_store.py` |
| `test_R5b_mask_cnic_email_and_card` | R5-b | `tests/test_store.py` |
| `test_R5c_mask_preserves_order_ids_and_prices` | R5-c | `tests/test_store.py` |
| `test_R6a_product_search_matches_name_and_sku` | R6-a | `tests/test_store.py` |
| `test_R6b_product_search_caps_matches_at_five` | R6-b | `tests/test_store.py` |
| `test_R6c_empty_product_query_returns_no_results` | R6-c | `tests/test_store.py` |
| `test_R7a_only_delivered_orders_eligible` | R7-a | `tests/test_store.py` |
| `test_R8a_refund_sku_must_be_on_order` | R8-a | `tests/test_store.py` |
| `test_R9a_refund_reason_normalizes_case_and_separators` | R9-a | `tests/test_store.py` |
| `test_R10a_refund_reason_category_matrix` | R10-a | `tests/test_store.py` |
| `test_R11a_fresh_refund_day_zero_one_two` | R11-a | `tests/test_store.py` |
| `test_R11b_nonfresh_refund_day_six_seven_eight` | R11-b | `tests/test_store.py` |
| `test_R12a_refund_uses_paid_line_total_without_delivery_fee` | R12-a | `tests/test_store.py` |
| `test_R13a_same_line_cannot_be_refunded_twice` | R13-a | `tests/test_store.py` |
| `test_R14a_issue_revalidates_and_does_not_consume_id` | R14-a | `tests/test_store.py` |
| `test_R14b_direct_issue_cannot_bypass_refund_rules` | R14-b | `tests/test_store.py` |
| `test_R15a_ticket_summary_boundaries` | R15-a | `tests/test_store.py` |
| `test_R15b_ticket_order_is_optional_and_must_exist_if_given` | R15-b | `tests/test_store.py` |
| `test_R16a_ticket_category_and_priority_allowlists` | R16-a | `tests/test_store.py` |
| `test_R17a_ticket_ids_start_at_one_and_increment` | R17-a | `tests/test_store.py` |
| `test_R18a_stores_start_empty_and_keep_independent_records` | R18-a | `tests/test_store.py` |

## 7. Risks

- Order lines lack product names and categories. Verify the catalog join while preserving the paid price in the order.
- Calendar comparisons can miss the inclusive deadline. Test the day before, on and after each cutoff using an explicit date.
- A duplicate refund can slip through if the key uses the caller's raw ID or SKU or includes the refund reason. Test canonicalization and revalidation on issue.
- Broad redaction can remove unrelated order IDs or prices. Test the exact replacement spans and unchanged surrounding text.
- The abbreviated policy text gives a broad description of grocery and household refunds. Use R10's exact category matrix for the decision logic.
