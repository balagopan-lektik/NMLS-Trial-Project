from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import AccessToken


class CookieJWTAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return "JWT"

    def authenticate(self, request):
        raw_token = request.COOKIES.get(settings.JWT_ACCESS_COOKIE_NAME)
        if not raw_token:
            return None

        try:
            token = AccessToken(raw_token)
            user_id = token[api_settings.USER_ID_CLAIM]
            user = get_user_model()._default_manager.filter(
                **{api_settings.USER_ID_FIELD: user_id}
            ).first()
        except (KeyError, TokenError, TypeError, ValueError) as error:
            raise AuthenticationFailed("Invalid access token.") from error

        if user is None or not user.is_active:
            raise AuthenticationFailed("User inactive or deleted.")

        return user, token
