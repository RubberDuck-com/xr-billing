"""HTTP API of the billing service."""

from __future__ import annotations

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from sqlalchemy import Engine

from billing import refunds
from billing.clients.orders import OrdersClient, OrdersServiceError
from billing.invoices import Invoice, InvoiceNotFound
from billing.jobs import run_invoicing

router = APIRouter()


def get_engine(request: Request) -> Engine:
    return request.app.state.engine


def get_orders_client(request: Request) -> OrdersClient:
    return request.app.state.orders_client


@router.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@router.post("/invoice-runs", status_code=201)
def start_invoice_run(engine: Engine = Depends(get_engine)) -> dict:
    """Run invoicing now and report the invoices issued."""
    issued = run_invoicing(engine)
    return {"invoiced": len(issued), "invoices": issued}


@router.post("/invoices/{invoice_id}/credit-note")
def issue_credit_note(
    invoice_id: str, engine: Engine = Depends(get_engine), orders: OrdersClient = Depends(get_orders_client)
) -> Invoice:
    """Refund the invoiced order through the orders service and mark the invoice refunded."""
    try:
        return refunds.refund_invoice(engine, orders, invoice_id)
    except InvoiceNotFound:
        raise HTTPException(status_code=404, detail="invoice not found") from None
    except OrdersServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None


def create_app(engine: Engine, orders_client: OrdersClient) -> FastAPI:
    app = FastAPI(title="billing")
    app.state.engine = engine
    app.state.orders_client = orders_client
    app.include_router(router)
    return app
