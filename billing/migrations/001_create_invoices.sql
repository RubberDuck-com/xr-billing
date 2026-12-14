-- The invoices table, owned by billing. One invoice per order (order_id is the orders service's id).
-- Portable SQL: runs on PostgreSQL (deployments) and SQLite (tests).
CREATE TABLE IF NOT EXISTS invoices (
    id           TEXT PRIMARY KEY,
    order_id     TEXT NOT NULL UNIQUE,
    customer_id  TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    currency     TEXT NOT NULL,
    issued_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    refunded_at  TIMESTAMP
);
