from functools import wraps

from ninja.errors import HttpError

from accounts.models import Role


def is_role_allowed(user, allowed_roles):
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if not getattr(user, "is_active", False):
        return False
    if not isinstance(allowed_roles, (list, tuple, set, frozenset)):
        return False
    if not allowed_roles or any(
        role not in Role.values for role in allowed_roles
    ):
        return False
    return user.role in allowed_roles


def require_roles(allowed_roles):
    def decorator(func):
        @wraps(func)
        def wrapper(request, *args, **kwargs):
            user = getattr(request, "auth", None) or getattr(request, "user", None)
            if user is None or not getattr(user, "is_authenticated", False):
                raise HttpError(401, "Authentication required")
            if not is_role_allowed(user, allowed_roles):
                raise HttpError(403, "Forbidden")
            return func(request, *args, **kwargs)

        wrapper.allowed_roles = allowed_roles
        return wrapper

    return decorator
