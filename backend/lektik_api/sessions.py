import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Response
from psycopg_pool import ConnectionPool

SESSION_COOKIE_NAME = "lektik_session"
SESSION_LIFETIME_SECONDS = 8 * 60 * 60


@dataclass(frozen=True)
class SessionCredentials:
    session_token: str
    csrf_token: str


@dataclass(frozen=True)
class SessionRecord:
    user_id: int | None
    csrf_token_hash: bytes
    expires_at: datetime


def _digest(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def create_session(
    pool: ConnectionPool,
    user_id: int | None = None,
) -> SessionCredentials:
    return rotate_session(pool, None, user_id)


def rotate_session(
    pool: ConnectionPool,
    old_session_token: str | None,
    user_id: int | None,
) -> SessionCredentials:
    session_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(
        seconds=SESSION_LIFETIME_SECONDS
    )

    with pool.connection() as connection:
        if old_session_token:
            connection.execute(
                "DELETE FROM fastapi_sessions WHERE session_token_hash = %s",
                (_digest(old_session_token),),
            )
        connection.execute(
            """
            INSERT INTO fastapi_sessions (
                session_token_hash, user_id, csrf_token_hash, expires_at
            )
            VALUES (%s, %s, %s, %s)
            """,
            (_digest(session_token), user_id, _digest(csrf_token), expires_at),
        )

    return SessionCredentials(session_token, csrf_token)


def get_session(
    pool: ConnectionPool,
    session_token: str | None,
) -> SessionRecord | None:
    if not session_token:
        return None

    with pool.connection() as connection:
        row = connection.execute(
            """
            SELECT user_id, csrf_token_hash, expires_at
            FROM fastapi_sessions
            WHERE session_token_hash = %s
              AND expires_at > CURRENT_TIMESTAMP
            """,
            (_digest(session_token),),
        ).fetchone()

    if row is None:
        return None
    return SessionRecord(
        user_id=row[0],
        csrf_token_hash=bytes(row[1]),
        expires_at=row[2],
    )


def rotate_csrf_token(
    pool: ConnectionPool,
    session_token: str | None,
) -> str | None:
    if not session_token:
        return None

    csrf_token = secrets.token_urlsafe(32)
    with pool.connection() as connection:
        result = connection.execute(
            """
            UPDATE fastapi_sessions
            SET csrf_token_hash = %s
            WHERE session_token_hash = %s
              AND expires_at > CURRENT_TIMESTAMP
            """,
            (_digest(csrf_token), _digest(session_token)),
        )

    if result.rowcount != 1:
        return None
    return csrf_token


def validate_csrf_token(
    pool: ConnectionPool,
    session_token: str | None,
    csrf_token: str | None,
) -> bool:
    session = get_session(pool, session_token)
    if session is None or not csrf_token:
        return False
    return hmac.compare_digest(session.csrf_token_hash, _digest(csrf_token))


def delete_session(pool: ConnectionPool, session_token: str | None) -> None:
    if not session_token:
        return

    with pool.connection() as connection:
        connection.execute(
            "DELETE FROM fastapi_sessions WHERE session_token_hash = %s",
            (_digest(session_token),),
        )


def set_session_cookie(
    response: Response,
    session_token: str,
    *,
    secure: bool,
) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_token,
        max_age=SESSION_LIFETIME_SECONDS,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response, *, secure: bool) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=secure,
        samesite="lax",
    )
