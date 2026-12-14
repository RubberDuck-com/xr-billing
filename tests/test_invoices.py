"""Billing's own unit tests. They seed orders rows directly, with the status billing expects."""

from sqlalchemy import text

from billing.invoices import get_invoice, issue_invoice, mark_refunded, unbilled_orders
from billing.jobs import run_invoicing


def seed_order(conn, order_id, status, created_at="2026-12-01 10:00:00"):
    conn.execute(
        text(
            "INSERT INTO orders (id, customer_id, amount_cents, currency, status, created_at)"
            " VALUES (:id, 'cus_1', 1500, 'EUR', :status, :created_at)"
        ),
        {"id": order_id, "status": status, "created_at": created_at},
    )


def test_unbilled_orders_are_paid_orders_without_an_invoice(engine):
    with engine.begin() as conn:
        seed_order(conn, "ord_2", "paid", created_at="2026-12-02 10:00:00")
        seed_order(conn, "ord_1", "paid")
        seed_order(conn, "ord_3", "pending")
        seed_order(conn, "ord_4", "refunded")
        assert [order.id for order in unbilled_orders(conn)] == ["ord_1", "ord_2"]


def test_invoiced_orders_are_not_unbilled(engine):
    with engine.begin() as conn:
        seed_order(conn, "ord_1", "paid")
        issue_invoice(conn, unbilled_orders(conn)[0])
        assert unbilled_orders(conn) == []


def test_issue_invoice_twice_issues_one(engine):
    with engine.begin() as conn:
        seed_order(conn, "ord_1", "paid")
        order = unbilled_orders(conn)[0]
        first = issue_invoice(conn, order)
        assert issue_invoice(conn, order) is None
    assert first.order_id == "ord_1"
    assert first.amount_cents == 1500


def test_run_invoicing_invoices_each_paid_order_once(engine):
    with engine.begin() as conn:
        seed_order(conn, "ord_1", "paid")
        seed_order(conn, "ord_2", "pending")
    assert [invoice.order_id for invoice in run_invoicing(engine)] == ["ord_1"]
    assert run_invoicing(engine) == []


def test_mark_refunded(engine):
    with engine.begin() as conn:
        seed_order(conn, "ord_1", "paid")
        invoice = issue_invoice(conn, unbilled_orders(conn)[0])
        assert mark_refunded(conn, invoice.id).refunded_at is not None
        assert get_invoice(conn, invoice.id).refunded_at is not None
