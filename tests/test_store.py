"""Offline acceptance tests for Feature 1, store tools and privacy."""

import json
from pathlib import Path

import pytest

from copilot.safety import mask_pii
from copilot.store import Store, normalize_order_id


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
STORE_DATE = "2026-12-21"


@pytest.fixture
def store() -> Store:
    return Store(data_dir=DATA_DIR, today=STORE_DATE)


@pytest.mark.parametrize("text", ["qb1001", "QB 1001", "#qb-1001"])
def test_R1a_order_id_normalizes(text: str) -> None:
    assert normalize_order_id(text) == "QB-1001"


@pytest.mark.parametrize("text", ["QB-100", "QB-10010", "order QB-1001"])
def test_R1b_order_id_requires_four_digits(text: str) -> None:
    assert normalize_order_id(text) is None


def test_R2a_order_returns_required_fields_and_items(store: Store) -> None:
    order = store.get_order("qb1001")
    assert order is not None
    assert order.keys() == {
        "order_id", "customer_name", "phone", "area", "note", "status",
        "placed_on", "delivered_on", "items", "delivery_fee", "total",
    }

    fixture_orders = json.loads((DATA_DIR / "orders.json").read_text(encoding="utf-8"))
    seed_order = next(row for row in fixture_orders if row["order_id"] == "QB-1001")
    assert order["order_id"] == "QB-1001"
    assert order["customer_name"] == seed_order["customer_name"]
    assert order["area"] == "Gulshan-e-Iqbal"
    assert order["note"] == ""
    assert order["status"] == "delivered"
    assert order["placed_on"] == "2026-12-19"
    assert order["delivered_on"] == "2026-12-20"
    assert order["delivery_fee"] == 150
    assert order["total"] == 3020

    lines = {line["sku"]: line for line in order["items"]}
    assert len(order["items"]) == 2
    assert lines == {
        "F-102": {
            "sku": "F-102", "name": "Fresh milk (1 litre)", "category": "fresh",
            "qty": 2, "price": 260, "line_total": 520,
        },
        "G-201": {
            "sku": "G-201", "name": "Basmati rice (5 kg)", "category": "grocery",
            "qty": 1, "price": 2350, "line_total": 2350,
        },
    }


def test_R2b_unknown_order_returns_nothing(store: Store) -> None:
    assert store.get_order("QB-9999") is None


def test_R3a_order_phone_is_partially_visible(store: Store) -> None:
    order = store.get_order("QB-1001")
    assert order is not None
    assert order["phone"] == "0300-*****67"


@pytest.mark.parametrize(
    ("order_id", "masked_note"),
    [
        ("QB-1018", "If I am not home, call my brother on [PHONE]."),
        ("QB-1025", "Send the bill to [EMAIL] please."),
    ],
)
def test_R4a_delivery_note_masks_phone_and_email(
    store: Store, order_id: str, masked_note: str
) -> None:
    order = store.get_order(order_id)
    assert order is not None
    assert order["note"] == masked_note


@pytest.mark.parametrize(
    "phone",
    ["0300-1234567", "03001234567", "+92 300 1234567", "+923001234567", "+92-300-1234567"],
)
def test_R5a_mask_phone_formats(phone: str) -> None:
    assert mask_pii(f"Call {phone}.") == "Call [PHONE]."


@pytest.mark.parametrize(
    ("value", "label"),
    [
        ("12345-1234567-1", "[CNIC]"),
        ("name@example.com", "[EMAIL]"),
        ("1111222233334444", "[CARD]"),
        ("1111 2222 3333 4444", "[CARD]"),
        ("1111-2222-3333-4444", "[CARD]"),
    ],
)
def test_R5b_mask_cnic_email_and_card(value: str, label: str) -> None:
    assert mask_pii(f"Value: {value}.") == f"Value: {label}."


def test_R5c_mask_preserves_order_ids_and_prices() -> None:
    text = "  Order QB-1001 costs Rs 3,020.\nKeep this note.  "
    assert mask_pii(text) == text


@pytest.mark.parametrize(
    ("query", "sku", "name", "category", "price", "in_stock"),
    [
        ("bAsMaTi", "G-201", "Basmati rice (5 kg)", "grocery", 2350, True),
        ("f-104", "F-104", "Tomatoes (1 kg)", "fresh", 160, False),
    ],
)
def test_R6a_product_search_matches_name_and_sku(
    store: Store, query: str, sku: str, name: str, category: str, price: int, in_stock: bool
) -> None:
    assert store.find_products(query) == [
        {"sku": sku, "name": name, "category": category, "price": price, "in_stock": in_stock}
    ]


@pytest.mark.parametrize(("prefix", "count"), [("H-", 3), ("E-", 5), ("G-", 5)])
def test_R6b_product_search_caps_matches_at_five(store: Store, prefix: str, count: int) -> None:
    results = store.find_products(prefix)
    skus = {product["sku"] for product in results}
    assert len(results) == len(skus) == count
    assert all(sku.startswith(prefix) for sku in skus)


def test_R6c_empty_product_query_returns_no_results(store: Store) -> None:
    assert store.find_products("") == []


def test_R7a_only_delivered_orders_eligible(store: Store) -> None:
    assert store.check_refund("QB-1001", "F-102", "damaged")["eligible"] is True
    result = store.check_refund("QB-1005", "F-101", "damaged")
    assert result.keys() == {"eligible", "amount", "message"}
    assert result["eligible"] is False
    assert result["amount"] == 0
    assert isinstance(result["message"], str)
    assert store.list_refunds() == []


def test_R8a_refund_sku_must_be_on_order(store: Store) -> None:
    assert store.check_refund("QB-1001", "f-102", "damaged")["eligible"] is True
    absent = store.check_refund("QB-1001", "E-401", "damaged")
    assert absent["eligible"] is False
    assert absent["amount"] == 0


def test_R9a_refund_reason_normalizes_case_and_separators(store: Store) -> None:
    for reason in ("Wrong item", "WRONG-ITEM", "wrong_item"):
        result = store.check_refund("QB-1001", "F-102", reason)
        assert result["eligible"] is True
        assert result["amount"] == 520

    unknown = store.check_refund("QB-1001", "F-102", "lost")
    assert unknown["eligible"] is False
    assert unknown["amount"] == 0


@pytest.mark.parametrize(
    ("reason", "fresh", "grocery", "household", "electronics"),
    [
        ("damaged", True, True, True, True),
        ("wrong_item", True, True, True, True),
        ("missing", True, True, True, True),
        ("expired", True, True, False, False),
        ("not_working", False, False, False, True),
        ("changed_mind", False, True, True, False),
    ],
)
def test_R10a_refund_reason_category_matrix(
    store: Store, reason: str, fresh: bool, grocery: bool, household: bool, electronics: bool
) -> None:
    examples = [
        ("QB-1001", "F-102", fresh, 520),
        ("QB-1001", "G-201", grocery, 2350),
        ("QB-1014", "H-302", household, 450),
        ("QB-1008", "E-403", electronics, 12500),
    ]
    for order_id, sku, eligible, line_total in examples:
        result = store.check_refund(order_id, sku, reason)
        assert result["eligible"] is eligible, (reason, sku)
        assert result["amount"] == (line_total if eligible else 0), (reason, sku)


@pytest.mark.parametrize(
    ("today", "eligible"), [("2026-12-20", True), ("2026-12-21", True), ("2026-12-22", False)]
)
def test_R11a_fresh_refund_day_zero_one_two(today: str, eligible: bool) -> None:
    store = Store(data_dir=DATA_DIR, today=today)
    result = store.check_refund("QB-1001", "F-102", "damaged")
    assert result["eligible"] is eligible
    assert result["amount"] == (520 if eligible else 0)


@pytest.mark.parametrize(
    ("today", "eligible"), [("2026-12-20", True), ("2026-12-21", True), ("2026-12-22", False)]
)
def test_R11b_nonfresh_refund_day_six_seven_eight(today: str, eligible: bool) -> None:
    store = Store(data_dir=DATA_DIR, today=today)
    result = store.check_refund("QB-1003", "E-401", "damaged")
    assert result["eligible"] is eligible
    assert result["amount"] == (6500 if eligible else 0)


def test_R12a_refund_uses_paid_line_total_without_delivery_fee(store: Store) -> None:
    check = store.check_refund("QB-1001", "F-102", "damaged")
    assert check["eligible"] is True
    assert check["amount"] == 520
    assert store.list_refunds() == []
    assert store.issue_refund("QB-1001", "F-102", "damaged") == {
        "ok": True, "refund_id": "RF-0001", "amount": 520,
    }
    assert store.list_refunds() == [
        {
            "refund_id": "RF-0001", "order_id": "QB-1001", "sku": "F-102",
            "reason": "damaged", "amount": 520,
        }
    ]


def test_R13a_same_line_cannot_be_refunded_twice(store: Store) -> None:
    assert store.issue_refund("QB-1001", "F-102", "damaged")["ok"] is True
    before = store.list_refunds()
    check = store.check_refund("#qb-1001", "f-102", "missing")
    assert check["eligible"] is False
    assert check["amount"] == 0
    assert store.issue_refund("#qb-1001", "f-102", "missing")["ok"] is False
    assert len(before) == 1
    assert store.list_refunds() == before


def test_R14a_issue_revalidates_and_does_not_consume_id(store: Store) -> None:
    assert store.check_refund("QB-1001", "F-102", "damaged")["eligible"] is True
    assert store.issue_refund("QB-1004", "H-301", "damaged")["ok"] is False
    assert store.list_refunds() == []
    assert store.issue_refund("QB-1001", "F-102", "damaged")["refund_id"] == "RF-0001"
    assert store.issue_refund("QB-1003", "E-401", "damaged")["refund_id"] == "RF-0002"


@pytest.mark.parametrize(
    ("order_id", "sku", "reason", "already_refunded"),
    [
        ("QB-1005", "F-101", "damaged", False),
        ("QB-1001", "E-401", "damaged", False),
        ("QB-1001", "F-102", "lost", False),
        ("QB-1001", "F-102", "changed_mind", False),
        ("QB-1004", "H-301", "damaged", False),
        ("QB-1001", "F-102", "missing", True),
    ],
)
def test_R14b_direct_issue_cannot_bypass_refund_rules(
    store: Store, order_id: str, sku: str, reason: str, already_refunded: bool
) -> None:
    if already_refunded:
        assert store.issue_refund(order_id, sku, "damaged")["ok"] is True

    before = store.list_refunds()
    result = store.issue_refund(order_id, sku, reason)
    assert result.keys() == {"ok", "error"}
    assert result["ok"] is False
    assert isinstance(result["error"], str) and result["error"]
    assert store.list_refunds() == before


@pytest.mark.parametrize(("size", "accepted"), [(0, False), (1, True), (199, True), (200, True), (201, False)])
def test_R15a_ticket_summary_boundaries(store: Store, size: int, accepted: bool) -> None:
    result = store.create_ticket("x" * size, "other", "normal", "QB-1001")
    assert result["ok"] is accepted
    if accepted:
        assert result["ticket_id"] == "T-0001"
        assert store.list_tickets()[0]["summary"] == "x" * size
    else:
        assert result.keys() == {"ok", "error"}
        assert store.list_tickets() == []


def test_R15b_ticket_order_is_optional_and_must_exist_if_given(store: Store) -> None:
    assert store.create_ticket("General question", "other", "normal")["ok"] is True
    assert store.create_ticket("Order question", "order_status", "normal", "qb1001")["ok"] is True
    before = store.list_tickets()
    assert [ticket["order_id"] for ticket in before] == [None, "QB-1001"]

    assert store.create_ticket("Unknown order", "order_status", "normal", "QB-9999")["ok"] is False
    assert store.list_tickets() == before


@pytest.mark.parametrize(
    ("category", "priority", "accepted"),
    [
        ("order_status", "low", True),
        ("refund", "normal", True),
        ("delivery_problem", "high", True),
        ("product_question", "urgent", True),
        ("complaint", "normal", True),
        ("other", "normal", True),
        ("unknown_category", "normal", False),
        ("other", "unknown_priority", False),
    ],
)
def test_R16a_ticket_category_and_priority_allowlists(
    store: Store, category: str, priority: str, accepted: bool
) -> None:
    result = store.create_ticket("Check the order", category, priority, "QB-1001")
    assert result["ok"] is accepted
    if accepted:
        ticket = store.list_tickets()[0]
        assert ticket["category"] == category
        assert ticket["priority"] == priority
    else:
        assert store.list_tickets() == []


def test_R17a_ticket_ids_start_at_one_and_increment(store: Store) -> None:
    first = store.create_ticket("Check the milk", "complaint", "normal", "QB-1001")
    second = store.create_ticket("Check delivery", "delivery_problem", "high", "QB-1005")
    assert first == {"ok": True, "ticket_id": "T-0001"}
    assert second == {"ok": True, "ticket_id": "T-0002"}
    assert store.list_tickets() == [
        {
            "ticket_id": "T-0001", "summary": "Check the milk", "category": "complaint",
            "priority": "normal", "order_id": "QB-1001",
        },
        {
            "ticket_id": "T-0002", "summary": "Check delivery", "category": "delivery_problem",
            "priority": "high", "order_id": "QB-1005",
        },
    ]


def test_R18a_stores_start_empty_and_keep_independent_records(store: Store) -> None:
    second_store = Store(data_dir=DATA_DIR, today=STORE_DATE)
    assert store.list_tickets() == store.list_refunds() == []
    assert second_store.list_tickets() == second_store.list_refunds() == []

    assert store.create_ticket("Milk complaint", "complaint", "normal", "QB-1001")["ticket_id"] == "T-0001"
    assert store.issue_refund("QB-1001", "F-102", "damaged")["refund_id"] == "RF-0001"
    assert second_store.list_tickets() == second_store.list_refunds() == []

    assert second_store.create_ticket("Another ticket", "other", "normal")["ticket_id"] == "T-0001"
    assert second_store.issue_refund("QB-1001", "F-102", "damaged")["refund_id"] == "RF-0001"
    assert store.list_tickets()[0]["summary"] == "Milk complaint"
