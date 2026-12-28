from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Users


class UsersJWTAuthentication(JWTAuthentication):
    """JWT yang memetakan token ke model Users (bukan django.contrib.auth.User)."""

    def get_user(self, validated_token):
        try:
            user_id = validated_token[api_settings.USER_ID_CLAIM]
        except KeyError:
            raise InvalidToken("Token tidak berisi identitas pengguna.")
        try:
            return Users.objects.get(pk=user_id)
        except Users.DoesNotExist:
            raise AuthenticationFailed("Pengguna tidak ditemukan.", code="user_not_found")


def buat_token(user):
    refresh = RefreshToken()
    refresh[api_settings.USER_ID_CLAIM] = user.id_user
    refresh["role"] = user.role
    return {"refresh": str(refresh), "access": str(refresh.access_token)}
