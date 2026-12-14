import os

from psycopg_pool import ConnectionPool

from lektik_api.auth import hash_password
from lektik_api.config import get_database_url


def seed_admin(
    pool: ConnectionPool,
    username: str,
    password: str,
) -> int:
    if not username.strip() or not password:
        raise ValueError("ADMIN_USERNAME and ADMIN_PASSWORD are required")

    password_hash = hash_password(password)
    with pool.connection() as connection:
        result = connection.execute(
            """
            INSERT INTO users (username_, password_, role)
            VALUES (%s, %s, 'admin')
            ON CONFLICT (username_) DO NOTHING
            RETURNING id
            """,
            (username, password_hash),
        )
        row = result.fetchone()

    if row is None:
        raise ValueError("The administrator username already exists")
    return row[0]


def main() -> None:
    username = os.environ.get("ADMIN_USERNAME")
    password = os.environ.get("ADMIN_PASSWORD")
    if username is None or password is None:
        raise SystemExit("Set ADMIN_USERNAME and ADMIN_PASSWORD in the environment")

    with ConnectionPool(conninfo=get_database_url(), open=False) as pool:
        admin_id = seed_admin(pool, username, password)
    print(f"Administrator account created with id {admin_id}")


if __name__ == "__main__":
    main()
