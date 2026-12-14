from pathlib import Path

import pytest
from sqlalchemy import create_engine

# The orders table is the orders service's: its schema comes from xr-orders (installed by requirements-test.txt).
from orders.db import migrate as migrate_orders

from billing.db import migrate as migrate_billing

ROOT = Path(__file__).resolve().parent.parent


def read_env_file(path: Path) -> dict[str, str]:
    config = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            key, _, value = line.partition("=")
            config[key.strip()] = value.strip()
    return config


@pytest.fixture
def deployment_config() -> dict[str, str]:
    """config/billing.env: the configuration docker-compose.yml gives billing, the same at base and head."""
    return read_env_file(ROOT / "config" / "billing.env")


@pytest.fixture
def engine(tmp_path):
    """A shared database with both services' tables, as in the compose stack (SQLite here, Postgres there)."""
    engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'xr.db'}")
    migrate_orders(engine)
    migrate_billing(engine)
    yield engine
    engine.dispose()
