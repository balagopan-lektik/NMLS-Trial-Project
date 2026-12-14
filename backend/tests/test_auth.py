from uuid import uuid4

import bcrypt
import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from lektik_api.admin_seed import seed_admin
from lektik_api.main import create_app
from lektik_api.sessions import SESSION_COOKIE_NAME, delete_session

FRONTEND_ORIGIN = "http://localhost:5173"


def csrf_headers(token: str) -> dict[str, str]:
    return {
        "Origin": FRONTEND_ORIGIN,
        "X-CSRF-Token": token,
    }


def test_registration_assigns_general_and_login_failures_are_generic(
    database_pool: ConnectionPool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FRONTEND_ORIGINS", FRONTEND_ORIGIN)
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    app = create_app(pool=database_pool)
    username = f"auth_registration_{uuid4().hex}"
    password = "registration-password"
    session_token = None

    with TestClient(app) as client:
        try:
            csrf_response = client.get(
                "/api/auth/csrf",
                headers={"Origin": FRONTEND_ORIGIN},
            )
            csrf_token = csrf_response.json()["csrf_token"]
            session_token = client.cookies.get(SESSION_COOKIE_NAME)

            registration = client.post(
                "/api/auth/register",
                headers=csrf_headers(csrf_token),
                json={
                    "username": username,
                    "password": password,
                    "role": "admin",
                },
            )
            assert registration.status_code == 201

            duplicate = client.post(
                "/api/auth/register",
                headers=csrf_headers(csrf_token),
                json={"username": username, "password": "other-password"},
            )
            assert duplicate.status_code == 409

            with database_pool.connection() as connection:
                user = connection.execute(
                    """
                    SELECT role, password_
                    FROM users
                    WHERE username_ = %s
                    """,
                    (username,),
                ).fetchone()
            assert user is not None
            assert user[0] == "general"
            assert bcrypt.checkpw(password.encode(), user[1].encode())

            unknown_user = client.post(
                "/api/auth/login",
                headers=csrf_headers(csrf_token),
                json={"username": f"{username}_unknown", "password": password},
            )
            wrong_password = client.post(
                "/api/auth/login",
                headers=csrf_headers(csrf_token),
                json={"username": username, "password": "incorrect-password"},
            )
            assert unknown_user.status_code == wrong_password.status_code == 401
            assert unknown_user.json() == wrong_password.json()
        finally:
            delete_session(database_pool, session_token)
            with database_pool.connection() as connection:
                connection.execute(
                    "DELETE FROM users WHERE username_ = %s",
                    (username,),
                )


def test_login_rotates_session_logout_invalidates_it_and_me_reads_user(
    database_pool: ConnectionPool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FRONTEND_ORIGINS", FRONTEND_ORIGIN)
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    app = create_app(pool=database_pool)
    username = f"auth_session_{uuid4().hex}"
    password = "login-test-password"
    session_token = None
    old_session_token = None

    with database_pool.connection() as connection:
        connection.execute(
            """
            INSERT INTO users (username_, password_, role)
            VALUES (%s, %s, 'general')
            ON CONFLICT (username_) DO NOTHING
            """,
            (username, bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()),
        )

    with TestClient(app) as client:
        try:
            csrf_response = client.get(
                "/api/auth/csrf",
                headers={"Origin": FRONTEND_ORIGIN},
            )
            old_csrf_token = csrf_response.json()["csrf_token"]
            old_session_token = client.cookies.get(SESSION_COOKIE_NAME)
            assert old_session_token

            login = client.post(
                "/api/auth/login",
                headers=csrf_headers(old_csrf_token),
                json={"username": username, "password": password},
            )
            assert login.status_code == 200
            login_data = login.json()
            session_token = client.cookies.get(SESSION_COOKIE_NAME)
            assert session_token
            assert session_token != old_session_token

            current_user = client.get("/api/auth/me")
            assert current_user.status_code == 200
            assert current_user.json() == {
                "id": login_data["id"],
                "username": username,
                "role": "general",
            }

            logout = client.post(
                "/api/auth/logout",
                headers=csrf_headers(login_data["csrf_token"]),
            )
            assert logout.status_code == 204
            assert client.get("/api/auth/me").status_code == 401
        finally:
            delete_session(database_pool, old_session_token)
            delete_session(database_pool, session_token)
            with database_pool.connection() as connection:
                connection.execute(
                    "DELETE FROM users WHERE username_ = %s",
                    (username,),
                )


def test_admin_seed_stores_bcrypt_hash_and_rejects_duplicate(
    database_pool: ConnectionPool,
) -> None:
    username = f"auth_seed_admin_{uuid4().hex}"
    password = "seed-admin-password"
    try:
        admin_id = seed_admin(database_pool, username, password)
        with database_pool.connection() as connection:
            row = connection.execute(
                "SELECT id, role, password_ FROM users WHERE username_ = %s",
                (username,),
            ).fetchone()

        assert row is not None
        assert row[0] == admin_id
        assert row[1] == "admin"
        assert row[2] != password
        assert bcrypt.checkpw(password.encode(), row[2].encode())
        with pytest.raises(ValueError, match="already exists"):
            seed_admin(database_pool, username, password)
    finally:
        with database_pool.connection() as connection:
            connection.execute(
                "DELETE FROM users WHERE username_ = %s",
                (username,),
            )
