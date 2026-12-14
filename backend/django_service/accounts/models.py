from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Administrator"
    GENERAL = "general", "General"
    INDIVIDUAL = "individual", "Individual"
    COMPANY = "company", "Company"


class LektikUserManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", Role.ADMIN)
        return super().create_superuser(
            username,
            email=email,
            password=password,
            **extra_fields,
        )


class User(AbstractUser):
    role = models.CharField(
        max_length=16,
        choices=Role.choices,
        default=Role.GENERAL,
    )

    objects = LektikUserManager()

    def __str__(self):
        return self.username
