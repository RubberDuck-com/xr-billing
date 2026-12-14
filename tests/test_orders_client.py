import httpx
import pytest

from billing.clients.orders import OrdersClient, OrdersServiceError

# Any template works: the client takes the route from configuration and does not know it.
TEMPLATE = "/api/{order_id}/undo"


def client_answering(status_code, seen):
    def handler(request):
        seen.append((request.method, request.url.path))
        return httpx.Response(status_code, json={"id": "ord_1", "status": "refunded"})

    return OrdersClient(httpx.Client(base_url="http://orders.test", transport=httpx.MockTransport(handler)), TEMPLATE)


def test_refund_posts_to_the_configured_path():
    seen = []
    assert client_answering(200, seen).refund_order("ord_1")["status"] == "refunded"
    assert seen == [("POST", "/api/ord_1/undo")]


def test_refund_rejected_by_orders_raises():
    with pytest.raises(OrdersServiceError, match="answered 404"):
        client_answering(404, []).refund_order("ord_1")


def test_from_env_requires_the_refund_path(monkeypatch):
    monkeypatch.setenv("ORDERS_URL", "http://orders.test")
    monkeypatch.delenv("REFUND_PATH", raising=False)
    with pytest.raises(KeyError, match="REFUND_PATH"):
        OrdersClient.from_env()
