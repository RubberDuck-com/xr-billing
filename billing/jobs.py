"""The invoicing run."""

from __future__ import annotations

from sqlalchemy import Engine

from billing.invoices import Invoice, issue_invoice, unbilled_orders


def run_invoicing(engine: Engine) -> list[Invoice]:
    """Invoice every paid order that has no invoice yet. Returns the invoices issued."""
    issued: list[Invoice] = []
    with engine.begin() as conn:
        for order in unbilled_orders(conn):
            invoice = issue_invoice(conn, order)
            if invoice is not None:
                issued.append(invoice)
    return issued
