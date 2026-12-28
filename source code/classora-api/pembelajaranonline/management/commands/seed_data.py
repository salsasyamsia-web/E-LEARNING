import os
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from pembelajaranonline.models import (
    AnggotaKelas, Kelas, Kuis, MataKuliah, Materi, Pengumuman, SoalKuis, SoalUjian,
    Tugas, Ujian, Users,
)


class Command(BaseCommand):
    help = "Isi data contoh (admin, dosen, mahasiswa, mata kuliah, kelas, dst.) untuk uji coba."

    def handle(self, *args, **opts):
        def user(username, nama, role, nim_nip=None):
            u, dibuat = Users.objects.get_or_create(
                username=username,
                defaults=dict(nama=nama, role=role, nim_nip=nim_nip,
                              email=f"{username}@classora.test"),
            )
            if dibuat:
                u.set_password(os.environ.get("SEED_PASSWORD", "password123"))
                u.save()
            return u

        user("admin", "Admin Classora", "admin")
        dosen = user("dosen1", "Dr. Budi Santoso", "dosen", "198001012005011001")
        siti = user("mhs1", "Siti Syamsiah Salsabila", "mahasiswa", "2021001")
        user("mhs2", "Andi Pratama", "mahasiswa", "2021002")

        mk, _ = MataKuliah.objects.get_or_create(
            kode_mk="IF301", defaults=dict(nama_mk="Pemrograman Mobile", sks=3))
        kelas, _ = Kelas.objects.get_or_create(
            id_mk=mk, id_dosen=dosen, nama_kelas="Mobile A",
            defaults=dict(tahun_ajaran="2026/2027", semester="Ganjil"))
        AnggotaKelas.objects.get_or_create(id_kelas=kelas, id_mahasiswa=siti)

        now = timezone.now()
        Materi.objects.get_or_create(id_kelas=kelas, judul="Pengantar React Native",
                                     defaults=dict(deskripsi="Slide pertemuan 1"))
        Tugas.objects.get_or_create(id_kelas=kelas, judul="Tugas 1 - Layar Login",
                                    defaults=dict(deskripsi="Buat layar login Expo",
                                                  tenggat=now + timedelta(days=7)))
        kuis, dibuat = Kuis.objects.get_or_create(
            id_kelas=kelas, judul="Kuis 1",
            defaults=dict(waktu_mulai=now - timedelta(hours=1),
                          waktu_selesai=now + timedelta(days=7), durasi_menit=20))
        if dibuat:
            SoalKuis.objects.create(id_kuis=kuis, pertanyaan="React Native dibuat oleh?",
                                    opsi_a="Google", opsi_b="Meta", opsi_c="Apple",
                                    opsi_d="Microsoft", kunci_jawaban="B")
        ujian, dibuat = Ujian.objects.get_or_create(
            id_kelas=kelas, judul="UTS Pemrograman Mobile", jenis="UTS",
            defaults=dict(waktu_mulai=now + timedelta(days=14),
                          waktu_selesai=now + timedelta(days=14, hours=2), durasi_menit=90))
        if dibuat:
            SoalUjian.objects.create(id_ujian=ujian, pertanyaan="Hook untuk state?",
                                     opsi_a="useState", opsi_b="useMap", opsi_c="useList",
                                     opsi_d="useSet", kunci_jawaban="A")
        Pengumuman.objects.get_or_create(
            id_pembuat=dosen, id_kelas=kelas,
            judul="Selamat datang di Classora", defaults=dict(isi="Semester baru dimulai."))
        self.stdout.write(self.style.SUCCESS(
            "Selesai. Akun: admin / dosen1 / mhs1 / mhs2, password: nilai SEED_PASSWORD (default password123)"))
