# Deploy Classora API ke PythonAnywhere (akun gratis)

Ganti semua `USERNAME` dengan username PythonAnywhere kamu (huruf kecil).

## 1. Akun
Daftar di https://www.pythonanywhere.com (paket Beginner/gratis).
Di Account > System image, pastikan **innit** (diperlukan untuk Python 3.13).

## 2. Upload
Tab **Files** > Upload `classora-api-deploy.zip`, lalu buka **Consoles > Bash**:

    unzip classora-api-deploy.zip
    cd classora-api
    python3.13 -m venv ~/venv
    source ~/venv/bin/activate
    pip install -r requirements.txt

## 3. File .env
    cp .env.example .env
    python -c "import secrets; print(secrets.token_urlsafe(50))"
    nano .env

Isi:

    DJANGO_SECRET_KEY=<hasil perintah di atas>
    DJANGO_DEBUG=0
    DJANGO_ALLOWED_HOSTS=USERNAME.pythonanywhere.com
    SEED_PASSWORD=<password akun demo, minimal 8 karakter>

Simpan: Ctrl+O, Enter, Ctrl+X.

## 4. Database dan file statis
    python manage.py migrate
    python manage.py seed_data
    python manage.py collectstatic --noinput

## 5. Web app
Tab **Web** > Add a new web app > **Manual configuration** > **Python 3.13**.

- Source code: `/home/USERNAME/classora-api`
- Virtualenv: `/home/USERNAME/venv`
- Static files:
  - `/static/` -> `/home/USERNAME/classora-api/staticfiles`
  - `/media/foto/` -> `/home/USERNAME/classora-api/media/foto`
- Klik link **WSGI configuration file**, hapus semua isinya, ganti dengan:

      import os, sys
      sys.path.insert(0, "/home/USERNAME/classora-api")
      os.environ["DJANGO_SETTINGS_MODULE"] = "classora.settings"
      from django.core.wsgi import get_wsgi_application
      application = get_wsgi_application()

- Aktifkan **Force HTTPS**, lalu klik **Reload**.

## 6. Tes
- Buka `https://USERNAME.pythonanywhere.com/api/` : muncul daftar endpoint.
- Login (Postman): `POST https://USERNAME.pythonanywhere.com/api/token/`
  body JSON `{"username": "mhs1", "password": "<SEED_PASSWORD>"}`
- Pakai `access` sebagai header `Authorization: Bearer <access>` untuk `GET /api/kelas/`.

Kalau error, cek **Error log** di tab Web.

Web app gratis kedaluwarsa setelah 1 bulan: perpanjang lewat tombol di tab Web.

## Menjalankan di laptop
Buat `.env` dari `.env.example`, set `DJANGO_DEBUG=1`, lalu:

    pip install -r requirements.txt
    python manage.py migrate
    python manage.py runserver
