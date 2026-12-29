"""The checked-in env file has the settings the stack needs."""

from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config"


def _env(name):
    values = {}
    for line in (CONFIG / f"{name}.env").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def test_billing_env_has_a_database_url():
    assert "DATABASE_URL" in _env("billing")
