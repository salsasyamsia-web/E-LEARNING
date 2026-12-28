from django.contrib import admin
from django.contrib.auth.hashers import identify_hasher

from .models import (
    AnggotaKelas, HasilKuis, HasilUjian, Kelas, Kuis, MataKuliah, Materi, Nilai,
    Pengumuman, PengumpulanTugas, SoalKuis, SoalUjian, Tugas, Ujian, Users,
)


@admin.register(Users)
class UsersAdmin(admin.ModelAdmin):
    list_display = ("username", "nama", "email", "role", "nim_nip")
    list_filter = ("role",)
    search_fields = ("username", "nama", "email", "nim_nip")

    def save_model(self, request, obj, form, change):
        try:
            identify_hasher(obj.password)      # sudah ter-hash
        except ValueError:
            obj.set_password(obj.password)
        super().save_model(request, obj, form, change)


for model in (MataKuliah, Kelas, AnggotaKelas, Materi, Pengumuman, Tugas,
              PengumpulanTugas, Kuis, SoalKuis, HasilKuis, Ujian, SoalUjian,
              HasilUjian, Nilai):
    admin.site.register(model)
