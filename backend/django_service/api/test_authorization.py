from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from ninja.errors import HttpError
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Role
from api.authentication import CookieJWTAuth
from api.permissions import is_role_allowed, require_roles


User = get_user_model()


class CookieJWTAuthTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="cookie-auth-user",
            password="cookie-auth-password",
            role=Role.GENERAL,
        )
        self.access_token = str(RefreshToken.for_user(self.user).access_token)

    def authenticate(self):
        request = RequestFactory().get("/")
        request.COOKIES[settings.JWT_ACCESS_COOKIE_NAME] = self.access_token
        return CookieJWTAuth().authenticate(request, self.access_token)

    def test_authentication_loads_the_current_database_role(self):
        user = self.authenticate()
        self.assertEqual(user.role, Role.GENERAL)

        User.objects.filter(pk=self.user.pk).update(role=Role.INDIVIDUAL)

        updated_user = self.authenticate()
        self.assertEqual(updated_user.role, Role.INDIVIDUAL)
        self.assertFalse(is_role_allowed(updated_user, (Role.GENERAL,)))

    def test_authentication_rejects_inactive_accounts(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)

        with self.assertRaises(HttpError) as ctx:
            self.authenticate()
        self.assertEqual(ctx.exception.status_code, 401)


class ExplicitRolePermissionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="role-permission-user",
            password="role-permission-password",
            role=Role.GENERAL,
        )

    def test_permission_requires_an_explicit_allowed_role(self):
        self.assertFalse(is_role_allowed(self.user, None))
        self.assertFalse(is_role_allowed(self.user, ()))
        self.assertFalse(is_role_allowed(self.user, (Role.ADMIN,)))
        self.assertTrue(is_role_allowed(self.user, (Role.GENERAL,)))

        @require_roles(None)
        def unconfigured_view(request):
            raise AssertionError("Should not execute")

        request = RequestFactory().get("/")
        request.auth = self.user
        with self.assertRaises(HttpError) as ctx:
            unconfigured_view(request)
        self.assertEqual(ctx.exception.status_code, 403)

    def test_permission_rejects_unknown_role_and_invalid_policy(self):
        self.user.role = "unknown"
        self.assertFalse(
            is_role_allowed(self.user, (Role.GENERAL, Role.ADMIN))
        )

        self.user.role = Role.GENERAL
        self.assertFalse(
            is_role_allowed(self.user, (Role.GENERAL, "unknown"))
        )
