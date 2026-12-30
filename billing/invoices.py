"""Invoices. Billing owns the invoices table and reads the orders table, which the orders service owns."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Connection, DateTime, text


class InvoiceNotFound(LookupError):
    """No invoice has this id."""


@dataclass(frozen=True)
class UnbilledOrder:
    id: str
    customer_id: str
    amount_cents: int
    currency: str


@dataclass(frozen=True)
class Invoice:
    id: str
    order_id: str
    customer_id: str
    amount_cents: int
    currency: str
    issued_at: datetime
    refunded_at: datetime | None


def unbilled_orders(conn: Connection) -> list[UnbilledOrder]:
    """Paid orders that have no invoice yet, oldest first."""
    rows = conn.execute(
        text(
            """
            SELECT id, customer_id, amount_cents, currency
            FROM orders
            WHERE status = 'paid'
              AND id NOT IN (SELECT order_id FROM invoices)
            ORDER BY created_at, id
            """
        )
    ).mappings()
    return [UnbilledOrder(**row) for row in rows]


def issue_invoice(conn: Connection, order: UnbilledOrder) -> Invoice | None:
    """Invoice one order. None when it already has an invoice (another run got there first)."""
    invoice_id = f"inv_{uuid.uuid4().hex[:16]}"
    result = conn.execute(
        text(
            "INSERT INTO invoices (id, order_id, customer_id, amount_cents, currency)"
            " VALUES (:id, :order_id, :customer_id, :amount_cents, :currency)"
            " ON CONFLICT (order_id) DO NOTHING"
        ),
        {
            "id": invoice_id,
            "order_id": order.id,
            "customer_id": order.customer_id,
            "amount_cents": order.amount_cents,
            "currency": order.currency,
        },
    )
    return get_invoice(conn, invoice_id) if result.rowcount else None


_SELECT_INVOICE = text(
    "SELECT id, order_id, customer_id, amount_cents, currency, issued_at, refunded_at FROM invoices WHERE id = :id"
).columns(issued_at=DateTime, refunded_at=DateTime)


def get_invoice(conn: Connection, invoice_id: str) -> Invoice:
    row = conn.execute(_SELECT_INVOICE, {"id": invoice_id}).mappings().first()
    if row is None:
        raise InvoiceNotFound(invoice_id)
    return Invoice(**row)


def mark_refunded(conn: Connection, invoice_id: str) -> Invoice:
    conn.execute(
        text("UPDATE invoices SET refunded_at = CURRENT_TIMESTAMP WHERE id = :id AND refunded_at IS NULL"),
        {"id": invoice_id},
    )
    return get_invoice(conn, invoice_id)


def is_fully_refunded(invoice: Invoice) -> bool:
    """True once the invoice has been refunded."""
    return invoice.refunded_at is not None


def refund_window_days(invoice: Invoice, now: datetime) -> int:
    """Days left to refund an invoice: 30 from issue, never below 0, 0 once refunded."""
    if invoice.refunded_at is not None:
        return 0
    used = (now - invoice.issued_at).days
    return max(30 - used, 0)
