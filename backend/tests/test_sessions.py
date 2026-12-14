import hashlib
import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from lektik_api.main import create_app
from lektik_api.sessions import (
    SESSION_COOKIE_NAME,
    create_session,
    delete_session,
    get_session,
    rotate_session,
    validate_csrf_token,
)

FRONTEND_ORIGIN = "http://localhost:5173"


def test_sessions_persist_and_rotation_invalidates_previous_token(
    database_pool: ConnectionPool,
) -> None:
    original = create_session(database_pool)
    replacement = None

    try:
        assert get_session(database_pool, original.session_token) is not None
        replacement = rotate_session(
            database_pool,
            original.session_token,
            user_id=None,
        )

        assert get_session(database_pool, original.session_token) is None
        assert get_session(database_pool, replacement.session_token) is not None
        with database_pool.connection() as connection:
            stored_token = connection.execute(
                """
                SELECT session_token_hash
                FROM fastapi_sessions
                WHERE session_token_hash = %s
                """,
                (hashlib.sha256(replacement.session_token.encode()).digest(),),
            ).fetchone()
        assert stored_token is not None
        assert stored_token[0] != replacement.session_token.encode()
    finally:
        delete_session(database_pool, original.session_token)
        if replacement is not None:
            delete_session(database_pool, replacement.session_token)


def test_expired_session_is_not_recognized(database_pool: ConnectionPool) -> None:
    credentials = create_session(database_pool)

    try:
        token_hash = hashlib.sha256(credentials.session_token.encode()).digest()
        with database_pool.connection() as connection:
            connection.execute(
                """
                UPDATE fastapi_sessions
                SET expires_at = CURRENT_TIMESTAMP - INTERVAL '1 second'
                WHERE session_token_hash = %s
                """,
                (token_hash,),
            )

        assert get_session(database_pool, credentials.session_token) is None
        assert not validate_csrf_token(
            database_pool,
            credentials.session_token,
            credentials.csrf_token,
        )
    finally:
        delete_session(database_pool, credentials.session_token)


def test_csrf_requires_allowed_origin_and_valid_session_token(
    database_pool: ConnectionPool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FRONTEND_ORIGINS", FRONTEND_ORIGIN)
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    app = create_app(pool=database_pool)
    mutations: list[bool] = []
    app.add_api_route(
        "/api/test-mutation",
        lambda: mutations.append(True) or {"updated": True},
        methods=["POST"],
    )

    session_token = None
    with TestClient(app) as client:
        try:
            csrf_response = client.get(
                "/api/auth/csrf",
                headers={"Origin": FRONTEND_ORIGIN},
            )
            assert csrf_response.status_code == 200
            csrf_token = csrf_response.json()["csrf_token"]
            session_token = client.cookies.get(SESSION_COOKIE_NAME)
            assert session_token
            assert "httponly" in csrf_response.headers["set-cookie"].lower()
            assert "samesite=lax" in csrf_response.headers["set-cookie"].lower()

            missing_token = client.post(
                "/api/test-mutation",
                headers={"Origin": FRONTEND_ORIGIN},
            )
            assert missing_token.status_code == 403

            invalid_origin = client.post(
                "/api/test-mutation",
                headers={
                    "Origin": "http://untrusted.example",
                    "X-CSRF-Token": csrf_token,
                },
            )
            assert invalid_origin.status_code == 403

            valid_request = client.post(
                "/api/test-mutation",
                headers={
                    "Origin": FRONTEND_ORIGIN,
                    "X-CSRF-Token": csrf_token,
                },
            )
            assert valid_request.status_code == 200
            assert valid_request.json() == {"updated": True}
            assert mutations == [True]
            assert session_token
            assert get_session(database_pool, session_token) is not None
        finally:
            delete_session(database_pool, session_token)


def test_cors_preflight_allows_only_configured_frontend(
    database_pool: ConnectionPool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FRONTEND_ORIGINS", FRONTEND_ORIGIN)
    app = create_app(pool=database_pool)

    with TestClient(app) as client:
        allowed = client.options(
            "/api/auth/csrf",
            headers={
                "Origin": FRONTEND_ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "x-csrf-token",
            },
        )
        denied = client.options(
            "/api/auth/csrf",
            headers={
                "Origin": "http://untrusted.example",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "x-csrf-token",
            },
        )

    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == FRONTEND_ORIGIN
    assert "access-control-allow-origin" not in denied.headers
