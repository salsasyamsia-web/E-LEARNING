# Classora API – pemetaan Use Case → Endpoint

Semua endpoint (kecuali registrasi & login) butuh header `Authorization: Bearer <access>`.
Daftar bersifat paginasi (`count`, `results`). Filter lewat query string, mis. `/api/materi/?id_kelas=1`.

| Use case | Aktor | Endpoint |
|---|---|---|
| Registrasi | Mahasiswa | `POST /api/registrasi/` {username, nama, email, password, role: "mahasiswa", nim_nip?, no_hp?} |
| Login | Semua | `POST /api/token/` {username/email, password} → {access, refresh, user} |
| Logout | Semua | `POST /api/logout/` {refresh} |
| (perpanjang token) | Semua | `POST /api/token/refresh/` {refresh} |
| Mengelola Profil | Semua | `GET/PATCH /api/profil/` (ganti password: kirim `password` + `password_lama`; foto: multipart) |
| Mengelola Data Pengguna | Admin | `/api/pengguna/` (CRUD, `?role=dosen`) |
| Mengelola Data Mata Kuliah | Admin | `/api/mata-kuliah/` (CRUD) |
| Melihat Mata Kuliah | Dosen, Mahasiswa | `GET /api/mata-kuliah/` |
| Mengelola Data Kelas | Admin | `/api/kelas/`, `/api/anggota-kelas/` (CRUD) |
| Melihat Kelas | Dosen, Mahasiswa | `GET /api/kelas/` (`?saya=true` = kelas yang diampu/diikuti) |
| Bergabung ke Kelas | Mahasiswa | `POST /api/kelas/{id}/bergabung/` |
| (daftar anggota) | Dosen, Admin | `GET /api/kelas/{id}/anggota/` |
| Mengunggah / Mengelola Materi | Dosen | `/api/materi/` (CRUD, multipart `file_materi`) |
| Melihat Materi | Mahasiswa | `GET /api/materi/?id_kelas=` |
| Mengunduh Materi | Mahasiswa | `GET /api/materi/{id}/unduh/` |
| Membuat Tugas | Dosen | `/api/tugas/` (CRUD, `file_soal` opsional) |
| Mengerjakan & Mengumpulkan Tugas | Mahasiswa | `POST /api/pengumpulan-tugas/` {id_tugas, jawaban_teks / file_jawaban}; kirim ulang: `PATCH` (selama belum dinilai). `status` otomatis `tepat waktu`/`terlambat` |
| Memeriksa Tugas | Dosen | `GET /api/pengumpulan-tugas/?id_tugas=`, `GET /api/pengumpulan-tugas/{id}/unduh/` |
| Memberikan Nilai (include Memeriksa Tugas) | Dosen | `POST /api/pengumpulan-tugas/{id}/beri-nilai/` {nilai 0-100, feedback} |
| Membuat Kuis | Dosen | `/api/kuis/` + bank soal `/api/soal-kuis/` |
| Mengerjakan Kuis | Mahasiswa | `GET /api/kuis/{id}/soal/` (tanpa kunci) → `POST /api/kuis/{id}/kerjakan/` {"jawaban": {"<id_soal>": "A"}} |
| Melihat Hasil Kuis | Mahasiswa | `GET /api/hasil-kuis/` (`?id_kuis=`) |
| Membuat Ujian | Dosen | `/api/ujian/` (jenis UTS/UAS) + `/api/soal-ujian/` |
| Mengikuti Ujian | Mahasiswa | `GET /api/ujian/{id}/soal/` → `POST /api/ujian/{id}/kerjakan/` |
| Melihat Hasil Ujian | Mahasiswa | `GET /api/hasil-ujian/` |
| Melihat Nilai | Mahasiswa | `GET /api/nilai/` (`?jenis=tugas|kuis|ujian&id_kelas=`) |
| Membuat Pengumuman | Dosen (wajib `id_kelas` miliknya) | `/api/pengumuman/` |
| Melihat Pengumuman | Mahasiswa (kelas yang diikuti + umum) | `GET /api/pengumuman/` |

## Aturan kuis/ujian
- Hanya sekali, di antara `waktu_mulai` dan `waktu_selesai`; skor otomatis masuk ke `nilai`.
- Durasi dihitung sejak mahasiswa pertama membuka `/soal/`. Wajib membuka soal sebelum `kerjakan`.
- Toleransi pengiriman jawaban 30 detik.

## Ganti password
Semua token lama tidak berlaku. Respons `PATCH /api/profil/` berisi `access` dan `refresh` baru; simpan token tersebut atau login ulang.

## Jalankan
```
python manage.py migrate
python manage.py seed_data      # opsional: admin/dosen1/mhs1/mhs2, password: password123
python manage.py createsuperuser   # hanya untuk /admin/ Django
python manage.py test
python manage.py runserver
```

## Hak akses sesuai use case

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
