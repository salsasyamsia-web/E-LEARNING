from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.utils import timezone


class Users(models.Model):
    ADMIN, DOSEN, MAHASISWA = "admin", "dosen", "mahasiswa"
    ROLE_CHOICES = [
        (ADMIN, "Admin"),
        (DOSEN, "Dosen"),
        (MAHASISWA, "Mahasiswa"),
    ]

    id_user = models.AutoField(primary_key=True)
    nama = models.CharField(max_length=50)
    email = models.EmailField(max_length=50, unique=True)
    username = models.CharField(max_length=25, unique=True)
    password = models.CharField(max_length=100)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    nim_nip = models.CharField(max_length=20, blank=True, null=True)
    no_hp = models.CharField(max_length=15, blank=True, null=True)
    foto = models.FileField(upload_to="foto/", max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "users"

    # --- dibutuhkan DRF agar objek ini bisa dipakai sebagai request.user ---
    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    def __str__(self):
        return f"{self.nama} ({self.role})"


class MataKuliah(models.Model):
    id_mk = models.AutoField(primary_key=True)
    kode_mk = models.CharField(max_length=15, unique=True)
    nama_mk = models.CharField(max_length=50)
    sks = models.IntegerField()

    class Meta:
        db_table = "mata_kuliah"

    def __str__(self):
        return f"{self.kode_mk} - {self.nama_mk}"


class Kelas(models.Model):
    id_kelas = models.AutoField(primary_key=True)
    id_mk = models.ForeignKey(
        MataKuliah, on_delete=models.PROTECT, related_name="kelas", db_column="id_mk"
    )
    id_dosen = models.ForeignKey(
        Users,
        on_delete=models.PROTECT,
        related_name="kelas_diampu",
        db_column="id_dosen",
        limit_choices_to={"role": Users.DOSEN},
    )
    nama_kelas = models.CharField(max_length=50)
    tahun_ajaran = models.CharField(max_length=10)
    semester = models.CharField(max_length=10)

    class Meta:
        db_table = "kelas"

    def __str__(self):
        return self.nama_kelas


class AnggotaKelas(models.Model):
    id_anggota = models.AutoField(primary_key=True)
    id_kelas = models.ForeignKey(
        Kelas, on_delete=models.CASCADE, related_name="anggota", db_column="id_kelas"
    )
    id_mahasiswa = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        related_name="keanggotaan_kelas",
        db_column="id_mahasiswa",
        limit_choices_to={"role": Users.MAHASISWA},
    )

    class Meta:
        db_table = "anggota_kelas"
        constraints = [
            models.UniqueConstraint(
                fields=["id_kelas", "id_mahasiswa"], name="uniq_anggota_kelas"
            )
        ]

    def __str__(self):
        return f"{self.id_mahasiswa} @ {self.id_kelas}"


class Materi(models.Model):
    id_materi = models.AutoField(primary_key=True)
    id_kelas = models.ForeignKey(
        Kelas, on_delete=models.CASCADE, related_name="materi", db_column="id_kelas"
    )
    judul = models.CharField(max_length=100)
    deskripsi = models.TextField(blank=True)
    file_materi = models.FileField(upload_to="materi/", max_length=100, blank=True)
    tanggal_upload = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "materi"

    def __str__(self):
        return self.judul


class Pengumuman(models.Model):
    id_pengumuman = models.AutoField(primary_key=True)
    id_pembuat = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        related_name="pengumuman_dibuat",
        db_column="id_pembuat",
    )
    id_kelas = models.ForeignKey(
        Kelas,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="pengumuman",
        db_column="id_kelas",
    )
    judul = models.CharField(max_length=100)
    isi = models.TextField()
    tanggal = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pengumuman"

    def __str__(self):
        return self.judul


class Tugas(models.Model):
    id_tugas = models.AutoField(primary_key=True)
    id_kelas = models.ForeignKey(
        Kelas, on_delete=models.CASCADE, related_name="tugas", db_column="id_kelas"
    )
    judul = models.CharField(max_length=100)
    deskripsi = models.TextField(blank=True)
    file_soal = models.FileField(upload_to="tugas/soal/", max_length=100, blank=True)
    tenggat = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tugas"

    def __str__(self):
        return self.judul


class PengumpulanTugas(models.Model):
    TEPAT_WAKTU, TERLAMBAT = "tepat waktu", "terlambat"
    STATUS_CHOICES = [(TEPAT_WAKTU, "Tepat waktu"), (TERLAMBAT, "Terlambat")]

    id_pengumpulan = models.AutoField(primary_key=True)
    id_tugas = models.ForeignKey(
        Tugas, on_delete=models.CASCADE, related_name="pengumpulan", db_column="id_tugas"
    )
    id_mahasiswa = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        related_name="pengumpulan_tugas",
        db_column="id_mahasiswa",
    )
    file_jawaban = models.FileField(
        upload_to="tugas/jawaban/", max_length=100, blank=True
    )
    jawaban_teks = models.TextField(blank=True)
    waktu_kumpul = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES)

    class Meta:
        db_table = "pengumpulan_tugas"
        constraints = [
            models.UniqueConstraint(
                fields=["id_tugas", "id_mahasiswa"], name="uniq_pengumpulan_tugas"
            )
        ]

    def __str__(self):
        return f"{self.id_mahasiswa} -> {self.id_tugas}"


class Kuis(models.Model):
    id_kuis = models.AutoField(primary_key=True)
    id_kelas = models.ForeignKey(
        Kelas, on_delete=models.CASCADE, related_name="kuis", db_column="id_kelas"
    )
    judul = models.CharField(max_length=100)
    deskripsi = models.TextField(blank=True)
    waktu_mulai = models.DateTimeField()
    waktu_selesai = models.DateTimeField()
    durasi_menit = models.IntegerField()

    class Meta:
        db_table = "kuis"
        verbose_name_plural = "kuis"

    def __str__(self):
        return self.judul


JAWABAN_CHOICES = [("A", "A"), ("B", "B"), ("C", "C"), ("D", "D")]


class SoalKuis(models.Model):
    id_soal = models.AutoField(primary_key=True)
    id_kuis = models.ForeignKey(
        Kuis, on_delete=models.CASCADE, related_name="soal", db_column="id_kuis"
    )
    pertanyaan = models.TextField()
    opsi_a = models.CharField(max_length=100)
    opsi_b = models.CharField(max_length=100)
    opsi_c = models.CharField(max_length=100)
    opsi_d = models.CharField(max_length=100)
    kunci_jawaban = models.CharField(max_length=1, choices=JAWABAN_CHOICES)

    class Meta:
        db_table = "soal_kuis"
        verbose_name_plural = "soal kuis"


class HasilKuis(models.Model):
    id_hasil_kuis = models.AutoField(primary_key=True)
    id_kuis = models.ForeignKey(
        Kuis, on_delete=models.CASCADE, related_name="hasil", db_column="id_kuis"
    )
    id_mahasiswa = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        related_name="hasil_kuis",
        db_column="id_mahasiswa",
    )
    skor = models.DecimalField(max_digits=5, decimal_places=2)
    waktu_submit = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "hasil_kuis"
        verbose_name_plural = "hasil kuis"
        constraints = [
            models.UniqueConstraint(
                fields=["id_kuis", "id_mahasiswa"], name="uniq_hasil_kuis"
            )
        ]


class Ujian(models.Model):
    UTS, UAS = "UTS", "UAS"
    JENIS_CHOICES = [(UTS, "UTS"), (UAS, "UAS")]

    id_ujian = models.AutoField(primary_key=True)
    id_kelas = models.ForeignKey(
        Kelas, on_delete=models.CASCADE, related_name="ujian", db_column="id_kelas"
    )
    judul = models.CharField(max_length=100)
    jenis = models.CharField(max_length=3, choices=JENIS_CHOICES)
    waktu_mulai = models.DateTimeField()
    waktu_selesai = models.DateTimeField()
    durasi_menit = models.IntegerField()

    class Meta:
        db_table = "ujian"
        verbose_name_plural = "ujian"

    def __str__(self):
        return f"{self.jenis} - {self.judul}"


class SoalUjian(models.Model):
    id_soal = models.AutoField(primary_key=True)
    id_ujian = models.ForeignKey(
        Ujian, on_delete=models.CASCADE, related_name="soal", db_column="id_ujian"
    )
    pertanyaan = models.TextField()
    opsi_a = models.CharField(max_length=100)
    opsi_b = models.CharField(max_length=100)
    opsi_c = models.CharField(max_length=100)
    opsi_d = models.CharField(max_length=100)
    kunci_jawaban = models.CharField(max_length=1, choices=JAWABAN_CHOICES)

    class Meta:
        db_table = "soal_ujian"
        verbose_name_plural = "soal ujian"


class HasilUjian(models.Model):
    id_hasil_ujian = models.AutoField(primary_key=True)
    id_ujian = models.ForeignKey(
        Ujian, on_delete=models.CASCADE, related_name="hasil", db_column="id_ujian"
    )
    id_mahasiswa = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        related_name="hasil_ujian",
        db_column="id_mahasiswa",
    )
    skor = models.DecimalField(max_digits=5, decimal_places=2)
    waktu_submit = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "hasil_ujian"
        verbose_name_plural = "hasil ujian"
        constraints = [
            models.UniqueConstraint(
                fields=["id_ujian", "id_mahasiswa"], name="uniq_hasil_ujian"
            )
        ]


class Nilai(models.Model):
    JENIS_CHOICES = [("tugas", "Tugas"), ("kuis", "Kuis"), ("ujian", "Ujian")]

    id_nilai = models.AutoField(primary_key=True)
    id_dosen = models.ForeignKey(
        Users,
        on_delete=models.PROTECT,
        related_name="nilai_diberikan",
        db_column="id_dosen",
    )
    id_mahasiswa = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        related_name="nilai_diterima",
        db_column="id_mahasiswa",
    )
    id_kelas = models.ForeignKey(
        Kelas, on_delete=models.CASCADE, related_name="nilai", db_column="id_kelas"
    )
    jenis = models.CharField(max_length=10, choices=JENIS_CHOICES)
    id_pengumpulan = models.ForeignKey(
        PengumpulanTugas,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="nilai",
        db_column="id_pengumpulan",
    )
    id_hasil_kuis = models.ForeignKey(
        HasilKuis,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="nilai",
        db_column="id_hasil_kuis",
    )
    id_hasil_ujian = models.ForeignKey(
        HasilUjian,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="nilai",
        db_column="id_hasil_ujian",
    )
    nilai = models.DecimalField(max_digits=5, decimal_places=2)
    feedback = models.TextField(blank=True)
    tanggal_dinilai = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "nilai"
        verbose_name_plural = "nilai"


class SesiAsesmen(models.Model):
    """Waktu mahasiswa pertama kali membuka soal kuis/ujian (untuk batas durasi)."""
    id_sesi = models.AutoField(primary_key=True)
    id_mahasiswa = models.ForeignKey(
        Users, on_delete=models.CASCADE, related_name="sesi_asesmen",
        db_column="id_mahasiswa",
    )
    jenis = models.CharField(max_length=10)
    id_asesmen = models.IntegerField()
    waktu_mulai = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "sesi_asesmen"
        constraints = [
            models.UniqueConstraint(
                fields=["id_mahasiswa", "jenis", "id_asesmen"], name="uniq_sesi_asesmen"
            )
        ]
