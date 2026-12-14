"""ASGI entry point: uvicorn billing.asgi:app (needs DATABASE_URL, ORDERS_URL and REFUND_PATH)."""

from billing.api import create_app
from billing.clients.orders import OrdersClient
from billing.db import engine_from_env, migrate

engine = engine_from_env()
migrate(engine)
app = create_app(engine, OrdersClient.from_env())
