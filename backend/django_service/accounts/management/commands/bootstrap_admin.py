import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction


class Command(BaseCommand):
    help = "Create the initial administrator from environment credentials."

    def handle(self, *args, **options):
        username = os.environ.get("ADMIN_USERNAME")
        password = os.environ.get("ADMIN_PASSWORD")
        if not username or not username.strip() or not password:
            raise CommandError(
                "Set ADMIN_USERNAME and ADMIN_PASSWORD in the environment"
            )

        user_model = get_user_model()
        if user_model.objects.filter(username=username).exists():
            raise CommandError("The administrator username already exists")

        try:
            with transaction.atomic():
                user_model.objects.create_superuser(
                    username=username,
                    password=password,
                )
        except IntegrityError as error:
            raise CommandError(
                "The administrator account could not be created"
            ) from error

        self.stdout.write(self.style.SUCCESS("Initial administrator created"))
