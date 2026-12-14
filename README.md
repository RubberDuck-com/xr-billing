# xr-billing

The billing service of the `xr` two-repo fixture. It depends on [`xr-orders`](https://github.com/RubberDuck-com/xr-orders)
in two ways, and neither shows up as an import in billing's application code:

| Boundary | Where billing uses it | How |
|---|---|---|
| column `orders.status` (value `'paid'`) | `billing/invoices.py` `unbilled_orders` | plain SQL, `WHERE status = 'paid'`, on the shared database |
| route `POST /orders/{order_id}/refund` | `billing/clients/orders.py` `OrdersClient.refund_order` | HTTP, path taken from `REFUND_PATH` at runtime |

Call paths to the entry points:

- `billing.api.start_invoice_run` (`POST /invoice-runs`) → `billing.jobs.run_invoicing` → `billing.invoices.unbilled_orders`
- `billing.api.issue_credit_note` (`POST /invoices/{invoice_id}/credit-note`) → `billing.refunds.refund_invoice` →
  `billing.clients.orders.OrdersClient.refund_order`

The refund route is not written anywhere in billing's Python code. It is deployment configuration
(`config/billing.env`), so a static reader of the code cannot tell which route billing calls. That is the fixture's
"missing link" case.

## How the cross-repo dependency is tested

Billing's tests come in two kinds.

- **Unit tests** (`test_invoices.py`, `test_api.py`, `test_orders_client.py`) insert `orders` rows themselves with
  the status billing expects and stub the orders HTTP API. They check billing's logic. If the orders service changes
  what it writes, they keep passing.
- **Cross-repo tests** (`tests/test_cross_repo.py`) run billing against the real orders code. `xr-orders` is
  installed as a test dependency at a pinned commit (`requirements-test.txt`). The tests create the `orders` table
  with xr-orders' own migrations and pay an order through xr-orders' own `mark_paid`. The refund goes through
  xr-orders' own routes, at the path in `config/billing.env`. Nothing on the orders side is mocked, so these tests
  show what billing does with whatever xr-orders does at the installed commit:
  - `test_order_paid_by_orders_service_is_invoiced`: an order the orders service marks as paid is invoiced.
  - `test_refund_requested_by_billing_is_applied_by_orders_service`: a credit note refunds the order in the orders
    service.

The pin in `requirements-test.txt` is the xr-orders commit that billing is verified against. Selecting a different
xr-orders commit is the only thing that changes between a base run and a head run. Billing's code, its tests and
its configuration stay the same.

Everything runs offline once installed. The tests use SQLite and in-process HTTP, and use no random values in what
they assert. Two runs of the same commit give the same result.

## Run the tests (base)

Python 3.12.

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e . -r requirements-test.txt
pytest -q
```

## Run them against another xr-orders commit (head)

Install that commit over the pinned one, run the tests, and put the pin back:

```sh
ORDERS_REF=<xr-orders commit or branch>
pip install --force-reinstall --no-deps "xr-orders @ https://github.com/RubberDuck-com/xr-orders/archive/$ORDERS_REF.tar.gz"
pytest -q
pip install --force-reinstall --no-deps -r requirements-test.txt   # back to the pin
```

For example, with `ORDERS_REF=8b01c6a02318c8ce1c3e194ed063dfece85fa9cc`, the head of
[xr-orders PR #1](https://github.com/RubberDuck-com/xr-orders/pull/1), which renames `paid` to `settled` and moves the
route to `/orders/{order_id}/refunds`, both cross-repo tests fail and every other test passes:

```
FAILED tests/test_cross_repo.py::test_order_paid_by_orders_service_is_invoiced
    assert [] == ['ord_1001']
FAILED tests/test_cross_repo.py::test_refund_requested_by_billing_is_applied_by_orders_service
    assert 502 == 200
2 failed, 12 passed, 2 skipped
```

Invoicing silently picks up nothing, and the refund call gets a 404 from the orders service, which billing reports
as a 502. Neither is a crash.

## Run the stack (Docker Compose)

`docker-compose.yml` runs Postgres, the orders service (xr-orders at `ORDERS_REF`, installed from its GitHub archive
by `docker/orders.Dockerfile`), and billing built from this checkout with `config/billing.env`. `ORDERS_REF` defaults
to the pinned base commit.

```sh
docker compose up -d --build                    # base
docker compose run --rm tests                   # billing's tests, including the e2e tests over HTTP and Postgres
docker compose down -v

ORDERS_REF=<xr-orders commit> docker compose up -d --build   # head, same configuration
ORDERS_REF=<xr-orders commit> docker compose run --rm tests
docker compose down -v
```

At the base commit all 16 tests pass. At PR #1's head, the two cross-repo tests and the two e2e tests fail.
`POST /invoice-runs` answers `{"invoiced": 0, "invoices": []}`, and billing's refund call gets a 404.

Ports: orders on `localhost:8001`, billing on `localhost:8002`. `POST localhost:8002/invoice-runs` runs invoicing.
The `tests` service installs xr-orders at the same `ORDERS_REF` as the running orders service. Use full commit SHAs:
Docker caches builds by `ORDERS_REF`, so a branch name can go stale.
