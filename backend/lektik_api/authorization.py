from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, Response
from psycopg_pool import ConnectionPool

from lektik_api.config import session_cookie_is_secure
from lektik_api.database import get_db_pool
from lektik_api.sessions import (
    SESSION_COOKIE_NAME,
    clear_session_cookie,
    delete_session,
    get_session,
)

VALID_ROLES = frozenset({"admin", "general", "individual", "company"})


@dataclass(frozen=True)
class AuthenticatedUser:
    id: int
    username: str
    role: str


def get_authenticated_user(
    request: Request,
    response: Response,
    pool: ConnectionPool = Depends(get_db_pool),
) -> AuthenticatedUser:
    session_token = request.cookies.get(SESSION_COOKIE_NAME)
    session = get_session(pool, session_token)
    if session is None or session.user_id is None:
        raise HTTPException(status_code=401, detail="Authentication required")

    with pool.connection() as connection:
        user = connection.execute(
            """
            SELECT id, username_, role
            FROM users
            WHERE id = %s
            """,
            (session.user_id,),
        ).fetchone()

    if user is None:
        delete_session(pool, session_token)
        clear_session_cookie(response, secure=session_cookie_is_secure())
        raise HTTPException(status_code=401, detail="Authentication required")
    if user[2] not in VALID_ROLES:
        raise HTTPException(status_code=403, detail="Forbidden")

    return AuthenticatedUser(id=user[0], username=user[1], role=user[2])


def require_roles(*allowed_roles: str):
    allowed = frozenset(allowed_roles)
    configured = bool(allowed) and allowed.issubset(VALID_ROLES)

    def authorize(
        user: AuthenticatedUser = Depends(get_authenticated_user),
    ) -> AuthenticatedUser:
        if not configured or user.role not in allowed:
            raise HTTPException(status_code=403, detail="Forbidden")
        return user

    return authorize
