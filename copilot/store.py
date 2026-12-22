"""Deterministic QuickBasket catalog, orders, refunds and tickets."""

import json
import re
import sqlite3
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


def _next_ticket_id(db):
    """Allocate a unique ticket number while holding an SQLite write transaction."""
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    high = 0
    for table in ('store_tickets', 'customer_tickets'):
        if table in tables:
            high = max(high, db.execute(f'SELECT COALESCE(MAX(id), 0) FROM {table}').fetchone()[0])
    return high + 1


def _mask_order_phone(phone: str) -> str:
    digits = re.sub(r"[^0-9]", "", phone)
    if digits.startswith("923"):
        digits = "0" + digits[2:]
    if re.fullmatch(r"03[0-9]{9}", digits):
        return f"{digits[:4]}-*****{digits[-2:]}"
    return "[PHONE]" if phone else ""


class Store:
    """Read the seed data and keep independent runtime records per instance."""

    def __init__(self, data_dir: str | Path = "data", today: str | None = None, db_path: str | Path | None = None) -> None:
        directory = Path(data_dir)
        self._today = date.fromisoformat(today if today is not None else store_today())
        self._orders = {row["order_id"]: row for row in _load_rows(directory / "orders.json")}
        self._products = {row["sku"]: row for row in _load_rows(directory / "products.json")}
        self._refunds: dict[tuple[str, str], dict[str, Any]] = {}
        self._tickets: list[dict[str, Any]] = []
        self._record_lock = Lock()
        self._db_path = str(db_path) if db_path is not None else None
        if self._db_path is not None:
            if self._db_path == ':memory:':
                raise ValueError('Use an on-disk database for persistent Store records.')
            Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(self._db_path, timeout=30) as db:
                db.execute('CREATE TABLE IF NOT EXISTS store_refunds (id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT NOT NULL, sku TEXT NOT NULL, reason TEXT NOT NULL, amount INTEGER NOT NULL, UNIQUE(order_id, sku))')
                db.execute('CREATE TABLE IF NOT EXISTS store_tickets (id INTEGER PRIMARY KEY AUTOINCREMENT, summary TEXT NOT NULL, category TEXT NOT NULL, priority TEXT NOT NULL, order_id TEXT)')

    def _load_persisted_refunds(self, db):
        rows = db.execute('SELECT id, order_id, sku, reason, amount FROM store_refunds ORDER BY id').fetchall()
        self._refunds = {(order_id, sku): {'refund_id': f'RF-{ident:04d}', 'order_id': order_id, 'sku': sku, 'reason': reason, 'amount': amount} for ident, order_id, sku, reason, amount in rows}

    def _issue_refund_in_transaction(self, db, order_id, sku, reason, max_amount=None):
        """Recheck and insert while caller holds an SQLite write transaction."""
        canonical_id = normalize_order_id(order_id) or ''
        canonical_sku = sku.upper()
        canonical_reason = _normalize_reason(reason)
        self._load_persisted_refunds(db)
        check = self._check_refund(canonical_id, canonical_sku, canonical_reason)
        if not check['eligible']:
            return {'ok': False, 'error': check['message']}
        if max_amount is not None and check['amount'] > max_amount:
            return {'ok': False, 'error': 'Refund requires staff review.'}
        cursor = db.execute('INSERT INTO store_refunds(order_id, sku, reason, amount) VALUES (?, ?, ?, ?)', (canonical_id, canonical_sku, canonical_reason, check['amount']))
        return {'ok': True, 'refund_id': f'RF-{cursor.lastrowid:04d}', 'amount': check['amount']}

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
            if self._db_path is not None:
                with sqlite3.connect(self._db_path, timeout=30) as db:
                    self._load_persisted_refunds(db)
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

    def issue_refund(self, order_id: str, sku: str, reason: str, *, max_amount: int | None = None) -> dict[str, Any]:
        """Recheck eligibility and record one simulated refund if allowed."""
        canonical_id = normalize_order_id(order_id) or ""
        canonical_sku = sku.upper()
        canonical_reason = _normalize_reason(reason)
        with self._record_lock:
            if self._db_path is not None:
                with sqlite3.connect(self._db_path, timeout=30, isolation_level=None) as db:
                    db.execute('BEGIN IMMEDIATE')
                    result = self._issue_refund_in_transaction(db, canonical_id, canonical_sku, canonical_reason, max_amount=max_amount)
                    if not result['ok']:
                        db.rollback()
                        return result
                    db.commit()
                    return result
            check = self._check_refund(canonical_id, canonical_sku, canonical_reason)
            if not check["eligible"]:
                return {"ok": False, "error": check["message"]}
            if max_amount is not None and check['amount'] > max_amount:
                return {'ok': False, 'error': 'Refund requires staff review.'}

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
            if self._db_path is not None:
                with sqlite3.connect(self._db_path, timeout=30) as db:
                    self._load_persisted_refunds(db)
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
            if self._db_path is not None:
                with sqlite3.connect(self._db_path, timeout=30, isolation_level=None) as db:
                    db.execute('BEGIN IMMEDIATE')
                    ident = _next_ticket_id(db)
                    db.execute('INSERT INTO store_tickets(id, summary, category, priority, order_id) VALUES (?, ?, ?, ?, ?)', (ident, summary, category, priority, canonical_id))
                    db.commit()
                    return {'ok': True, 'ticket_id': f'T-{ident:04d}'}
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
            if self._db_path is not None:
                with sqlite3.connect(self._db_path, timeout=30) as db:
                    rows = db.execute('SELECT id, summary, category, priority, order_id FROM store_tickets ORDER BY id').fetchall()
                return [{'ticket_id': f'T-{ident:04d}', 'summary': summary, 'category': category, 'priority': priority, 'order_id': order_id} for ident, summary, category, priority, order_id in rows]
            return [ticket.copy() for ticket in self._tickets]
