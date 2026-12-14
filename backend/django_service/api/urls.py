from django.urls import path

from api.auth_views import (
    CurrentUserView,
    LoginView,
    LogoutView,
    RefreshView,
    RegistrationView,
)
from api.entity_views import (
    CompanyProfileView,
    EntityDirectoryView,
    IndividualProfileView,
)

urlpatterns = [
    path("auth/register", RegistrationView.as_view(), name="register"),
    path("auth/login", LoginView.as_view(), name="login"),
    path("auth/me", CurrentUserView.as_view(), name="current-user"),
    path("auth/refresh", RefreshView.as_view(), name="refresh"),
    path("auth/logout", LogoutView.as_view(), name="logout"),
    path("entities", EntityDirectoryView.as_view(), name="entities"),
    path(
        "individuals/<str:entity_id>",
        IndividualProfileView.as_view(),
        name="individual-profile",
    ),
    path(
        "companies/<str:entity_id>",
        CompanyProfileView.as_view(),
        name="company-profile",
    ),
]
