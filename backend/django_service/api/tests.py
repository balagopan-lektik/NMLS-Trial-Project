from unittest.mock import patch
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.conf import settings
from django.db import OperationalError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Role

User = get_user_model()
FRONTEND_ORIGIN = "http://localhost:5173"


def fetch_csrf_token(client):
    response = client.get(
        "/api/auth/csrf",
        HTTP_ORIGIN=FRONTEND_ORIGIN,
    )
    return response.json()["csrf_token"]


def csrf_headers(token):
    return {
        "HTTP_ORIGIN": FRONTEND_ORIGIN,
        "HTTP_X_CSRF_TOKEN": token,
    }


class HealthCheckTests(TestCase):
    def test_health_check_reports_database_readiness(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    @patch("api.views.connection.cursor")
    def test_health_check_reports_database_failure(self, mock_cursor):
        mock_cursor.return_value.__enter__.return_value.execute.side_effect = (
            OperationalError("database unavailable")
        )

        response = self.client.get("/health")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {"status": "unavailable", "database": "unavailable"},
        )


class RegistrationTests(APITestCase):
    def setUp(self):
        self.csrf_token = fetch_csrf_token(self.client)

    def test_registration_ignores_requested_role_and_hashes_password(self):
        password = "registration-password"

        response = self.client.post(
            "/api/auth/register",
            {
                "username": "registered-user",
                "password": password,
                "role": Role.ADMIN,
            },
            format="json",
            **csrf_headers(self.csrf_token),
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {"message": "Registration successful"})
        user = User.objects.get(username="registered-user")
        self.assertEqual(user.role, Role.GENERAL)
        self.assertNotEqual(user.password, password)
        self.assertTrue(user.check_password(password))

    def test_registration_rejects_duplicate_username(self):
        User.objects.create_user(
            username="existing-user",
            password="original-password",
            role=Role.INDIVIDUAL,
        )

        response = self.client.post(
            "/api/auth/register",
            {
                "username": "existing-user",
                "password": "replacement-password",
                "role": Role.ADMIN,
            },
            format="json",
            **csrf_headers(self.csrf_token),
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.json(),
            {"detail": "Username already exists. Please choose another one."},
        )
        user = User.objects.get(username="existing-user")
        self.assertEqual(user.role, Role.INDIVIDUAL)
        self.assertTrue(user.check_password("original-password"))

    def test_registration_rejects_blank_credentials(self):
        response = self.client.post(
            "/api/auth/register",
            {"username": "  ", "password": ""},
            format="json",
            **csrf_headers(self.csrf_token),
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json(),
            {"detail": "Username and password are required"},
        )


@override_settings(JWT_COOKIE_SECURE=False)
class JWTEndpointTests(APITestCase):
    def setUp(self):
        self.csrf_token = fetch_csrf_token(self.client)
        self.password = "correct-password"
        self.user = User.objects.create_user(
            username="jwt-test-user",
            password=self.password,
            role=Role.GENERAL,
        )

    def test_current_user_returns_database_account_for_access_cookie(self):
        login = self.client.post(
            "/api/auth/login",
            {"username": self.user.username, "password": self.password},
            format="json",
            **csrf_headers(self.csrf_token),
        )
        self.client.cookies[settings.JWT_ACCESS_COOKIE_NAME] = login.cookies[
            settings.JWT_ACCESS_COOKIE_NAME
        ].value

        response = self.client.get("/api/auth/me")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "id": self.user.pk,
                "username": self.user.username,
                "role": self.user.role,
            },
        )

    def test_login_sets_http_only_jwt_cookies_without_returning_tokens(self):
        response = self.client.post(
            "/api/auth/login",
            {"username": self.user.username, "password": self.password},
            format="json",
            **csrf_headers(self.csrf_token),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {
                "id": response.json()["id"],
                "username": response.json()["username"],
                "role": response.json()["role"],
            },
            {
                "id": self.user.pk,
                "username": self.user.username,
                "role": Role.GENERAL,
            },
        )
        self.assertNotIn("access", response.json())
        self.assertNotIn("refresh", response.json())
        for cookie_name in (
            settings.JWT_ACCESS_COOKIE_NAME,
            settings.JWT_REFRESH_COOKIE_NAME,
        ):
            cookie = response.cookies[cookie_name]
            self.assertTrue(cookie["httponly"])
            self.assertEqual(cookie["samesite"], "Lax")
            self.assertFalse(cookie["secure"])

    def test_login_failure_is_generic_for_unknown_and_incorrect_credentials(self):
        unknown = self.client.post(
            "/api/auth/login",
            {"username": "not-a-user", "password": self.password},
            format="json",
            **csrf_headers(self.csrf_token),
        )
        incorrect = self.client.post(
            "/api/auth/login",
            {"username": self.user.username, "password": "wrong-password"},
            format="json",
            **csrf_headers(self.csrf_token),
        )

        self.assertEqual(unknown.status_code, 401)
        self.assertEqual(unknown.json(), incorrect.json())
        self.assertEqual(
            unknown.json(),
            {"detail": "Invalid username or password"},
        )

    def test_refresh_rotates_and_blacklists_previous_token(self):
        login = self.client.post(
            "/api/auth/login",
            {"username": self.user.username, "password": self.password},
            format="json",
            **csrf_headers(self.csrf_token),
        )
        old_refresh = login.cookies[settings.JWT_REFRESH_COOKIE_NAME].value

        response = self.client.post(
            "/api/auth/refresh",
            {},
            format="json",
            **csrf_headers(self.csrf_token),
        )

        self.assertEqual(response.status_code, 200)
        new_refresh = response.cookies[settings.JWT_REFRESH_COOKIE_NAME].value
        self.assertNotEqual(old_refresh, new_refresh)
        with self.assertRaises(TokenError):
            RefreshToken(old_refresh)
        self.assertNotIn("access", response.json())
        self.assertNotIn("refresh", response.json())

        self.client.cookies[settings.JWT_REFRESH_COOKIE_NAME] = old_refresh
        replay = self.client.post(
            "/api/auth/refresh",
            {},
            format="json",
            **csrf_headers(self.csrf_token),
        )

        self.assertEqual(replay.status_code, 401)
        self.assertNotIn(settings.JWT_ACCESS_COOKIE_NAME, replay.cookies)

    def test_refresh_rejects_expired_or_malformed_tokens(self):
        expired = RefreshToken.for_user(self.user)
        expired.set_exp(lifetime=timedelta(seconds=-1))
        self.client.cookies[settings.JWT_REFRESH_COOKIE_NAME] = str(expired)
        expired_response = self.client.post(
            "/api/auth/refresh",
            {},
            format="json",
            **csrf_headers(self.csrf_token),
        )

        self.client.cookies[settings.JWT_REFRESH_COOKIE_NAME] = "malformed"
        malformed_response = self.client.post(
            "/api/auth/refresh",
            {},
            format="json",
            **csrf_headers(self.csrf_token),
        )

        self.assertIn(expired_response.status_code, {400, 401})
        self.assertIn(malformed_response.status_code, {400, 401})
        self.assertNotIn(
            settings.JWT_ACCESS_COOKIE_NAME,
            expired_response.cookies,
        )
        self.assertNotIn(
            settings.JWT_REFRESH_COOKIE_NAME,
            malformed_response.cookies,
        )

    def test_refresh_rejects_missing_cookie_without_setting_auth_cookies(self):
        response = self.client.post(
            "/api/auth/refresh",
            {},
            format="json",
            **csrf_headers(self.csrf_token),
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.json(),
            {
                "detail": "Refresh token is required",
                "code": "token_not_valid",
            },
        )
        self.assertNotIn(settings.JWT_ACCESS_COOKIE_NAME, response.cookies)
        self.assertNotIn(settings.JWT_REFRESH_COOKIE_NAME, response.cookies)

    def test_logout_blacklists_refresh_token_and_clears_cookies(self):
        login = self.client.post(
            "/api/auth/login",
            {"username": self.user.username, "password": self.password},
            format="json",
            **csrf_headers(self.csrf_token),
        )
        old_refresh = login.cookies[settings.JWT_REFRESH_COOKIE_NAME].value

        response = self.client.post(
            "/api/auth/logout",
            {},
            format="json",
            **csrf_headers(self.csrf_token),
        )

        self.assertEqual(response.status_code, 204)
        self.assertEqual(
            response.cookies[settings.JWT_ACCESS_COOKIE_NAME]["max-age"],
            0,
        )
        self.assertEqual(
            response.cookies[settings.JWT_REFRESH_COOKIE_NAME]["max-age"],
            0,
        )
        with self.assertRaises(TokenError):
            RefreshToken(old_refresh)
        self.client.cookies[settings.JWT_REFRESH_COOKIE_NAME] = old_refresh
        replay = self.client.post(
            "/api/auth/refresh",
            {},
            format="json",
            **csrf_headers(self.csrf_token),
        )
        self.assertEqual(replay.status_code, 401)


class ApiCsrfTests(APITestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)

    def test_api_mutations_require_csrf_and_an_allowed_origin(self):
        token = fetch_csrf_token(self.client)
        registration_data = {
            "username": "csrf-protected-user",
            "password": "csrf-test-password",
        }

        missing_token = self.client.post(
            "/api/auth/register",
            registration_data,
            format="json",
            HTTP_ORIGIN=FRONTEND_ORIGIN,
        )
        invalid_token = self.client.post(
            "/api/auth/register",
            registration_data,
            format="json",
            **csrf_headers("invalid-token"),
        )
        untrusted_origin = self.client.post(
            "/api/auth/register",
            registration_data,
            format="json",
            HTTP_ORIGIN="https://attacker.example",
            HTTP_X_CSRF_TOKEN=token,
        )
        allowed_request = self.client.post(
            "/api/auth/register",
            registration_data,
            format="json",
            **csrf_headers(token),
        )

        self.assertEqual(missing_token.status_code, 403)
        self.assertEqual(missing_token.json(), {"detail": "CSRF validation failed"})
        self.assertEqual(invalid_token.status_code, 403)
        self.assertEqual(untrusted_origin.status_code, 403)
        self.assertEqual(
            untrusted_origin.json(),
            {"detail": "Request origin is not allowed"},
        )
        self.assertEqual(allowed_request.status_code, 201)
        self.assertTrue(User.objects.filter(username="csrf-protected-user").exists())

    @override_settings(JWT_COOKIE_SECURE=True, CSRF_COOKIE_SECURE=True)
    def test_authentication_and_csrf_cookies_are_secure_when_configured(self):
        user = User.objects.create_user(
            username="secure-cookie-user",
            password="secure-cookie-password",
            role=Role.GENERAL,
        )
        token = fetch_csrf_token(self.client)

        response = self.client.post(
            "/api/auth/login",
            {"username": user.username, "password": "secure-cookie-password"},
            format="json",
            **csrf_headers(token),
        )

        self.assertEqual(response.status_code, 200)
        for cookie_name in (
            settings.JWT_ACCESS_COOKIE_NAME,
            settings.JWT_REFRESH_COOKIE_NAME,
        ):
            self.assertTrue(response.cookies[cookie_name]["secure"])
        self.assertTrue(self.client.cookies[settings.CSRF_COOKIE_NAME]["secure"])
