from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import Users


def role_of(request):
    return getattr(request.user, "role", None)


class _RolePermission(BasePermission):
    roles = ()

    def has_permission(self, request, view):
        return bool(request.user and role_of(request) in self.roles)


class IsAdmin(_RolePermission):
    roles = (Users.ADMIN,)


class IsDosen(_RolePermission):
    roles = (Users.DOSEN,)


class IsMahasiswa(_RolePermission):
    roles = (Users.MAHASISWA,)


class IsDosenOrAdmin(_RolePermission):
    roles = (Users.DOSEN, Users.ADMIN)


class IsLoggedIn(BasePermission):
    def has_permission(self, request, view):
        return role_of(request) is not None


class AdminWriteElseRead(BasePermission):
    """Semua user login boleh membaca; hanya admin yang boleh menulis."""

    def has_permission(self, request, view):
        if role_of(request) is None:
            return False
        return request.method in SAFE_METHODS or role_of(request) == Users.ADMIN


class DosenWriteElseRead(BasePermission):
    """Semua user login boleh membaca; hanya dosen yang boleh menulis."""

    def has_permission(self, request, view):
        if role_of(request) is None:
            return False
        return request.method in SAFE_METHODS or role_of(request) == Users.DOSEN


class DosenOrAdminWriteElseRead(BasePermission):
    def has_permission(self, request, view):
        if role_of(request) is None:
            return False
        return request.method in SAFE_METHODS or role_of(request) in (
            Users.DOSEN,
            Users.ADMIN,
        )


# ---- sesuai use case: admin TIDAK mengakses konten pembelajaran
class IsDosenOrMahasiswa(_RolePermission):
    roles = (Users.DOSEN, Users.MAHASISWA)


class DosenWriteMahasiswaRead(BasePermission):
    """Dosen mengelola, mahasiswa hanya membaca."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return role_of(request) in (Users.DOSEN, Users.MAHASISWA)
        return role_of(request) == Users.DOSEN
