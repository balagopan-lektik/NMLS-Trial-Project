from rest_framework.permissions import BasePermission
from rest_framework.exceptions import NotAuthenticated

from accounts.models import Role


class ExplicitRolePermission(BasePermission):
    message = "Forbidden"

    def has_permission(self, request, view):
        user = request.user
        allowed_roles = getattr(view, "allowed_roles", None)
        if not user.is_authenticated:
            raise NotAuthenticated("Authentication required")
        if not user.is_active:
            return False
        if not isinstance(allowed_roles, (list, tuple, set, frozenset)):
            return False
        if not allowed_roles or any(
            role not in Role.values for role in allowed_roles
        ):
            return False
        return user.role in allowed_roles
