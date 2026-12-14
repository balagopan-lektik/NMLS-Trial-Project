from uuid import uuid4

import bcrypt
from fastapi import Depends
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from lektik_api.authorization import (
    AuthenticatedUser,
    get_authenticated_user,
    require_roles,
)
from lektik_api.main import create_app
from lektik_api.sessions import SESSION_COOKIE_NAME, delete_session

FRONTEND_ORIGIN = "http://localhost:5173"


def test_authorization_uses_current_role_and_denies_unconfigured_operations(
    database_pool: ConnectionPool,
    monkeypatch,
) -> None:
    monkeypatch.setenv("FRONTEND_ORIGINS", FRONTEND_ORIGIN)
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    app = create_app(pool=database_pool)
    username = f"authz_{uuid4().hex}"
    password = "authorization-test-password"
    session_token = None

    def admin_only(
        user: AuthenticatedUser = Depends(require_roles("admin")),
    ) -> dict[str, int | str]:
        return {"id": user.id, "role": user.role}

    def unconfigured() -> dict[str, bool]:
        return {"allowed": True}

    app.add_api_route("/api/test/admin", admin_only, methods=["GET"])
    app.add_api_route(
        "/api/test/unconfigured",
        unconfigured,
        methods=["GET"],
        dependencies=[Depends(require_roles())],
    )

    with database_pool.connection() as connection:
        connection.execute(
            """
            INSERT INTO users (username_, password_, role)
            VALUES (%s, %s, 'general')
            """,
            (
                username,
                bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode(),
            ),
        )

    with TestClient(app) as client:
        try:
            assert client.get("/api/test/admin").status_code == 401
            csrf_response = client.get(
                "/api/auth/csrf",
                headers={"Origin": FRONTEND_ORIGIN},
            )
            login_response = client.post(
                "/api/auth/login",
                headers={
                    "Origin": FRONTEND_ORIGIN,
                    "X-CSRF-Token": csrf_response.json()["csrf_token"],
                },
                json={"username": username, "password": password},
            )
            assert login_response.status_code == 200
            session_token = client.cookies.get(SESSION_COOKIE_NAME)

            assert client.get("/api/test/admin").status_code == 403
            assert client.get("/api/test/unconfigured").status_code == 403

            with database_pool.connection() as connection:
                user_id = connection.execute(
                    "SELECT id FROM users WHERE username_ = %s",
                    (username,),
                ).fetchone()[0]
                connection.execute(
                    "UPDATE users SET role = 'admin' WHERE id = %s",
                    (user_id,),
                )
            allowed = client.get("/api/test/admin")
            assert allowed.status_code == 200
            assert allowed.json() == {"id": user_id, "role": "admin"}

            with database_pool.connection() as connection:
                connection.execute(
                    "UPDATE users SET role = 'general' WHERE id = %s",
                    (user_id,),
                )
            assert client.get("/api/test/admin").status_code == 403
        finally:
            delete_session(database_pool, session_token)
            with database_pool.connection() as connection:
                connection.execute(
                    "DELETE FROM users WHERE username_ = %s",
                    (username,),
                )


def test_unknown_stored_role_is_denied(
    database_pool: ConnectionPool,
    monkeypatch,
) -> None:
    monkeypatch.setenv("FRONTEND_ORIGINS", FRONTEND_ORIGIN)
    app = create_app(pool=database_pool)

    def admin_only(
        user: AuthenticatedUser = Depends(require_roles("admin")),
    ) -> dict[str, int | str]:
        return {"id": user.id, "role": user.role}

    app.add_api_route("/api/test/admin", admin_only, methods=["GET"])
    app.dependency_overrides[get_authenticated_user] = lambda: AuthenticatedUser(
        id=1,
        username="unknown-role-test",
        role="unrecognized",
    )
    try:
        with TestClient(app) as client:
            assert client.get("/api/test/admin").status_code == 403
    finally:
        app.dependency_overrides.clear()
