"""Deterministic QuickBasket catalog, orders, refunds and tickets."""

import json
import re
from datetime import date
from pathlib import Path
from threading import Lock
from typing import Any, TypedDict

from copilot.config import store_today
from copilot.safety import mask_pii


_REFUND_CATEGORIES = {
    "damaged": frozenset({"fresh", "grocery", "household", "electronics"}),
    "wrong_item": frozenset({"fresh", "grocery", "household", "electronics"}),
    "missing": frozenset({"fresh", "grocery", "household", "electronics"}),
    "expired": frozenset({"fresh", "grocery"}),
    "not_working": frozenset({"electronics"}),
    "changed_mind": frozenset({"grocery", "household"}),
}


_TICKET_CATEGORIES = frozenset({
    "order_status", "refund", "delivery_problem", "product_question", "complaint", "other",
})
_TICKET_PRIORITIES = frozenset({"low", "normal", "high", "urgent"})


class RefundCheck(TypedDict):
    eligible: bool
    amount: int
    message: str


def _refund_refusal(message: str) -> RefundCheck:
    return {"eligible": False, "amount": 0, "message": message}


def _normalize_reason(reason: str) -> str:
    return re.sub(r"[\s-]+", "_", reason.strip().lower())


def normalize_order_id(text: str) -> str | None:
    """Return the canonical ID when the entire input is an order ID."""
    match = re.fullmatch(r"#?QB(?:-|[ \t]+)?([0-9]{4})", text.strip(), re.IGNORECASE)
    return f"QB-{match[1]}" if match else None


def _load_rows(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as source:
        return json.load(source)


def _mask_order_phone(phone: str) -> str:
    digits = re.sub(r"[^0-9]", "", phone)
    if digits.startswith("923"):
        digits = "0" + digits[2:]
    if re.fullmatch(r"03[0-9]{9}", digits):
        return f"{digits[:4]}-*****{digits[-2:]}"
    return "[PHONE]" if phone else ""


class Store:
    """Read the seed data and keep independent runtime records per instance."""

    def __init__(self, data_dir: str | Path = "data", today: str | None = None) -> None:
        directory = Path(data_dir)
        self._today = date.fromisoformat(today if today is not None else store_today())
        self._orders = {row["order_id"]: row for row in _load_rows(directory / "orders.json")}
        self._products = {row["sku"]: row for row in _load_rows(directory / "products.json")}
        self._refunds: dict[tuple[str, str], dict[str, Any]] = {}
        self._tickets: list[dict[str, Any]] = []
        self._record_lock = Lock()

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        """Look up an order and return a fresh record with its private fields masked."""
        canonical_id = normalize_order_id(order_id)
        order = self._orders.get(canonical_id) if canonical_id else None
        if order is None:
            return None

        items = []
        for line in order["items"]:
            product = self._products[line["sku"]]
            items.append({
                "sku": line["sku"],
                "name": product["name"],
                "category": product["category"],
                "qty": line["qty"],
                "price": line["price"],
                "line_total": line["qty"] * line["price"],
            })

        return {
            "order_id": order["order_id"],
            "customer_name": order["customer_name"],
            "phone": _mask_order_phone(order["phone"]),
            "area": order["area"],
            "note": mask_pii(order["note"]),
            "status": order["status"],
            "placed_on": order["placed_on"],
            "delivered_on": order["delivered_on"],
            "items": items,
            "delivery_fee": order["delivery_fee"],
            "total": order["total"],
        }

    def find_products(self, query: str) -> list[dict[str, Any]]:
        """Find up to five products by a partial name or SKU."""
        query = query.strip().casefold()
        if not query:
            return []

        matches = []
        for product in self._products.values():
            if query in product["name"].casefold() or query in product["sku"].casefold():
                matches.append({
                    "sku": product["sku"],
                    "name": product["name"],
                    "category": product["category"],
                    "price": product["price"],
                    "in_stock": product["in_stock"],
                })
                if len(matches) == 5:
                    break
        return matches

    def check_refund(self, order_id: str, sku: str, reason: str) -> RefundCheck:
        """Check an item line without recording a refund."""
        canonical_id = normalize_order_id(order_id) or ""
        with self._record_lock:
            return self._check_refund(canonical_id, sku.upper(), _normalize_reason(reason))

    def _check_refund(self, order_id: str, sku: str, reason: str) -> RefundCheck:
        order = self._orders.get(order_id)
        if order is None:
            return _refund_refusal("Order not found.")
        if order["status"] != "delivered" or not order["delivered_on"]:
            return _refund_refusal("Only delivered orders are eligible for a refund.")

        line = next((item for item in order["items"] if item["sku"] == sku), None)
        if line is None:
            return _refund_refusal("The item is not in this order.")

        allowed_categories = _REFUND_CATEGORIES.get(reason)
        if allowed_categories is None:
            return _refund_refusal("The refund reason is not recognised.")

        category = self._products[sku]["category"]
        if category not in allowed_categories:
            return _refund_refusal("This reason is not allowed for the item category.")

        delivery_date = date.fromisoformat(order["delivered_on"])
        elapsed_days = (self._today - delivery_date).days
        deadline = 1 if category == "fresh" else 7
        if not 0 <= elapsed_days <= deadline:
            return _refund_refusal("The item is outside its refund window.")
        if (order_id, sku) in self._refunds:
            return _refund_refusal("This item line has already been refunded.")

        return {
            "eligible": True,
            "amount": line["qty"] * line["price"],
            "message": "This item line is eligible for a refund.",
        }

    def issue_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Recheck eligibility and record one simulated refund if allowed."""
        canonical_id = normalize_order_id(order_id) or ""
        canonical_sku = sku.upper()
        canonical_reason = _normalize_reason(reason)
        with self._record_lock:
            check = self._check_refund(canonical_id, canonical_sku, canonical_reason)
            if not check["eligible"]:
                return {"ok": False, "error": check["message"]}

            refund_id = f"RF-{len(self._refunds) + 1:04d}"
            amount = check["amount"]
            self._refunds[(canonical_id, canonical_sku)] = {
                "refund_id": refund_id,
                "order_id": canonical_id,
                "sku": canonical_sku,
                "reason": canonical_reason,
                "amount": amount,
            }
            return {"ok": True, "refund_id": refund_id, "amount": amount}

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return a snapshot of the refunds issued by this store."""
        with self._record_lock:
            return [record.copy() for record in self._refunds.values()]

    def create_ticket(
        self, summary: str, category: str, priority: str, order_id: str | None = None
    ) -> dict[str, Any]:
        """Record a staff ticket when its fields and optional order link are valid."""
        if not 1 <= len(summary) <= 200:
            return {"ok": False, "error": "Ticket summary must be 1 to 200 characters."}
        if category not in _TICKET_CATEGORIES:
            return {"ok": False, "error": "Invalid ticket category."}
        if priority not in _TICKET_PRIORITIES:
            return {"ok": False, "error": "Invalid ticket priority."}

        canonical_id = None
        if order_id is not None:
            canonical_id = normalize_order_id(order_id)
            if canonical_id is None or canonical_id not in self._orders:
                return {"ok": False, "error": "Order not found."}

        with self._record_lock:
            ticket_id = f"T-{len(self._tickets) + 1:04d}"
            self._tickets.append({
                "ticket_id": ticket_id,
                "summary": summary,
                "category": category,
                "priority": priority,
                "order_id": canonical_id,
            })
            return {"ok": True, "ticket_id": ticket_id}

    def list_tickets(self) -> list[dict[str, Any]]:
        """Return a snapshot of the tickets opened by this store."""
        with self._record_lock:
            return [ticket.copy() for ticket in self._tickets]
