"""Deterministic QuickBasket catalog, orders, refunds and tickets."""

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from copilot.config import store_today
from copilot.safety import mask_pii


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
