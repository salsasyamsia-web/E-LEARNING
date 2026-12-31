from django.db import IntegrityError
from django.db.models import ProtectedError
from rest_framework.response import Response
from rest_framework.views import exception_handler


def tangani_error(exc, context):
    if isinstance(exc, ProtectedError):
        return Response(
            {"detail": "Data tidak bisa dihapus karena masih dipakai data lain."},
            status=400,
        )
    if isinstance(exc, IntegrityError):   # mis. dua kiriman bersamaan
        return Response({"detail": "Data bentrok atau sudah ada."}, status=400)
    if isinstance(exc, OverflowError):     # angka terlalu besar
        return Response({"detail": "Angka tidak valid."}, status=400)
    return exception_handler(exc, context)
