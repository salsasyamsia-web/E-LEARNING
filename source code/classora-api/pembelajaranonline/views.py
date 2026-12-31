import os
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import SAFE_METHODS, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken

from .authentication import blokir_access, buat_token, versi
from .models import (
    AnggotaKelas, HasilKuis, HasilUjian, Kelas, Kuis, MataKuliah, Materi, Nilai,
    Pengumuman, PengumpulanTugas, SesiAsesmen, SoalKuis, SoalUjian, Tugas, Ujian, Users,
)
from .permissions import (
    AdminWriteElseRead, DosenWriteMahasiswaRead, IsAdmin, IsDosen, IsDosenOrAdmin,
    IsDosenOrMahasiswa, IsLoggedIn, IsMahasiswa,
)
from .serializers import (
    AnggotaKelasSerializer, BeriNilaiSerializer, HasilKuisSerializer,
    HasilUjianSerializer, KelasSerializer, KuisSerializer, MataKuliahSerializer,
    MateriSerializer, NilaiSerializer, PengumpulanTugasSerializer, PengumumanSerializer,
    ProfilSerializer, RegistrasiSerializer, SoalKuisMahasiswaSerializer,
    SoalKuisSerializer, SoalUjianMahasiswaSerializer, SoalUjianSerializer,
    TugasSerializer, UjianSerializer,  UsersSerializer,
)


# =============================================================== helper umum
class FilterQueryMixin:
    """Filter sederhana lewat query string, mis. /materi/?id_kelas=3"""
    filter_fields = ()

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        for f in self.filter_fields:
            nilai = self.request.query_params.get(f)
            if nilai not in (None, ""):
                try:
                    queryset = queryset.filter(**{f: nilai})
                except (ValueError, DjangoValidationError):
                    raise ValidationError({f: "Nilai filter tidak valid."})
        return queryset


def kirim_file(fieldfile):
    if not fieldfile:
        raise NotFound("File tidak tersedia.")
    try:
        berkas = fieldfile.open("rb")
    except FileNotFoundError:
        raise NotFound("File tidak tersedia.")
    return FileResponse(
        berkas, as_attachment=True,
        filename=os.path.basename(fieldfile.name),
    )


def ambil(request, nama):
    """Ambil satu nilai teks dari body; selain itu ditolak dengan 400."""
    if not isinstance(request.data, dict):
        raise ValidationError("Body harus berupa objek.")
    nilai = request.data.get(nama) or ""
    if not isinstance(nilai, str):
        raise ValidationError({nama: "Harus berupa teks."})
    return nilai


def cek_dosen_pengampu(user, kelas):
    if kelas.id_dosen_id != user.id_user:
        raise PermissionDenied("Kamu bukan dosen pengampu kelas ini.")


# ================================================================= autentikasi
class LoginView(APIView):
    """Login. Body: {username (atau email), password}."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        ident = ambil(request, "username").strip()
        password = ambil(request, "password")
        user = Users.objects.filter(Q(username=ident) | Q(email=ident)).first()
        if not user or not user.check_password(password):
            return Response({"detail": "Username atau password salah."},
                            status=status.HTTP_401_UNAUTHORIZED)
        data = buat_token(user)
        data["user"] = ProfilSerializer(user, context={"request": request}).data
        return Response(data)


class RefreshView(APIView):
    """Body: {refresh}. Mengembalikan access token baru (memakai model Users)."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        try:
            token = RefreshToken(ambil(request, "refresh"))
        except TokenError:
            return Response({"detail": "Refresh token tidak valid."},
                            status=status.HTTP_401_UNAUTHORIZED)
        user = Users.objects.filter(pk=token.get(api_settings.USER_ID_CLAIM)).first()
        if not user or token.get("ver") != versi(user):
            return Response({"detail": "Sesi tidak berlaku, silakan login lagi."},
                            status=status.HTTP_401_UNAUTHORIZED)
        return Response({"access": str(token.access_token)})


class LogoutView(APIView):
    """Logout. Body: {refresh}. Refresh token dimasukkan blacklist."""
    permission_classes = [IsLoggedIn]

    def post(self, request):
        refresh = ambil(request, "refresh")
        if not refresh:
            raise ValidationError({"refresh": "Wajib diisi."})
        try:
            token = RefreshToken(refresh)
            if token.get(api_settings.USER_ID_CLAIM) != request.user.id_user:
                raise TokenError("Token bukan milik pengguna ini.")
            token.blacklist()
            if request.auth is not None:
                blokir_access(request.auth)
        except TokenError as e:
            raise ValidationError({"refresh": str(e)})
        return Response({"detail": "Berhasil logout."})


class RegistrasiView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        ser = RegistrasiSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(ser.data, status=status.HTTP_201_CREATED)


class ProfilView(APIView):
    """Mengelola Profil: GET / PATCH profil milik sendiri."""
    permission_classes = [IsLoggedIn]

    def get(self, request):
        return Response(ProfilSerializer(request.user, context={"request": request}).data)

    def patch(self, request):
        ser = ProfilSerializer(request.user, data=request.data, partial=True,
                               context={"request": request})
        ser.is_valid(raise_exception=True)
        ganti = "password" in ser.validated_data
        ser.save()
        data = dict(ser.data)
        if ganti:   # token lama mati, kirim token baru untuk perangkat ini
            data.update(buat_token(request.user))
        return Response(data)

    put = patch


# ============================================================ admin: pengguna
class UsersViewSet(FilterQueryMixin, viewsets.ModelViewSet):
    """Mengelola Data Pengguna (admin)."""
    queryset = Users.objects.all().order_by("-created_at")
    serializer_class = UsersSerializer
    permission_classes = [IsAdmin]
    filter_fields = ("role",)


# =================================================== mata kuliah dan kelas
class MataKuliahViewSet(viewsets.ModelViewSet):
    """Admin: CRUD. Dosen & mahasiswa: Melihat Mata Kuliah."""
    queryset = MataKuliah.objects.all().order_by("kode_mk")
    serializer_class = MataKuliahSerializer
    permission_classes = [AdminWriteElseRead]


class KelasViewSet(FilterQueryMixin, viewsets.ModelViewSet):
    """Admin: CRUD. Dosen & mahasiswa: Melihat Kelas. Mahasiswa: Bergabung ke Kelas.

    ?saya=true -> hanya kelas yang diampu (dosen) / diikuti (mahasiswa)
    """
    queryset = Kelas.objects.select_related("id_mk", "id_dosen").order_by("-id_kelas")
    serializer_class = KelasSerializer
    permission_classes = [AdminWriteElseRead]
    filter_fields = ("id_mk", "id_dosen", "tahun_ajaran", "semester")

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if self.request.query_params.get("saya", "").lower() in ("1", "true"):
            if user.role == Users.DOSEN:
                qs = qs.filter(id_dosen=user)
            elif user.role == Users.MAHASISWA:
                qs = qs.filter(anggota__id_mahasiswa=user)
        return qs

    @action(detail=True, methods=["post"], permission_classes=[IsMahasiswa])
    def bergabung(self, request, pk=None):
        kelas = self.get_object()
        anggota, dibuat = AnggotaKelas.objects.get_or_create(
            id_kelas=kelas, id_mahasiswa=request.user
        )
        if not dibuat:
            raise ValidationError("Kamu sudah bergabung di kelas ini.")
        return Response(AnggotaKelasSerializer(anggota).data,
                        status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], permission_classes=[IsDosenOrAdmin])
    def anggota(self, request, pk=None):
        kelas = self.get_object()
        if request.user.role == Users.DOSEN:
            cek_dosen_pengampu(request.user, kelas)
        qs = kelas.anggota.select_related("id_mahasiswa")
        return Response(AnggotaKelasSerializer(qs, many=True).data)


class AnggotaKelasViewSet(FilterQueryMixin, viewsets.ModelViewSet):
    """Admin: kelola keanggotaan. Dosen: lihat anggota kelasnya. Mahasiswa: lihat miliknya."""
    queryset = AnggotaKelas.objects.select_related("id_mahasiswa").order_by("id_anggota")
    serializer_class = AnggotaKelasSerializer
    permission_classes = [AdminWriteElseRead]
    filter_fields = ("id_kelas", "id_mahasiswa")

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == Users.DOSEN:
            return qs.filter(id_kelas__id_dosen=user)
        if user.role == Users.MAHASISWA:
            return qs.filter(id_mahasiswa=user)
        return qs


# ========================= konten per kelas: materi, tugas, kuis, ujian, dll.
class KelasScopedViewSet(FilterQueryMixin, viewsets.ModelViewSet):
    """
    Dasar untuk data yang menempel pada kelas.
      - admin     : tidak punya akses (tidak ada di use case)
      - dosen     : CRUD untuk kelas yang dia ampu
      - mahasiswa : hanya membaca data kelas yang dia ikuti
    `kelas_path` = jalur dari model ke Kelas, mis. "id_kelas" atau "id_tugas__id_kelas".
    """
    permission_classes = [DosenWriteMahasiswaRead]
    kelas_path = "id_kelas"

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == Users.ADMIN:
            return qs
        if user.role == Users.DOSEN:
            return qs.filter(**{f"{self.kelas_path}__id_dosen": user})
        return qs.filter(**{f"{self.kelas_path}__anggota__id_mahasiswa": user})

    def _kelas_dari_serializer(self, serializer):
        return serializer.validated_data["id_kelas"]

    def perform_create(self, serializer):
        cek_dosen_pengampu(self.request.user, self._kelas_dari_serializer(serializer))
        serializer.save()

    def perform_update(self, serializer):
        if "id_kelas" in serializer.validated_data:
            cek_dosen_pengampu(self.request.user, serializer.validated_data["id_kelas"])
        serializer.save()


class MateriViewSet(KelasScopedViewSet):
    """Dosen: Mengunggah/Mengelola Materi. Mahasiswa: Melihat & Mengunduh Materi."""
    queryset = Materi.objects.select_related("id_kelas").order_by("-tanggal_upload")
    serializer_class = MateriSerializer
    filter_fields = ("id_kelas",)

    @action(detail=True, methods=["get"], permission_classes=[IsDosenOrMahasiswa])
    def unduh(self, request, pk=None):
        return kirim_file(self.get_object().file_materi)


class TugasViewSet(KelasScopedViewSet):
    """Dosen: Membuat Tugas. Mahasiswa: melihat tugas."""
    queryset = Tugas.objects.select_related("id_kelas").order_by("-created_at")
    serializer_class = TugasSerializer
    filter_fields = ("id_kelas",)

    @action(detail=True, methods=["get"], url_path="unduh-soal",
            permission_classes=[IsDosenOrMahasiswa])
    def unduh_soal(self, request, pk=None):
        return kirim_file(self.get_object().file_soal)


class PengumpulanTugasViewSet(FilterQueryMixin, viewsets.ModelViewSet):
    """
    Mahasiswa: Mengerjakan & Mengumpulkan Tugas (POST), kirim ulang (PATCH) selama belum dinilai.
    Dosen    : Memeriksa Tugas (GET) + Memberikan Nilai (POST .../beri-nilai/).
    """
    queryset = PengumpulanTugas.objects.select_related(
        "id_tugas", "id_tugas__id_kelas", "id_mahasiswa"
    ).order_by("-waktu_kumpul")
    serializer_class = PengumpulanTugasSerializer
    permission_classes = [IsDosenOrMahasiswa]
    filter_fields = ("id_tugas", "id_tugas__id_kelas", "status")
    http_method_names = ["get", "post", "patch", "put", "head", "options"]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update"):
            return [IsMahasiswa()]
        return super().get_permissions()

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == Users.MAHASISWA:
            return qs.filter(id_mahasiswa=user)
        if user.role == Users.DOSEN:
            return qs.filter(id_tugas__id_kelas__id_dosen=user)
        return qs

    @action(detail=True, methods=["get"], permission_classes=[IsDosenOrMahasiswa])
    def unduh(self, request, pk=None):
        return kirim_file(self.get_object().file_jawaban)

    @action(detail=True, methods=["post"], url_path="beri-nilai",
            permission_classes=[IsDosen])
    def beri_nilai(self, request, pk=None):
        pengumpulan = self.get_object()
        ser = BeriNilaiSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        kelas = pengumpulan.id_tugas.id_kelas
        nilai, dibuat = Nilai.objects.update_or_create(
            id_pengumpulan=pengumpulan, jenis="tugas",
            defaults={
                "id_dosen": request.user,
                "id_mahasiswa": pengumpulan.id_mahasiswa,
                "id_kelas": kelas,
                "nilai": ser.validated_data["nilai"],
                "feedback": ser.validated_data["feedback"],
                "tanggal_dinilai": timezone.now(),
            },
        )
        return Response(NilaiSerializer(nilai).data,
                        status=status.HTTP_201_CREATED if dibuat else status.HTTP_200_OK)


# --------------------------------------------------------- kuis dan ujian
TOLERANSI = timedelta(seconds=30)   # jeda jaringan saat mengirim jawaban


def batas_waktu(obj, sesi):
    """Waktu mulai mengerjakan + durasi, tidak melewati waktu_selesai."""
    return min(sesi.waktu_mulai + timedelta(minutes=obj.durasi_menit), obj.waktu_selesai)


class AsesmenViewSet(KelasScopedViewSet):
    """Logika bersama Kuis dan Ujian."""
    soal_model = None
    hasil_model = None
    fk_name = None            # "id_kuis" / "id_ujian"
    jenis = None              # "kuis" / "ujian"
    soal_serializer = None
    soal_mhs_serializer = None
    hasil_serializer = None
    nilai_fk = None           # "id_hasil_kuis" / "id_hasil_ujian"

    @action(detail=True, methods=["get"])
    def soal(self, request, pk=None):
        obj = self.get_object()
        if request.user.role == Users.MAHASISWA:
            now = timezone.now()
            if now < obj.waktu_mulai:
                raise PermissionDenied("Belum waktunya dimulai.")
            if self.hasil_model.objects.filter(
                **{self.fk_name: obj, "id_mahasiswa": request.user}
            ).exists():
                raise PermissionDenied("Kamu sudah mengerjakan ini.")
            if now > obj.waktu_selesai:
                raise PermissionDenied("Sudah ditutup.")
            if not obj.soal.exists():
                SesiAsesmen.objects.filter(
                    id_mahasiswa=request.user, jenis=self.jenis, id_asesmen=obj.pk
                ).delete()
                raise ValidationError("Belum ada soal.")
            sesi, _ = SesiAsesmen.objects.get_or_create(
                id_mahasiswa=request.user, jenis=self.jenis, id_asesmen=obj.pk
            )
            if now > batas_waktu(obj, sesi):
                raise PermissionDenied("Waktu pengerjaan sudah habis.")
            ser = self.soal_mhs_serializer
        else:
            ser = self.soal_serializer
        return Response(ser(obj.soal.order_by("id_soal"), many=True).data)

    @action(detail=True, methods=["post"], permission_classes=[IsMahasiswa])
    def kerjakan(self, request, pk=None):
        """Body: {"jawaban": {"<id_soal>": "A", ...}} -> skor dihitung otomatis."""
        obj = self.get_object()
        now = timezone.now()
        if not (obj.waktu_mulai <= now <= obj.waktu_selesai + TOLERANSI):
            raise ValidationError("Di luar jadwal pengerjaan.")
        if self.hasil_model.objects.filter(
            **{self.fk_name: obj, "id_mahasiswa": request.user}
        ).exists():
            raise ValidationError("Kamu sudah mengerjakan ini.")
        sesi = SesiAsesmen.objects.filter(
            id_mahasiswa=request.user, jenis=self.jenis, id_asesmen=obj.pk
        ).first()
        if not sesi:
            raise ValidationError("Buka soal terlebih dahulu.")
        if now > batas_waktu(obj, sesi) + TOLERANSI:
            raise ValidationError("Waktu pengerjaan sudah habis.")
        jawaban = request.data.get("jawaban") if isinstance(request.data, dict) else None
        if not isinstance(jawaban, dict):
            raise ValidationError({"jawaban": "Harus berupa objek {id_soal: 'A'|'B'|'C'|'D'}."})
        daftar = list(obj.soal.all())
        if not daftar:
            raise ValidationError("Belum ada soal.")
        benar = sum(
            1 for s in daftar
            if str(jawaban.get(str(s.id_soal), "")).strip().upper() == s.kunci_jawaban
        )
        skor = (Decimal(benar) * 100 / Decimal(len(daftar))).quantize(Decimal("0.01"))
        with transaction.atomic():
            hasil = self.hasil_model.objects.create(
                **{self.fk_name: obj, "id_mahasiswa": request.user, "skor": skor,
                   "waktu_submit": now}
            )
            Nilai.objects.create(
                id_dosen=obj.id_kelas.id_dosen, id_mahasiswa=request.user,
                id_kelas=obj.id_kelas, jenis=self.jenis, nilai=skor,
                feedback="Dinilai otomatis.", tanggal_dinilai=now,
                **{self.nilai_fk: hasil},
            )
        data = self.hasil_serializer(hasil).data
        data.update({"benar": benar, "total_soal": len(daftar)})
        return Response(data, status=status.HTTP_201_CREATED)


class KuisViewSet(AsesmenViewSet):
    """Dosen: Membuat Kuis. Mahasiswa: Mengerjakan Kuis."""
    queryset = Kuis.objects.order_by("-waktu_mulai")
    serializer_class = KuisSerializer
    filter_fields = ("id_kelas",)
    soal_model, hasil_model = SoalKuis, HasilKuis
    fk_name, jenis, nilai_fk = "id_kuis", "kuis", "id_hasil_kuis"
    soal_serializer, soal_mhs_serializer = SoalKuisSerializer, SoalKuisMahasiswaSerializer
    hasil_serializer = HasilKuisSerializer


class UjianViewSet(AsesmenViewSet):
    """Dosen: Membuat Ujian. Mahasiswa: Mengikuti Ujian."""
    queryset = Ujian.objects.order_by("-waktu_mulai")
    serializer_class = UjianSerializer
    filter_fields = ("id_kelas", "jenis")
    soal_model, hasil_model = SoalUjian, HasilUjian
    fk_name, jenis, nilai_fk = "id_ujian", "ujian", "id_hasil_ujian"
    soal_serializer, soal_mhs_serializer = SoalUjianSerializer, SoalUjianMahasiswaSerializer
    hasil_serializer = HasilUjianSerializer


class SoalKuisViewSet(KelasScopedViewSet):
    """Bank soal kuis (dosen). Mahasiswa memakai /kuis/{id}/soal/ agar kunci tidak bocor."""
    queryset = SoalKuis.objects.select_related("id_kuis").order_by("id_soal")
    serializer_class = SoalKuisSerializer
    permission_classes = [IsDosen]
    kelas_path = "id_kuis__id_kelas"
    filter_fields = ("id_kuis",)
    parent_field = "id_kuis"

    def get_permissions(self):
        # mahasiswa tidak boleh melihat soal (ada kunci jawaban)
        return [IsDosen()]

    def _kelas_dari_serializer(self, serializer):
        return serializer.validated_data[self.parent_field].id_kelas

    def perform_update(self, serializer):
        if self.parent_field in serializer.validated_data:
            cek_dosen_pengampu(self.request.user, self._kelas_dari_serializer(serializer))
        serializer.save()


class SoalUjianViewSet(SoalKuisViewSet):
    queryset = SoalUjian.objects.select_related("id_ujian").order_by("id_soal")
    serializer_class = SoalUjianSerializer
    kelas_path = "id_ujian__id_kelas"
    filter_fields = ("id_ujian",)
    parent_field = "id_ujian"


class _HasilBase(FilterQueryMixin, viewsets.ReadOnlyModelViewSet):
    """Melihat Hasil Kuis/Ujian: hanya mahasiswa, miliknya sendiri."""
    permission_classes = [IsMahasiswa]
    kelas_path = None

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == Users.MAHASISWA:
            return qs.filter(id_mahasiswa=user)
        if user.role == Users.DOSEN:
            return qs.filter(**{f"{self.kelas_path}__id_dosen": user})
        return qs


class HasilKuisViewSet(_HasilBase):
    queryset = HasilKuis.objects.select_related("id_kuis", "id_mahasiswa").order_by("-waktu_submit")
    serializer_class = HasilKuisSerializer
    kelas_path = "id_kuis__id_kelas"
    filter_fields = ("id_kuis", "id_mahasiswa")


class HasilUjianViewSet(_HasilBase):
    queryset = HasilUjian.objects.select_related("id_ujian", "id_mahasiswa").order_by("-waktu_submit")
    serializer_class = HasilUjianSerializer
    kelas_path = "id_ujian__id_kelas"
    filter_fields = ("id_ujian", "id_mahasiswa")


class NilaiViewSet(FilterQueryMixin, viewsets.ReadOnlyModelViewSet):
    """Melihat Nilai. (Dosen memberi nilai lewat /pengumpulan-tugas/{id}/beri-nilai/)"""
    queryset = Nilai.objects.select_related("id_mahasiswa", "id_dosen", "id_kelas").order_by("-tanggal_dinilai")
    serializer_class = NilaiSerializer
    permission_classes = [IsMahasiswa]
    filter_fields = ("id_kelas", "jenis", "id_mahasiswa")

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == Users.MAHASISWA:
            return qs.filter(id_mahasiswa=user)
        if user.role == Users.DOSEN:
            return qs.filter(id_kelas__id_dosen=user)
        return qs


# ================================================================ pengumuman
class PengumumanViewSet(FilterQueryMixin, viewsets.ModelViewSet):
    """Dosen: membuat/mengelola pengumuman kelasnya. Mahasiswa: melihat."""
    queryset = Pengumuman.objects.select_related("id_pembuat", "id_kelas").order_by("-tanggal")
    serializer_class = PengumumanSerializer
    permission_classes = [DosenWriteMahasiswaRead]
    filter_fields = ("id_kelas",)

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if self.request.method not in SAFE_METHODS:   # dosen hanya mengubah miliknya
            return qs.filter(id_pembuat=user)
        if user.role == Users.DOSEN:
            return qs.filter(
                Q(id_kelas__isnull=True) | Q(id_kelas__id_dosen=user) | Q(id_pembuat=user)
            ).distinct()
        return qs.filter(
            Q(id_kelas__isnull=True) | Q(id_kelas__anggota__id_mahasiswa=user)
        ).distinct()

    def _cek(self, serializer):
        user = self.request.user
        if user.role == Users.DOSEN:
            kelas = serializer.validated_data.get("id_kelas")
            if kelas is None:
                raise ValidationError({"id_kelas": "Dosen wajib memilih kelas."})
            cek_dosen_pengampu(user, kelas)

    def perform_create(self, serializer):
        self._cek(serializer)
        serializer.save(id_pembuat=self.request.user)

    def perform_update(self, serializer):
        if "id_kelas" in serializer.validated_data:
            self._cek(serializer)
        serializer.save()
