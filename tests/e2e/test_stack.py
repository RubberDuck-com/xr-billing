"""The running stack from docker-compose.yml, over HTTP and Postgres: docker compose run --rm tests."""

import os
import uuid

import httpx
import pytest

from billing.clients.orders import OrdersClient

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(os.environ.get("XR_E2E") != "1", reason="needs the compose stack (XR_E2E=1)"),
]


@pytest.fixture
def orders_http():
    with httpx.Client(base_url=os.environ["ORDERS_URL"], timeout=10.0) as client:
        yield client


@pytest.fixture
def billing_http():
    with httpx.Client(base_url=os.environ["BILLING_URL"], timeout=10.0) as client:
        yield client


def paid_order(orders_http) -> str:
    order_id = f"ord_e2e_{uuid.uuid4().hex[:8]}"
    created = orders_http.post("/orders", json={"id": order_id, "customer_id": "cus_e2e", "amount_cents": 2500})
    assert created.status_code == 201
    assert orders_http.post(f"/orders/{order_id}/pay").status_code == 200
    return order_id


def test_paid_order_is_invoiced(orders_http, billing_http):
    order_id = paid_order(orders_http)

    run = billing_http.post("/invoice-runs")

    assert run.status_code == 201
    assert order_id in [invoice["order_id"] for invoice in run.json()["invoices"]]


def test_refund_call_from_billing_reaches_orders(orders_http):
    order_id = paid_order(orders_http)

    OrdersClient.from_env().refund_order(order_id)

    assert orders_http.get(f"/orders/{order_id}").json()["status"] == "refunded"
