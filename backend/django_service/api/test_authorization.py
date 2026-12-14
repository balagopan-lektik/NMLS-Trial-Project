from types import SimpleNamespace

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Role
from api.authentication import CookieJWTAuthentication
from api.permissions import ExplicitRolePermission


User = get_user_model()


class CookieJWTAuthenticationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="cookie-auth-user",
            password="cookie-auth-password",
            role=Role.GENERAL,
        )
        self.access_token = str(RefreshToken.for_user(self.user).access_token)

    def authenticate(self):
        raw_request = APIRequestFactory().get("/")
        raw_request.COOKIES[settings.JWT_ACCESS_COOKIE_NAME] = self.access_token
        return CookieJWTAuthentication().authenticate(Request(raw_request))

    def test_authentication_loads_the_current_database_role(self):
        user, _ = self.authenticate()
        self.assertEqual(user.role, Role.GENERAL)

        User.objects.filter(pk=self.user.pk).update(role=Role.INDIVIDUAL)

        updated_user, _ = self.authenticate()
        self.assertEqual(updated_user.role, Role.INDIVIDUAL)
        request = Request(APIRequestFactory().get("/"))
        request.user = updated_user
        self.assertFalse(
            ExplicitRolePermission().has_permission(
                request,
                SimpleNamespace(allowed_roles=(Role.GENERAL,)),
            )
        )

    def test_authentication_rejects_inactive_accounts(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)

        with self.assertRaises(AuthenticationFailed):
            self.authenticate()


class ExplicitRolePermissionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="role-permission-user",
            password="role-permission-password",
            role=Role.GENERAL,
        )
        self.request = Request(APIRequestFactory().get("/"))
        self.request.user = self.user
        self.permission = ExplicitRolePermission()

    def test_permission_requires_an_explicit_allowed_role(self):
        self.assertFalse(
            self.permission.has_permission(self.request, SimpleNamespace())
        )
        self.assertFalse(
            self.permission.has_permission(
                self.request,
                SimpleNamespace(allowed_roles=(Role.ADMIN,)),
            )
        )
        self.assertTrue(
            self.permission.has_permission(
                self.request,
                SimpleNamespace(allowed_roles=(Role.GENERAL,)),
            )
        )

    def test_permission_rejects_unknown_role_and_invalid_policy(self):
        self.user.role = "unknown"
        self.assertFalse(
            self.permission.has_permission(
                self.request,
                SimpleNamespace(allowed_roles=(Role.GENERAL, Role.ADMIN)),
            )
        )

        self.user.role = Role.GENERAL
        self.assertFalse(
            self.permission.has_permission(
                self.request,
                SimpleNamespace(allowed_roles=(Role.GENERAL, "unknown")),
            )
        )
