"""Billing against the real orders service: xr-orders at the commit installed by requirements-test.txt.

These are the assertions the behaviour replay checks. The orders side is never mocked: the schema comes from
xr-orders' migrations, the order is paid through xr-orders' own code path, and the refund goes to xr-orders' own
routes at the path billing's deployment configuration names. So the tests follow what xr-orders does at whichever
commit is installed. Billing's unit tests seed orders rows themselves and do not.
"""

from fastapi.testclient import TestClient
from orders import service as orders_service
from orders.api import create_app as create_orders_app

from billing.api import create_app as create_billing_app
from billing.clients.orders import OrdersClient
from billing.invoices import UnbilledOrder, issue_invoice
from billing.jobs import run_invoicing


def test_order_paid_by_orders_service_is_invoiced(engine):
    with engine.begin() as conn:
        orders_service.create_order(conn, customer_id="cus_1", amount_cents=4200, order_id="ord_1001")
        orders_service.mark_paid(conn, "ord_1001")

    invoiced = [invoice.order_id for invoice in run_invoicing(engine)]

    assert invoiced == ["ord_1001"]


def test_refund_requested_by_billing_is_applied_by_orders_service(engine, deployment_config):
    with engine.begin() as conn:
        order = orders_service.create_order(conn, customer_id="cus_1", amount_cents=4200, order_id="ord_2001")
        orders_service.mark_paid(conn, order.id)
        invoice = issue_invoice(conn, UnbilledOrder(order.id, order.customer_id, order.amount_cents, order.currency))

    with TestClient(create_orders_app(engine), base_url="http://orders") as orders_http:
        orders_client = OrdersClient(orders_http, deployment_config["REFUND_PATH"])
        with TestClient(create_billing_app(engine, orders_client)) as billing_http:
            response = billing_http.post(f"/invoices/{invoice.id}/credit-note")

    assert response.status_code == 200
    with engine.begin() as conn:
        assert orders_service.get_order(conn, order.id).status == "refunded"
