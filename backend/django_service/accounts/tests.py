import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from accounts.models import Role


class BootstrapAdminTests(TestCase):
    def test_bootstrap_creates_admin_with_hashed_password(self):
        password = "bootstrap-password"
        with patch.dict(
            os.environ,
            {
                "ADMIN_USERNAME": "bootstrap-admin",
                "ADMIN_PASSWORD": password,
            },
        ):
            call_command("bootstrap_admin", verbosity=0)

        user = get_user_model().objects.get(username="bootstrap-admin")
        self.assertEqual(user.role, Role.ADMIN)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertNotEqual(user.password, password)
        self.assertTrue(user.check_password(password))

    def test_bootstrap_rejects_duplicate_username(self):
        with patch.dict(
            os.environ,
            {
                "ADMIN_USERNAME": "duplicate-admin",
                "ADMIN_PASSWORD": "bootstrap-password",
            },
        ):
            call_command("bootstrap_admin", verbosity=0)
            with self.assertRaisesMessage(
                CommandError,
                "The administrator username already exists",
            ):
                call_command("bootstrap_admin", verbosity=0)
