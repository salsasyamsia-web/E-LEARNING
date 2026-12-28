from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Kelas, Kuis, Nilai, Ujian, Users


def login(client, username, password="password123"):
    r = client.post("/token/", {"username": username, "password": password}, format="json")
    assert r.status_code == 200, r.content
    client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])
    return r.data


@override_settings(MEDIA_ROOT="/tmp/classora_test_media")
class AlurClassoraTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data", verbosity=0)

    def c(self, username=None):
        client = APIClient()
        if username:
            login(client, username)
        return client

    # --- autentikasi
    def test_login_logout_refresh(self):
        client = APIClient()
        data = login(client, "mhs1")
        self.assertEqual(data["user"]["role"], "mahasiswa")
        self.assertEqual(client.get("/profil/").status_code, 200)
        r = APIClient().post("/token/refresh/", {"refresh": data["refresh"]}, format="json")
        self.assertEqual(r.status_code, 200)
        r = client.post("/logout/", {"refresh": data["refresh"]}, format="json")
        self.assertEqual(r.status_code, 200)
        r = APIClient().post("/token/refresh/", {"refresh": data["refresh"]}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_login_salah_dan_tanpa_token(self):
        self.assertEqual(APIClient().post("/token/", {"username": "mhs1", "password": "x"}, format="json").status_code, 401)
        self.assertEqual(APIClient().get("/kelas/").status_code, 401)

    def test_registrasi(self):
        r = APIClient().post("/registrasi/", {"username": "baru", "nama": "Baru", "email": "b@x.id",
                                              "password": "rahasia123", "role": "mahasiswa"}, format="json")
        self.assertEqual(r.status_code, 201)
        r = APIClient().post("/registrasi/", {"username": "adm2", "nama": "A", "email": "a@x.id",
                                              "password": "rahasia123", "role": "admin"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_profil_ganti_password(self):
        c = self.c("mhs1")
        r = c.patch("/profil/", {"password": "barubaru123"}, format="json")
        self.assertEqual(r.status_code, 400)
        r = c.patch("/profil/", {"no_hp": "0812", "password": "barubaru123",
                                 "password_lama": "password123"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Users.objects.get(username="mhs1").check_password("barubaru123"))

    # --- admin
    def test_admin_kelola_dan_role_lain_ditolak(self):
        admin, mhs = self.c("admin"), self.c("mhs1")
        r = admin.post("/pengguna/", {"username": "d2", "nama": "D2", "email": "d2@x.id",
                                      "password": "rahasia123", "role": "dosen"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(mhs.get("/pengguna/").status_code, 403)
        self.assertEqual(mhs.post("/mata-kuliah/", {"kode_mk": "X", "nama_mk": "X", "sks": 2}, format="json").status_code, 403)
        r = admin.post("/mata-kuliah/", {"kode_mk": "IF302", "nama_mk": "Basis Data", "sks": 3}, format="json")
        self.assertEqual(r.status_code, 201)
        dosen_id = Users.objects.get(username="dosen1").id_user
        r = admin.post("/kelas/", {"id_mk": r.data["id_mk"], "id_dosen": dosen_id, "nama_kelas": "DB A",
                                   "tahun_ajaran": "2026/2027", "semester": "Ganjil"}, format="json")
        self.assertEqual(r.status_code, 201)
        r = admin.post("/kelas/", {"id_mk": 1, "id_dosen": Users.objects.get(username="mhs1").id_user,
                                   "nama_kelas": "Salah", "tahun_ajaran": "x", "semester": "x"}, format="json")
        self.assertEqual(r.status_code, 400)

    # --- kelas + materi
    def test_bergabung_materi_unduh(self):
        kelas = Kelas.objects.get()
        andi, dosen = self.c("mhs2"), self.c("dosen1")
        self.assertEqual(andi.get("/materi/").data["count"], 0)          # belum anggota
        self.assertEqual(andi.post(f"/kelas/{kelas.id_kelas}/bergabung/").status_code, 201)
        self.assertEqual(andi.post(f"/kelas/{kelas.id_kelas}/bergabung/").status_code, 400)
        self.assertEqual(andi.get("/materi/").data["count"], 1)
        r = dosen.post("/materi/", {"id_kelas": kelas.id_kelas, "judul": "PDF",
                                    "file_materi": SimpleUploadedFile("a.txt", b"halo")}, format="multipart")
        self.assertEqual(r.status_code, 201, r.content)
        r = andi.get(f"/materi/{r.data['id_materi']}/unduh/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(b"".join(r.streaming_content), b"halo")
        self.assertEqual(andi.post("/materi/", {"id_kelas": kelas.id_kelas, "judul": "x"}, format="json").status_code, 403)

    def test_dosen_lain_tidak_bisa_isi_kelas(self):
        admin = self.c("admin")
        admin.post("/pengguna/", {"username": "d2", "nama": "D2", "email": "d2@x.id",
                                  "password": "rahasia123", "role": "dosen"}, format="json")
        login_d2 = APIClient(); login(login_d2, "d2", "rahasia123")
        r = login_d2.post("/tugas/", {"id_kelas": Kelas.objects.get().id_kelas, "judul": "x",
                                      "tenggat": (timezone.now() + timedelta(days=1)).isoformat()}, format="json")
        self.assertEqual(r.status_code, 403)

    # --- tugas -> kumpul -> periksa -> nilai
    def test_alur_tugas(self):
        kelas = Kelas.objects.get()
        siti, dosen = self.c("mhs1"), self.c("dosen1")
        tugas = siti.get("/tugas/").data["results"][0]
        self.assertFalse(tugas["sudah_dikumpulkan"])
        r = siti.post("/pengumpulan-tugas/", {"id_tugas": tugas["id_tugas"], "jawaban_teks": "ini jawaban"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.data["status"], "tepat waktu")
        self.assertEqual(siti.post("/pengumpulan-tugas/", {"id_tugas": tugas["id_tugas"], "jawaban_teks": "lagi"}, format="json").status_code, 400)
        pid = r.data["id_pengumpulan"]
        # dosen memeriksa & menilai
        daftar = dosen.get(f"/pengumpulan-tugas/?id_tugas={tugas['id_tugas']}")
        self.assertEqual(daftar.data["count"], 1)
        self.assertEqual(siti.post(f"/pengumpulan-tugas/{pid}/beri-nilai/", {"nilai": 90}, format="json").status_code, 403)
        r = dosen.post(f"/pengumpulan-tugas/{pid}/beri-nilai/", {"nilai": "88.5", "feedback": "Bagus"}, format="json")
        self.assertEqual(r.status_code, 201)
        r = dosen.post(f"/pengumpulan-tugas/{pid}/beri-nilai/", {"nilai": 92}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Nilai.objects.filter(jenis="tugas").count(), 1)
        # mahasiswa melihat nilai; setelah dinilai tidak bisa kirim ulang
        n = siti.get("/nilai/").data["results"]
        self.assertEqual(n[0]["nilai"], "92.00")
        self.assertEqual(siti.patch(f"/pengumpulan-tugas/{pid}/", {"jawaban_teks": "ubah"}, format="json").status_code, 400)
        self.assertEqual(self.c("mhs2").get("/nilai/").data["count"], 0)

    def test_tugas_terlambat(self):
        from .models import Tugas
        t = Tugas.objects.create(id_kelas=Kelas.objects.get(), judul="Lewat",
                                 tenggat=timezone.now() - timedelta(days=1))
        r = self.c("mhs1").post("/pengumpulan-tugas/", {"id_tugas": t.id_tugas, "jawaban_teks": "telat"}, format="json")
        self.assertEqual(r.data["status"], "terlambat")

    # --- kuis & ujian
    def test_kuis(self):
        kuis = Kuis.objects.get()
        siti, dosen = self.c("mhs1"), self.c("dosen1")
        soal = siti.get(f"/kuis/{kuis.id_kuis}/soal/").data
        self.assertNotIn("kunci_jawaban", soal[0])
        self.assertEqual(siti.get("/soal-kuis/").status_code, 403)         # kunci tidak bocor
        self.assertIn("kunci_jawaban", dosen.get(f"/kuis/{kuis.id_kuis}/soal/").data[0])
        r = siti.post(f"/kuis/{kuis.id_kuis}/kerjakan/", {"jawaban": {str(soal[0]["id_soal"]): "b"}}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.data["skor"], "100.00")
        self.assertEqual(siti.post(f"/kuis/{kuis.id_kuis}/kerjakan/", {"jawaban": {}}, format="json").status_code, 400)
        self.assertEqual(siti.get("/hasil-kuis/").data["count"], 1)
        self.assertEqual(dosen.get("/hasil-kuis/").status_code, 403)
        self.assertEqual(siti.get("/nilai/?jenis=kuis").data["count"], 1)

    def test_ujian_belum_mulai(self):
        ujian = Ujian.objects.get()
        siti = self.c("mhs1")
        self.assertEqual(siti.get(f"/ujian/{ujian.id_ujian}/soal/").status_code, 403)
        self.assertEqual(siti.post(f"/ujian/{ujian.id_ujian}/kerjakan/", {"jawaban": {}}, format="json").status_code, 400)
        ujian.waktu_mulai = timezone.now() - timedelta(minutes=5)
        ujian.save()
        soal = siti.get(f"/ujian/{ujian.id_ujian}/soal/").data
        r = siti.post(f"/ujian/{ujian.id_ujian}/kerjakan/", {"jawaban": {str(soal[0]["id_soal"]): "C"}}, format="json")
        self.assertEqual(r.data["skor"], "0.00")
        self.assertEqual(siti.get("/hasil-ujian/").data["count"], 1)

    # --- pengumuman
    def test_pengumuman(self):
        kelas = Kelas.objects.get()
        siti, andi, dosen, admin = self.c("mhs1"), self.c("mhs2"), self.c("dosen1"), self.c("admin")
        self.assertEqual(dosen.post("/pengumuman/", {"judul": "x", "isi": "y"}, format="json").status_code, 400)
        r = dosen.post("/pengumuman/", {"judul": "Kelas", "isi": "y", "id_kelas": kelas.id_kelas}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(siti.get("/pengumuman/").data["count"], 2)
        self.assertEqual(andi.get("/pengumuman/").data["count"], 0)
        self.assertEqual(siti.post("/pengumuman/", {"judul": "x", "isi": "y"}, format="json").status_code, 403)
        self.assertEqual(admin.post("/pengumuman/", {"judul": "x", "isi": "y"}, format="json").status_code, 403)

    def test_admin_tanpa_akses_konten(self):
        admin = self.c("admin")
        for url in ("materi", "tugas", "pengumpulan-tugas", "kuis", "soal-kuis", "ujian",
                    "soal-ujian", "hasil-kuis", "hasil-ujian", "nilai", "pengumuman"):
            self.assertEqual(admin.get(f"/{url}/").status_code, 403, url)
