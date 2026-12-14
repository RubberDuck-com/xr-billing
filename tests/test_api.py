import httpx
from fastapi.testclient import TestClient
from sqlalchemy import text

from billing.api import create_app
from billing.clients.orders import OrdersClient


def stub_orders(status_code):
    def handler(request):
        return httpx.Response(status_code, json={"status": "refunded"})

    http = httpx.Client(base_url="http://orders.test", transport=httpx.MockTransport(handler))
    return OrdersClient(http, "/api/{order_id}/undo")


def paid_order(engine, order_id="ord_1"):
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO orders (id, customer_id, amount_cents, status) VALUES (:id, 'cus_1', 900, 'paid')"),
            {"id": order_id},
        )


def test_invoice_run(engine):
    paid_order(engine)
    with TestClient(create_app(engine, stub_orders(200))) as client:
        response = client.post("/invoice-runs")
    assert response.status_code == 201
    assert response.json()["invoiced"] == 1


def test_credit_note_refunds_through_orders(engine):
    paid_order(engine)
    with TestClient(create_app(engine, stub_orders(200))) as client:
        invoice_id = client.post("/invoice-runs").json()["invoices"][0]["id"]
        response = client.post(f"/invoices/{invoice_id}/credit-note")
    assert response.status_code == 200
    assert response.json()["refunded_at"] is not None


def test_credit_note_when_orders_rejects_the_refund(engine):
    paid_order(engine)
    with TestClient(create_app(engine, stub_orders(404))) as client:
        invoice_id = client.post("/invoice-runs").json()["invoices"][0]["id"]
        response = client.post(f"/invoices/{invoice_id}/credit-note")
    assert response.status_code == 502


def test_credit_note_for_unknown_invoice(engine):
    with TestClient(create_app(engine, stub_orders(200))) as client:
        assert client.post("/invoices/inv_missing/credit-note").status_code == 404
