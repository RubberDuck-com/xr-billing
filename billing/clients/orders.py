"""Client for the orders service's HTTP API.

The refund route is not in this code: it comes from the deployment's configuration (REFUND_PATH, see
config/billing.env), so the URL is only known at runtime.
"""

from __future__ import annotations

import os

import httpx


class OrdersServiceError(RuntimeError):
    """The orders service did not accept the request."""


class OrdersClient:
    def __init__(self, http: httpx.Client, refund_path: str) -> None:
        self._http = http
        self._refund_path = refund_path

    @classmethod
    def from_env(cls) -> OrdersClient:
        """ORDERS_URL is the service's base URL; REFUND_PATH is a template with {order_id}."""
        return cls(httpx.Client(base_url=os.environ["ORDERS_URL"], timeout=10.0), os.environ["REFUND_PATH"])

    def refund_order(self, order_id: str) -> dict:
        """Ask the orders service to refund an order in full; returns the order it reports."""
        path = self._refund_path.format(order_id=order_id)
        response = self._http.post(path)
        if response.status_code != 200:
            raise OrdersServiceError(f"orders service answered {response.status_code} to POST {path}")
        return response.json()
