"""Data dummy lengkap untuk demo: jalankan pada database kosong."""
import os
from datetime import timedelta

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from pembelajaranonline.models import (
    AnggotaKelas, Kelas, Kuis, MataKuliah, Materi, Nilai, Pengumuman,
    PengumpulanTugas, SoalKuis, SoalUjian, Tugas, Ujian, Users,
)


class Command(BaseCommand):
    help = "Isi data dummy lengkap (memanggil seed_data lalu menambah data)."

    @transaction.atomic
    def handle(self, *args, **opts):
        if Users.objects.exists():
            self.stderr.write("Database sudah berisi data, tidak ada yang diubah.")
            return
        call_command("seed_data", verbosity=0)
        sandi = os.environ.get("SEED_PASSWORD", "password123")
        now = timezone.now()

        def user(username, nama, role, nim_nip):
            u = Users(username=username, nama=nama, role=role, nim_nip=nim_nip,
                      email=f"{username}@classora.test")
            u.set_password(sandi)
            u.save()
            return u

        dosen2 = user("dosen2", "Rina Wulandari, M.Kom", "dosen", "198505052010012002")
        mhs = [user(f"mhs{i}", nama, "mahasiswa", f"20210{i:02d}") for i, nama in
               enumerate(["Dewi Lestari", "Rizky Ramadhan", "Nur Aisyah"], start=3)]
        siti = Users.objects.get(username="mhs1")
        andi = Users.objects.get(username="mhs2")

        def kelas(kode, nama_mk, sks, dosen, nama_kelas):
            mk = MataKuliah.objects.create(kode_mk=kode, nama_mk=nama_mk, sks=sks)
            return Kelas.objects.create(id_mk=mk, id_dosen=dosen, nama_kelas=nama_kelas,
                                        tahun_ajaran="2026/2027", semester="Ganjil")

        baru = [kelas("IF302", "Basis Data", 3, dosen2, "Basis Data A"),
                kelas("IF303", "Rekayasa Perangkat Lunak", 3, dosen2, "RPL B")]
        for k in baru:
            for m in [siti, andi, *mhs]:
                AnggotaKelas.objects.create(id_kelas=k, id_mahasiswa=m)

        for k in Kelas.objects.all():
            nama = k.id_mk.nama_mk
            materi, _ = Materi.objects.get_or_create(
                id_kelas=k, judul="Pengantar React Native" if nama == "Pemrograman Mobile"
                else f"Pengantar {nama}", defaults={"deskripsi": "Materi pertemuan 1"})
            materi.file_materi.save(f"materi-{k.pk}.txt",
                                    ContentFile(f"Materi contoh {nama}\n".encode()))
            Pengumuman.objects.get_or_create(
                id_pembuat=k.id_dosen, id_kelas=k, judul=f"Jadwal {nama}",
                defaults={"isi": "Perkuliahan dimulai sesuai jadwal."})

            lama = Tugas.objects.create(id_kelas=k, judul=f"Latihan {nama}",
                                        tenggat=now + timedelta(days=30))
            kumpul = PengumpulanTugas.objects.create(
                id_tugas=lama, id_mahasiswa=siti, jawaban_teks="Jawaban contoh.",
                status=PengumpulanTugas.TEPAT_WAKTU)
            Nilai.objects.create(id_dosen=k.id_dosen, id_mahasiswa=siti, id_kelas=k,
                                 jenis="tugas", id_pengumpulan=kumpul, nilai=88,
                                 feedback="Sudah baik.")

        for k in baru:
            nama = k.id_mk.nama_mk
            kuis = Kuis.objects.create(
                id_kelas=k, judul=f"Kuis {nama}", waktu_mulai=now,
                waktu_selesai=now + timedelta(days=30), durasi_menit=20)
            SoalKuis.objects.create(
                id_kuis=kuis, pertanyaan="Berapa hasil 2 + 3?", opsi_a="4", opsi_b="5",
                opsi_c="6", opsi_d="7", kunci_jawaban="B")
            ujian = Ujian.objects.create(
                id_kelas=k, judul=f"UAS {nama}", jenis="UAS", waktu_mulai=now,
                waktu_selesai=now + timedelta(days=30), durasi_menit=90)
            SoalUjian.objects.create(
                id_ujian=ujian, pertanyaan="Berapa hasil 4 x 3?", opsi_a="12",
                opsi_b="7", opsi_c="10", opsi_d="14", kunci_jawaban="A")

        self.stdout.write(self.style.SUCCESS(
            "Selesai. Akun: admin, dosen1, dosen2, mhs1-mhs5. Password: SEED_PASSWORD."))
