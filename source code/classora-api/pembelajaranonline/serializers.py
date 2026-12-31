from decimal import Decimal

from django.contrib.auth.hashers import make_password
from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from .models import (
    AnggotaKelas, HasilKuis, HasilUjian, Kelas, Kuis, MataKuliah, Materi, Nilai,
    Pengumuman, PengumpulanTugas, SoalKuis, SoalUjian, Tugas, Ujian, Users,
)


def _role(serializer):
    return getattr(serializer.context["request"].user, "role", None)


def _user(serializer):
    return serializer.context["request"].user


# ---------------------------------------------------------------- Pengguna
class UsersSerializer(serializers.ModelSerializer):
    """Dipakai admin untuk Mengelola Data Pengguna."""

    class Meta:
        model = Users
        fields = ["id_user", "username", "nama", "email", "password", "role",
                  "nim_nip", "no_hp", "foto", "created_at"]
        extra_kwargs = {"password": {"write_only": True, "min_length": 8}}

    def validate_role(self, value):
        u = self.instance
        if u and value != u.role and (
            u.kelas_diampu.exists() or u.keanggotaan_kelas.exists()
            or u.nilai_diberikan.exists() or u.nilai_diterima.exists()
        ):
            raise serializers.ValidationError(
                "Role tidak bisa diubah karena pengguna masih terhubung ke kelas atau nilai."
            )
        return value

    def create(self, validated_data):
        validated_data["password"] = make_password(validated_data["password"])
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if "password" in validated_data:
            validated_data["password"] = make_password(validated_data["password"])
        return super().update(instance, validated_data)


class RegistrasiSerializer(serializers.ModelSerializer):
    class Meta:
        model = Users
        fields = ["id_user", "username", "nama", "email", "password", "role",
                  "nim_nip", "no_hp"]
        extra_kwargs = {"password": {"write_only": True, "min_length": 8}}

    def validate_role(self, value):
        if value not in settings.REGISTRASI_ROLE_DIIZINKAN:
            raise serializers.ValidationError(
                "Role ini tidak bisa dipakai untuk registrasi mandiri."
            )
        return value

    def create(self, validated_data):
        validated_data["password"] = make_password(validated_data["password"])
        return super().create(validated_data)


class ProfilSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, min_length=8)
    password_lama = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Users
        fields = ["id_user", "username", "nama", "email", "role", "nim_nip",
                  "no_hp", "foto", "created_at", "password", "password_lama"]
        read_only_fields = ["id_user", "role", "created_at"]

    def validate(self, attrs):
        if "password" in attrs:
            lama = attrs.get("password_lama")
            if not lama or not self.instance.check_password(lama):
                raise serializers.ValidationError(
                    {"password_lama": "Password lama salah atau belum diisi."}
                )
        attrs.pop("password_lama", None)
        return attrs

    def update(self, instance, validated_data):
        if "password" in validated_data:
            validated_data["password"] = make_password(validated_data["password"])
        return super().update(instance, validated_data)


# ----------------------------------------------------------- Mata kuliah/kelas
class MataKuliahSerializer(serializers.ModelSerializer):
    class Meta:
        model = MataKuliah
        fields = ["id_mk", "kode_mk", "nama_mk", "sks"]
        extra_kwargs = {"sks": {"min_value": 1}}


class KelasSerializer(serializers.ModelSerializer):
    kode_mk = serializers.CharField(source="id_mk.kode_mk", read_only=True)
    nama_mk = serializers.CharField(source="id_mk.nama_mk", read_only=True)
    nama_dosen = serializers.CharField(source="id_dosen.nama", read_only=True)
    jumlah_anggota = serializers.SerializerMethodField()
    sudah_bergabung = serializers.SerializerMethodField()

    class Meta:
        model = Kelas
        fields = ["id_kelas", "id_mk", "kode_mk", "nama_mk", "id_dosen", "nama_dosen",
                  "nama_kelas", "tahun_ajaran", "semester", "jumlah_anggota",
                  "sudah_bergabung"]

    def get_jumlah_anggota(self, obj):
        return obj.anggota.count()

    def get_sudah_bergabung(self, obj):
        if _role(self) != Users.MAHASISWA:
            return None
        return obj.anggota.filter(id_mahasiswa=_user(self)).exists()

    def validate_id_dosen(self, value):
        if value.role != Users.DOSEN:
            raise serializers.ValidationError("Pengguna yang dipilih bukan dosen.")
        return value


class AnggotaKelasSerializer(serializers.ModelSerializer):
    nama_mahasiswa = serializers.CharField(source="id_mahasiswa.nama", read_only=True)
    nim_nip = serializers.CharField(source="id_mahasiswa.nim_nip", read_only=True)

    class Meta:
        model = AnggotaKelas
        fields = ["id_anggota", "id_kelas", "id_mahasiswa", "nama_mahasiswa", "nim_nip"]

    def validate_id_mahasiswa(self, value):
        if value.role != Users.MAHASISWA:
            raise serializers.ValidationError("Pengguna yang dipilih bukan mahasiswa.")
        return value


# --------------------------------------------------------------------- Materi
class MateriSerializer(serializers.ModelSerializer):
    class Meta:
        model = Materi
        fields = ["id_materi", "id_kelas", "judul", "deskripsi", "file_materi",
                  "tanggal_upload"]


# ----------------------------------------------------------------- Pengumuman
class PengumumanSerializer(serializers.ModelSerializer):
    nama_pembuat = serializers.CharField(source="id_pembuat.nama", read_only=True)

    class Meta:
        model = Pengumuman
        fields = ["id_pengumuman", "id_pembuat", "nama_pembuat", "id_kelas", "judul",
                  "isi", "tanggal"]
        read_only_fields = ["id_pembuat", "tanggal"]


# ---------------------------------------------------------------------- Tugas
class TugasSerializer(serializers.ModelSerializer):
    sudah_dikumpulkan = serializers.SerializerMethodField()

    class Meta:
        model = Tugas
        fields = ["id_tugas", "id_kelas", "judul", "deskripsi", "file_soal", "tenggat",
                  "created_at", "sudah_dikumpulkan"]
        read_only_fields = ["created_at"]

    def get_sudah_dikumpulkan(self, obj):
        if _role(self) != Users.MAHASISWA:
            return None
        return obj.pengumpulan.filter(id_mahasiswa=_user(self)).exists()


class PengumpulanTugasSerializer(serializers.ModelSerializer):
    nama_mahasiswa = serializers.CharField(source="id_mahasiswa.nama", read_only=True)
    judul_tugas = serializers.CharField(source="id_tugas.judul", read_only=True)
    nilai = serializers.SerializerMethodField()
    feedback = serializers.SerializerMethodField()

    class Meta:
        model = PengumpulanTugas
        fields = ["id_pengumpulan", "id_tugas", "judul_tugas", "id_mahasiswa",
                  "nama_mahasiswa", "file_jawaban", "jawaban_teks", "waktu_kumpul",
                  "status", "nilai", "feedback"]
        read_only_fields = ["id_mahasiswa", "waktu_kumpul", "status"]

    def _nilai_obj(self, obj):
        return obj.nilai.first()

    def get_nilai(self, obj):
        n = self._nilai_obj(obj)
        return str(n.nilai) if n else None

    def get_feedback(self, obj):
        n = self._nilai_obj(obj)
        return n.feedback if n else None

    def validate(self, attrs):
        user = _user(self)
        tugas = attrs.get("id_tugas") or (self.instance and self.instance.id_tugas)
        if not tugas.id_kelas.anggota.filter(id_mahasiswa=user).exists():
            raise serializers.ValidationError("Kamu bukan anggota kelas tugas ini.")
        if self.instance is None:
            if PengumpulanTugas.objects.filter(id_tugas=tugas, id_mahasiswa=user).exists():
                raise serializers.ValidationError(
                    "Tugas ini sudah dikumpulkan. Gunakan PATCH untuk mengirim ulang."
                )
        else:
            if "id_tugas" in attrs and attrs["id_tugas"] != self.instance.id_tugas:
                raise serializers.ValidationError({"id_tugas": "Tugas tidak boleh diganti."})
            if self.instance.nilai.exists():
                raise serializers.ValidationError(
                    "Pengumpulan sudah dinilai dan tidak bisa diubah."
                )
        file_ = attrs.get("file_jawaban", getattr(self.instance, "file_jawaban", None))
        teks = attrs.get("jawaban_teks", getattr(self.instance, "jawaban_teks", ""))
        if not file_ and not teks:
            raise serializers.ValidationError("Isi jawaban teks atau unggah file jawaban.")
        return attrs

    def _isi_waktu_status(self, validated_data, tugas):
        now = timezone.now()
        validated_data["waktu_kumpul"] = now
        validated_data["status"] = (
            PengumpulanTugas.TEPAT_WAKTU if now <= tugas.tenggat
            else PengumpulanTugas.TERLAMBAT
        )

    def create(self, validated_data):
        validated_data["id_mahasiswa"] = _user(self)
        self._isi_waktu_status(validated_data, validated_data["id_tugas"])
        return super().create(validated_data)

    def update(self, instance, validated_data):
        self._isi_waktu_status(validated_data, instance.id_tugas)
        return super().update(instance, validated_data)


class BeriNilaiSerializer(serializers.Serializer):
    nilai = serializers.DecimalField(max_digits=5, decimal_places=2,
                                     min_value=Decimal("0"), max_value=Decimal("100"))
    feedback = serializers.CharField(required=False, allow_blank=True, default="")


# ----------------------------------------------------- Kuis / Ujian (+ soal)
class KuisSerializer(serializers.ModelSerializer):
    sudah_dikerjakan = serializers.SerializerMethodField()
    jumlah_soal = serializers.SerializerMethodField()

    class Meta:
        model = Kuis
        fields = ["id_kuis", "id_kelas", "judul", "deskripsi", "waktu_mulai",
                  "waktu_selesai", "durasi_menit", "jumlah_soal", "sudah_dikerjakan"]
        extra_kwargs = {"durasi_menit": {"min_value": 1, "max_value": 1440}}

    def get_jumlah_soal(self, obj):
        return obj.soal.count()

    def get_sudah_dikerjakan(self, obj):
        if _role(self) != Users.MAHASISWA:
            return None
        return obj.hasil.filter(id_mahasiswa=_user(self)).exists()

    def validate(self, attrs):
        mulai = attrs.get("waktu_mulai", getattr(self.instance, "waktu_mulai", None))
        selesai = attrs.get("waktu_selesai", getattr(self.instance, "waktu_selesai", None))
        if mulai and selesai and selesai <= mulai:
            raise serializers.ValidationError("waktu_selesai harus setelah waktu_mulai.")
        return attrs


class UjianSerializer(serializers.ModelSerializer):
    sudah_dikerjakan = serializers.SerializerMethodField()
    jumlah_soal = serializers.SerializerMethodField()

    class Meta:
        model = Ujian
        fields = ["id_ujian", "id_kelas", "judul", "jenis", "waktu_mulai",
                  "waktu_selesai", "durasi_menit", "jumlah_soal", "sudah_dikerjakan"]
        extra_kwargs = {"durasi_menit": {"min_value": 1, "max_value": 1440}}

    get_jumlah_soal = KuisSerializer.get_jumlah_soal
    get_sudah_dikerjakan = KuisSerializer.get_sudah_dikerjakan
    validate = KuisSerializer.validate


_SOAL_FIELDS = ["id_soal", "pertanyaan", "opsi_a", "opsi_b", "opsi_c", "opsi_d"]


class SoalKuisSerializer(serializers.ModelSerializer):
    """Untuk dosen/admin (menyertakan kunci jawaban)."""
    class Meta:
        model = SoalKuis
        fields = _SOAL_FIELDS[:1] + ["id_kuis"] + _SOAL_FIELDS[1:] + ["kunci_jawaban"]


class SoalKuisMahasiswaSerializer(serializers.ModelSerializer):
    class Meta:
        model = SoalKuis
        fields = _SOAL_FIELDS


class SoalUjianSerializer(serializers.ModelSerializer):
    class Meta:
        model = SoalUjian
        fields = _SOAL_FIELDS[:1] + ["id_ujian"] + _SOAL_FIELDS[1:] + ["kunci_jawaban"]


class SoalUjianMahasiswaSerializer(serializers.ModelSerializer):
    class Meta:
        model = SoalUjian
        fields = _SOAL_FIELDS


class HasilKuisSerializer(serializers.ModelSerializer):
    nama_mahasiswa = serializers.CharField(source="id_mahasiswa.nama", read_only=True)
    judul = serializers.CharField(source="id_kuis.judul", read_only=True)

    class Meta:
        model = HasilKuis
        fields = ["id_hasil_kuis", "id_kuis", "judul", "id_mahasiswa", "nama_mahasiswa",
                  "skor", "waktu_submit"]


class HasilUjianSerializer(serializers.ModelSerializer):
    nama_mahasiswa = serializers.CharField(source="id_mahasiswa.nama", read_only=True)
    judul = serializers.CharField(source="id_ujian.judul", read_only=True)

    class Meta:
        model = HasilUjian
        fields = ["id_hasil_ujian", "id_ujian", "judul", "id_mahasiswa",
                  "nama_mahasiswa", "skor", "waktu_submit"]


# ---------------------------------------------------------------------- Nilai
class NilaiSerializer(serializers.ModelSerializer):
    nama_mahasiswa = serializers.CharField(source="id_mahasiswa.nama", read_only=True)
    nama_dosen = serializers.CharField(source="id_dosen.nama", read_only=True)
    nama_kelas = serializers.CharField(source="id_kelas.nama_kelas", read_only=True)

    class Meta:
        model = Nilai
        fields = ["id_nilai", "id_dosen", "nama_dosen", "id_mahasiswa", "nama_mahasiswa",
                  "id_kelas", "nama_kelas", "jenis", "id_pengumpulan", "id_hasil_kuis",
                  "id_hasil_ujian", "nilai", "feedback", "tanggal_dinilai"]
