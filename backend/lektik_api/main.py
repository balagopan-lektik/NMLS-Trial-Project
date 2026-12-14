from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg_pool import ConnectionPool, PoolTimeout
from starlette.concurrency import run_in_threadpool

from lektik_api.config import (
    get_database_url,
    get_frontend_origins,
    session_cookie_is_secure,
)
from lektik_api.auth import router as auth_router
from lektik_api.entities import router as entities_router
from lektik_api.sessions import (
    SESSION_COOKIE_NAME,
    create_session,
    rotate_csrf_token,
    set_session_cookie,
    validate_csrf_token,
)


def create_app(
    *,
    database_url: str | None = None,
    pool: ConnectionPool | None = None,
) -> FastAPI:
    frontend_origins = get_frontend_origins()
    cookie_secure = session_cookie_is_secure()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if pool is not None:
            app.state.db_pool = pool
            yield
            return

        conninfo = database_url or get_database_url()
        with ConnectionPool(conninfo=conninfo, open=False) as database_pool:
            database_pool.wait()
            app.state.db_pool = database_pool
            yield

    app = FastAPI(title="Lektik API", lifespan=lifespan)
    app.include_router(auth_router)
    app.include_router(entities_router)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(frontend_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )

    @app.middleware("http")
    async def enforce_csrf(request: Request, call_next):
        if (
            request.url.path.startswith("/api/")
            and request.method in {"POST", "PUT", "PATCH", "DELETE"}
        ):
            origin = request.headers.get("origin")
            if origin not in frontend_origins:
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Request origin is not allowed"},
                )

            valid_csrf = await run_in_threadpool(
                validate_csrf_token,
                request.app.state.db_pool,
                request.cookies.get(SESSION_COOKIE_NAME),
                request.headers.get("x-csrf-token"),
            )
            if not valid_csrf:
                return JSONResponse(
                    status_code=403,
                    content={"detail": "CSRF validation failed"},
                )

        return await call_next(request)

    @app.get("/health")
    def health(request: Request) -> dict[str, str]:
        try:
            with request.app.state.db_pool.connection() as connection:
                connection.execute("SELECT 1")
        except (psycopg.Error, PoolTimeout) as error:
            raise HTTPException(
                status_code=503,
                detail={"status": "unavailable", "database": "unavailable"},
            ) from error
        return {"status": "ok"}

    @app.get("/api/auth/csrf")
    def get_csrf_token(request: Request, response: Response) -> dict[str, str]:
        pool = request.app.state.db_pool
        session_token = request.cookies.get(SESSION_COOKIE_NAME)
        csrf_token = rotate_csrf_token(pool, session_token)

        if csrf_token is None:
            credentials = create_session(pool)
            session_token = credentials.session_token
            csrf_token = credentials.csrf_token
            set_session_cookie(
                response,
                session_token,
                secure=cookie_secure,
            )

        return {"csrf_token": csrf_token}

    return app


app = create_app()
