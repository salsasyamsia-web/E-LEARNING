from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken, OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import datetime_from_epoch

from .models import Users


class UsersJWTAuthentication(JWTAuthentication):
    """JWT yang memetakan token ke model Users (bukan django.contrib.auth.User)."""

    def get_validated_token(self, raw_token):
        token = super().get_validated_token(raw_token)
        if BlacklistedToken.objects.filter(token__jti=token[api_settings.JTI_CLAIM]).exists():
            raise InvalidToken("Token sudah logout.")
        return token

    def get_user(self, validated_token):
        try:
            user_id = validated_token[api_settings.USER_ID_CLAIM]
        except KeyError:
            raise InvalidToken("Token tidak berisi identitas pengguna.")
        try:
            user = Users.objects.get(pk=user_id)
        except Users.DoesNotExist:
            raise AuthenticationFailed("Pengguna tidak ditemukan.", code="user_not_found")
        if validated_token.get("ver") != versi(user):
            raise InvalidToken("Password sudah berubah, silakan login lagi.")
        return user


def versi(user):
    """Berubah setiap password diganti, sehingga token lama tidak berlaku."""
    return user.password[-16:]


def buat_token(user):
    refresh = RefreshToken()
    refresh[api_settings.USER_ID_CLAIM] = user.id_user
    refresh["role"] = user.role
    refresh["ver"] = versi(user)
    return {"refresh": str(refresh), "access": str(refresh.access_token)}


def blokir_access(token):
    obj, _ = OutstandingToken.objects.get_or_create(
        jti=token[api_settings.JTI_CLAIM],
        defaults={"token": str(token), "expires_at": datetime_from_epoch(token["exp"])},
    )
    BlacklistedToken.objects.get_or_create(token=obj)
