import os
from pathlib import Path

import pytest
from psycopg_pool import ConnectionPool


@pytest.fixture
def database_pool() -> ConnectionPool:
    database_url = os.environ.get("TEST_DATABASE_URL")
    if not database_url:
        pytest.fail("Set TEST_DATABASE_URL to the dedicated test database")

    pool = ConnectionPool(
        conninfo=database_url,
        min_size=1,
        max_size=2,
        open=True,
    )
    pool.wait()
    migration_path = (
        Path(__file__).resolve().parents[2]
        / "migrations"
        / "005_fastapi_sessions.sql"
    )
    migration = migration_path.read_text(encoding="utf-8")
    statements = (
        "\n".join(
            line for line in statement.splitlines()
            if not line.strip().startswith("--")
        ).strip()
        for statement in migration.split(";")
    )
    try:
        with pool.connection() as connection:
            for statement in statements:
                if statement:
                    connection.execute(statement)
        yield pool
    finally:
        pool.close()
