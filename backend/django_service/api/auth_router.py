from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from ninja import Router
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings as simplejwt_settings
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Role
from api.authentication import CookieJWTAuth
from api.cookies import clear_auth_cookies, set_auth_cookies
from api.permissions import require_roles
from api.schemas import (
    APIErrorOut,
    CredentialsIn,
    CurrentUserOut,
    LoginOut,
    RefreshOut,
    RegistrationIn,
    RegistrationOut,
    TokenErrorOut,
)

User = get_user_model()
DUPLICATE_USERNAME_DETAIL = (
    "Username already exists. Please choose another one."
)

auth_router = Router(tags=["auth"])
protected_auth_router = Router(tags=["auth"], auth=CookieJWTAuth())


@auth_router.post(
    "/register",
    auth=None,
    response={
        201: RegistrationOut,
        400: APIErrorOut,
        403: APIErrorOut,
        409: APIErrorOut,
    },
)
def register(request, payload: RegistrationIn):
    username = payload.username
    password = payload.password
    if not username.strip() or not password:
        return 400, {"detail": "Username and password are required"}

    try:
        with transaction.atomic():
            User.objects.create_user(
                username=username,
                password=password,
                role=Role.GENERAL,
            )
    except IntegrityError:
        if User.objects.filter(username=username).exists():
            return 409, {"detail": DUPLICATE_USERNAME_DETAIL}
        raise

    return 201, {"message": "Registration successful"}


@auth_router.post(
    "/login",
    auth=None,
    response={
        200: LoginOut,
        400: APIErrorOut,
        401: APIErrorOut,
        403: APIErrorOut,
    },
)
def login(request, payload: CredentialsIn):
    user = authenticate(
        request,
        username=payload.username,
        password=payload.password,
    )
    if user is None:
        return 401, {"detail": "Invalid username or password"}

    refresh = RefreshToken.for_user(user)
    response = JsonResponse(
        {
            "id": user.pk,
            "username": user.get_username(),
            "role": user.role,
            "csrf_token": get_token(request),
        },
        status=200,
    )
    set_auth_cookies(response, str(refresh.access_token), str(refresh))
    return response


@protected_auth_router.get(
    "/me",
    response={
        200: CurrentUserOut,
        401: APIErrorOut,
        403: APIErrorOut,
    },
)
@require_roles(tuple(Role.values))
def current_user(request):
    user = request.auth
    return {
        "id": user.pk,
        "username": user.get_username(),
        "role": user.role,
    }


@auth_router.post(
    "/refresh",
    auth=None,
    response={
        200: RefreshOut,
        401: TokenErrorOut,
        403: APIErrorOut,
    },
)
def refresh_token_view(request):
    raw_refresh = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
    if not raw_refresh:
        return 401, {
            "detail": "Refresh token is required",
            "code": "token_not_valid",
        }

    try:
        refresh = RefreshToken(raw_refresh)
    except TokenError as error:
        return 401, {"detail": str(error), "code": "token_not_valid"}

    user_id = refresh.payload.get(simplejwt_settings.USER_ID_CLAIM)
    if user_id:
        user = User._default_manager.filter(
            **{simplejwt_settings.USER_ID_FIELD: user_id}
        ).first()
        if user is None or not simplejwt_settings.USER_AUTHENTICATION_RULE(user):
            return 401, {
                "detail": "No active account found for the given token.",
                "code": "token_not_valid",
            }

    access_token = str(refresh.access_token)
    if simplejwt_settings.ROTATE_REFRESH_TOKENS:
        if simplejwt_settings.BLACKLIST_AFTER_ROTATION:
            try:
                refresh.blacklist()
            except AttributeError:
                pass
        refresh.set_jti()
        refresh.set_exp()
        refresh.set_iat()
        refresh.outstand()

    response = JsonResponse({"message": "Token refreshed"}, status=200)
    set_auth_cookies(response, access_token, str(refresh))
    return response


@auth_router.post(
    "/logout",
    auth=None,
    response={
        204: None,
        401: APIErrorOut,
        403: APIErrorOut,
    },
)
def logout(request):
    raw_refresh = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
    if raw_refresh:
        try:
            RefreshToken(raw_refresh).blacklist()
        except TokenError:
            response = JsonResponse(
                {"detail": "Refresh token is invalid"},
                status=401,
            )
            clear_auth_cookies(response)
            return response

    response = HttpResponse(status=204)
    clear_auth_cookies(response)
    return response
