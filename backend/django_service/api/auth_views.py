from django.contrib.auth import authenticate, get_user_model
from django.conf import settings
from django.db import IntegrityError, transaction
from django.middleware.csrf import get_token
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Role
from api.cookies import clear_auth_cookies, set_auth_cookies
from api.serializers import (
    APIErrorSerializer,
    CredentialsSerializer,
    CurrentUserResponseSerializer,
    LoginResponseSerializer,
    RefreshResponseSerializer,
    RegistrationResponseSerializer,
    RegistrationSerializer,
    TokenErrorSerializer,
)

User = get_user_model()
DUPLICATE_USERNAME_DETAIL = (
    "Username already exists. Please choose another one."
)


class RegistrationView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        request=RegistrationSerializer,
        responses={
            201: RegistrationResponseSerializer,
            400: APIErrorSerializer,
            403: APIErrorSerializer,
            409: APIErrorSerializer,
        },
    )
    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        username = serializer.validated_data["username"]
        password = serializer.validated_data["password"]
        if not username.strip() or not password:
            return Response(
                {"detail": "Username and password are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                User.objects.create_user(
                    username=username,
                    password=password,
                    role=Role.GENERAL,
                )
        except IntegrityError:
            if User.objects.filter(username=username).exists():
                return Response(
                    {"detail": DUPLICATE_USERNAME_DETAIL},
                    status=status.HTTP_409_CONFLICT,
                )
            raise

        return Response(
            {"message": "Registration successful"},
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        request=CredentialsSerializer,
        responses={
            200: LoginResponseSerializer,
            400: APIErrorSerializer,
            401: APIErrorSerializer,
            403: APIErrorSerializer,
        },
    )
    def post(self, request):
        serializer = CredentialsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request,
            username=serializer.validated_data["username"],
            password=serializer.validated_data["password"],
        )
        if user is None:
            return Response(
                {"detail": "Invalid username or password"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        refresh = RefreshToken.for_user(user)
        response = Response(
            {
                "id": user.pk,
                "username": user.get_username(),
                "role": user.role,
                "csrf_token": get_token(request),
            }
        )
        set_auth_cookies(response, str(refresh.access_token), str(refresh))
        return response


class CurrentUserView(APIView):
    allowed_roles = tuple(Role.values)

    @extend_schema(
        responses={
            200: CurrentUserResponseSerializer,
            401: APIErrorSerializer,
            403: APIErrorSerializer,
        }
    )
    def get(self, request):
        user = request.user
        return Response(
            {
                "id": user.pk,
                "username": user.get_username(),
                "role": user.role,
            }
        )


class RefreshView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        request=None,
        responses={
            200: RefreshResponseSerializer,
            401: TokenErrorSerializer,
            403: APIErrorSerializer,
        },
    )
    def post(self, request):
        refresh_token = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
        if not refresh_token:
            return Response(
                {
                    "detail": "Refresh token is required",
                    "code": "token_not_valid",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )
        serializer = TokenRefreshSerializer(data={"refresh": refresh_token})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as error:
            return Response(
                {"detail": str(error), "code": "token_not_valid"},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        response = Response({"message": "Token refreshed"})
        set_auth_cookies(
            response,
            serializer.validated_data["access"],
            serializer.validated_data["refresh"],
        )
        return response


class LogoutView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        request=None,
        responses={
            204: None,
            401: APIErrorSerializer,
            403: APIErrorSerializer,
        },
    )
    def post(self, request):
        refresh_token = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
        if refresh_token:
            try:
                RefreshToken(refresh_token).blacklist()
            except TokenError:
                response = Response(
                    {"detail": "Refresh token is invalid"},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
                clear_auth_cookies(response)
                return response

        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_auth_cookies(response)
        return response
