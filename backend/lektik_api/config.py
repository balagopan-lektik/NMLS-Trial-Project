import os


def get_database_url() -> str:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL must be set")
    return database_url


def get_frontend_origins() -> tuple[str, ...]:
    configured_origins = os.environ.get(
        "FRONTEND_ORIGINS",
        "http://localhost:5173",
    )
    origins = tuple(
        origin.strip()
        for origin in configured_origins.split(",")
        if origin.strip()
    )
    if not origins or "*" in origins:
        raise RuntimeError("FRONTEND_ORIGINS must contain explicit origins")
    return origins


def session_cookie_is_secure() -> bool:
    configured_value = os.environ.get("SESSION_COOKIE_SECURE")
    if configured_value is not None:
        normalized_value = configured_value.strip().lower()
        if normalized_value not in {"true", "false"}:
            raise RuntimeError("SESSION_COOKIE_SECURE must be true or false")
        return normalized_value == "true"

    return os.environ.get("ENVIRONMENT", "").strip().lower() == "production"
