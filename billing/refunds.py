"""Refunding an invoice: the orders service refunds the order, then billing marks the invoice refunded."""

from __future__ import annotations

from sqlalchemy import Engine

from billing.clients.orders import OrdersClient
from billing.invoices import Invoice, get_invoice, mark_refunded


def refund_invoice(engine: Engine, orders: OrdersClient, invoice_id: str) -> Invoice:
    with engine.begin() as conn:
        invoice = get_invoice(conn, invoice_id)
    if invoice.refunded_at is not None:
        return invoice
    orders.refund_order(invoice.order_id)
    with engine.begin() as conn:
        return mark_refunded(conn, invoice_id)
