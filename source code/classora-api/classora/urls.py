from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework import routers

from pembelajaranonline import views, web_login

router = routers.DefaultRouter()
router.register(r"pengguna", views.UsersViewSet, basename="pengguna")
router.register(r"mata-kuliah", views.MataKuliahViewSet, basename="mata-kuliah")
router.register(r"kelas", views.KelasViewSet, basename="kelas")
router.register(r"anggota-kelas", views.AnggotaKelasViewSet, basename="anggota-kelas")
router.register(r"materi", views.MateriViewSet, basename="materi")
router.register(r"pengumuman", views.PengumumanViewSet, basename="pengumuman")
router.register(r"tugas", views.TugasViewSet, basename="tugas")
router.register(r"pengumpulan-tugas", views.PengumpulanTugasViewSet, basename="pengumpulan-tugas")
router.register(r"kuis", views.KuisViewSet, basename="kuis")
router.register(r"soal-kuis", views.SoalKuisViewSet, basename="soal-kuis")
router.register(r"hasil-kuis", views.HasilKuisViewSet, basename="hasil-kuis")
router.register(r"ujian", views.UjianViewSet, basename="ujian")
router.register(r"soal-ujian", views.SoalUjianViewSet, basename="soal-ujian")
router.register(r"hasil-ujian", views.HasilUjianViewSet, basename="hasil-ujian")
router.register(r"nilai", views.NilaiViewSet, basename="nilai")

urlpatterns = [
    path("api/", include(router.urls)),
    path("api/registrasi/", views.RegistrasiView.as_view()),
    path("api/token/", views.LoginView.as_view()),          # Login
    path("api/token/refresh/", views.RefreshView.as_view()),
    path("api/logout/", views.LogoutView.as_view()),        # Logout
    path("api/profil/", views.ProfilView.as_view()),        # Mengelola Profil
    path("admin/", admin.site.urls),
    path("api-auth/", include(([
        path("login/", web_login.masuk, name="login"),
        path("logout/", web_login.keluar, name="logout"),
    ], "rest_framework"), namespace="rest_framework")),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL + "foto/", document_root=settings.MEDIA_ROOT / "foto"
    )
