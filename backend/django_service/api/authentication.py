from django.conf import settings
from django.contrib.auth import get_user_model
from ninja.errors import HttpError
from ninja.security import APIKeyCookie
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import AccessToken


class CookieJWTAuth(APIKeyCookie):
    param_name = settings.JWT_ACCESS_COOKIE_NAME

    def authenticate(self, request, key):
        if not key:
            return None

        try:
            token = AccessToken(key)
            user_id = token[api_settings.USER_ID_CLAIM]
            user = get_user_model()._default_manager.filter(
                **{api_settings.USER_ID_FIELD: user_id}
            ).first()
        except (KeyError, TokenError, TypeError, ValueError) as error:
            raise HttpError(401, "Invalid access token.") from error

        if user is None or not user.is_active:
            raise HttpError(401, "User inactive or deleted.")

        request.user = user
        return user
