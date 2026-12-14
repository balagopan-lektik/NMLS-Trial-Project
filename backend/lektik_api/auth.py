import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from psycopg_pool import ConnectionPool

from lektik_api.authorization import AuthenticatedUser, get_authenticated_user
from lektik_api.config import session_cookie_is_secure
from lektik_api.database import get_db_pool
from lektik_api.sessions import (
    SESSION_COOKIE_NAME,
    clear_session_cookie,
    delete_session,
    rotate_session,
    set_session_cookie,
)

router = APIRouter(prefix="/api/auth", tags=["authentication"])


class Credentials(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: int
    username: str
    role: str


class LoginResponse(UserResponse):
    csrf_token: str


class MessageResponse(BaseModel):
    message: str


def _password_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(
        _password_bytes(password),
        bcrypt.gensalt(rounds=10),
    ).decode("ascii")


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return bcrypt.checkpw(
            _password_bytes(password),
            stored_hash.encode("ascii"),
        )
    except (UnicodeEncodeError, ValueError):
        return False


@router.post("/register", status_code=201, response_model=MessageResponse)
def register(
    credentials: Credentials,
    pool: ConnectionPool = Depends(get_db_pool),
) -> MessageResponse:
    if not credentials.username.strip() or not credentials.password:
        raise HTTPException(
            status_code=400,
            detail="Username and password are required",
        )

    password_hash = hash_password(credentials.password)
    with pool.connection() as connection:
        result = connection.execute(
            """
            INSERT INTO users (username_, password_, role)
            VALUES (%s, %s, 'general')
            ON CONFLICT (username_) DO NOTHING
            RETURNING id
            """,
            (credentials.username, password_hash),
        )
        inserted_user = result.fetchone()

    if inserted_user is None:
        raise HTTPException(
            status_code=409,
            detail="Username already exists. Please choose another one.",
        )
    return MessageResponse(message="Registration successful")


@router.post("/login", response_model=LoginResponse)
def login(
    credentials: Credentials,
    request: Request,
    response: Response,
    pool: ConnectionPool = Depends(get_db_pool),
) -> LoginResponse:
    with pool.connection() as connection:
        user = connection.execute(
            """
            SELECT id, username_, password_, role
            FROM users
            WHERE username_ = %s
            """,
            (credentials.username,),
        ).fetchone()

    if user is None or not verify_password(credentials.password, user[2]):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
        )

    old_session_token = request.cookies.get(SESSION_COOKIE_NAME)
    session = rotate_session(pool, old_session_token, user_id=user[0])
    set_session_cookie(
        response,
        session.session_token,
        secure=session_cookie_is_secure(),
    )
    return LoginResponse(
        id=user[0],
        username=user[1],
        role=user[3],
        csrf_token=session.csrf_token,
    )


@router.get("/me", response_model=UserResponse)
def current_user(
    user: AuthenticatedUser = Depends(get_authenticated_user),
) -> UserResponse:
    return UserResponse(id=user.id, username=user.username, role=user.role)


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    pool: ConnectionPool = Depends(get_db_pool),
) -> Response:
    delete_session(pool, request.cookies.get(SESSION_COOKIE_NAME))
    clear_session_cookie(
        response,
        secure=session_cookie_is_secure(),
    )
    response.status_code = 204
    return response
