# Classora API – pemetaan Use Case → Endpoint

Semua endpoint (kecuali registrasi & login) butuh header `Authorization: Bearer <access>`.
Daftar bersifat paginasi (`count`, `results`). Filter lewat query string, mis. `/materi/?id_kelas=1`.

| Use case | Aktor | Endpoint |
|---|---|---|
| Registrasi | Dosen, Mahasiswa | `POST /registrasi/` {username, nama, email, password, role, nim_nip?, no_hp?} |
| Login | Semua | `POST /token/` {username/email, password} → {access, refresh, user} |
| Logout | Semua | `POST /logout/` {refresh} |
| (perpanjang token) | Semua | `POST /token/refresh/` {refresh} |
| Mengelola Profil | Semua | `GET/PATCH /profil/` (ganti password: kirim `password` + `password_lama`; foto: multipart) |
| Mengelola Data Pengguna | Admin | `/pengguna/` (CRUD, `?role=dosen`) |
| Mengelola Data Mata Kuliah | Admin | `/mata-kuliah/` (CRUD) |
| Melihat Mata Kuliah | Dosen, Mahasiswa | `GET /mata-kuliah/` |
| Mengelola Data Kelas | Admin | `/kelas/`, `/anggota-kelas/` (CRUD) |
| Melihat Kelas | Dosen, Mahasiswa | `GET /kelas/` (`?saya=true` = kelas yang diampu/diikuti) |
| Bergabung ke Kelas | Mahasiswa | `POST /kelas/{id}/bergabung/` |
| (daftar anggota) | Dosen, Admin | `GET /kelas/{id}/anggota/` |
| Mengunggah / Mengelola Materi | Dosen | `/materi/` (CRUD, multipart `file_materi`) |
| Melihat Materi | Mahasiswa | `GET /materi/?id_kelas=` |
| Mengunduh Materi | Mahasiswa | `GET /materi/{id}/unduh/` |
| Membuat Tugas | Dosen | `/tugas/` (CRUD, `file_soal` opsional) |
| Mengerjakan & Mengumpulkan Tugas | Mahasiswa | `POST /pengumpulan-tugas/` {id_tugas, jawaban_teks / file_jawaban}; kirim ulang: `PATCH` (selama belum dinilai). `status` otomatis `tepat waktu`/`terlambat` |
| Memeriksa Tugas | Dosen | `GET /pengumpulan-tugas/?id_tugas=`, `GET /pengumpulan-tugas/{id}/unduh/` |
| Memberikan Nilai (include Memeriksa Tugas) | Dosen | `POST /pengumpulan-tugas/{id}/beri-nilai/` {nilai 0-100, feedback} |
| Membuat Kuis | Dosen | `/kuis/` + bank soal `/soal-kuis/` |
| Mengerjakan Kuis | Mahasiswa | `GET /kuis/{id}/soal/` (tanpa kunci) → `POST /kuis/{id}/kerjakan/` {"jawaban": {"<id_soal>": "A"}} |
| Melihat Hasil Kuis | Mahasiswa, Dosen | `GET /hasil-kuis/` (`?id_kuis=`) |
| Membuat Ujian | Dosen | `/ujian/` (jenis UTS/UAS) + `/soal-ujian/` |
| Mengikuti Ujian | Mahasiswa | `GET /ujian/{id}/soal/` → `POST /ujian/{id}/kerjakan/` |
| Melihat Hasil Ujian | Mahasiswa, Dosen | `GET /hasil-ujian/` |
| Melihat Nilai | Mahasiswa, Dosen | `GET /nilai/` (`?jenis=tugas|kuis|ujian&id_kelas=`) |
| Membuat Pengumuman | Dosen (wajib `id_kelas` miliknya), Admin (boleh umum) | `/pengumuman/` |
| Melihat Pengumuman | Mahasiswa (kelas yang diikuti + umum) | `GET /pengumuman/` |

## Aturan akses
- **Admin**: kelola pengguna, mata kuliah, kelas, anggota kelas, pengumuman; hanya-baca untuk data lain.
- **Dosen**: tulis hanya pada kelas yang dia ampu.
- **Mahasiswa**: hanya melihat data kelas yang dia ikuti; kunci jawaban tidak pernah dikirim.
- Kuis/ujian hanya bisa dikerjakan sekali, di antara `waktu_mulai` dan `waktu_selesai`; skor dihitung otomatis
  dan otomatis masuk ke tabel `nilai`.

## Jalankan
```
python manage.py migrate
python manage.py seed_data      # opsional: admin/dosen1/mhs1/mhs2, password: password123
python manage.py createsuperuser   # hanya untuk /admin/ Django
python manage.py test
python manage.py runserver
```

## Hak akses sesuai use case (berlaku menggantikan keterangan lama di atas)

| Endpoint | Admin | Dosen | Mahasiswa |
|---|---|---|---|
| pengguna | CRUD | - | - |
| mata-kuliah, kelas | CRUD | baca | baca, bergabung kelas |
| anggota-kelas | CRUD | baca (kelasnya) | baca (miliknya) |
| materi, tugas, kuis, ujian, pengumuman | - | CRUD (kelasnya) | baca (kelas diikuti) |
| soal-kuis, soal-ujian | - | CRUD | - |
| pengumpulan-tugas | - | baca, beri nilai | kumpulkan, ubah, baca |
| hasil-kuis, hasil-ujian, nilai | - | - | baca (miliknya) |

Registrasi mandiri hanya untuk mahasiswa. Akun dosen dibuat admin.
