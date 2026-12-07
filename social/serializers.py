"""SERIALIZER modul Social (Django REST Framework) untuk aplikasi mobile Flutter.

Serializer = "penerjemah" dua arah antara objek Python dan JSON:
    - Output (Python -> JSON): serializer.data dikirim sebagai respons API.
    - Input  (JSON -> Python): serializer.is_valid() memvalidasi data yang dikirim aplikasi,
      mirip Django Forms di social/forms.py, lalu hasil bersihnya ada di serializer.validated_data.

Daftar serializer:
    UniversitySerializer        -> data kampus (untuk pilihan kampus)
    UserBriefSerializer         -> ringkasan user: id, username, kampus
    LeaderboardRowSerializer    -> satu baris leaderboard (dari services.leaderboard_rows)
    CampusRankSerializer        -> satu baris Campus War (dari services.ranked_campuses)
    FriendRowSerializer         -> satu teman + XP
    PendingRequestSerializer    -> permintaan teman masuk / keluar
    SearchResultSerializer      -> hasil pencarian user + status hubungan
    FriendRequestSerializer     -> INPUT kirim permintaan teman (username)
    FriendResponseSerializer    -> INPUT terima / tolak (action)
    CampusChoiceSerializer      -> INPUT pilih kampus (university)
    CanteenPinSerializer        -> satu pin kantin di peta Community
    CommunityPostSerializer     -> satu foto makanan di panel kantin
    ShareableLogSerializer      -> log scan milik user yang bisa dibagikan
    CommunityShareSerializer    -> INPUT bagikan foto makanan ke Community
    NearestSerializer           -> INPUT koordinat GPS untuk rekomendasi kantin
"""
import base64
import binascii
import io

from django.contrib.auth.models import User
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers

from scanner.models import FoodLog

from .community import MAX_PRICE, compress_photo
from .models import CampusMembership, Canteen, CommunityPost, Friendship, University


def campus_short_name(user):
    """Singkatan kampus user (contoh 'UI'), atau None kalau belum memilih kampus.

    user.campus adalah relasi OneToOne terbalik. Kalau barisnya tidak ada, Django melempar
    RelatedObjectDoesNotExist (turunan AttributeError), jadi getattr(..., None) aman dipakai.
    """
    membership = getattr(user, 'campus', None)
    return membership.university.short_name if membership else None


class UniversitySerializer(serializers.ModelSerializer):
    """ModelSerializer = field dibuat otomatis dari model (mirip ModelForm)."""

    class Meta:
        model = University
        fields = ['id', 'name', 'short_name', 'city']


class UserBriefSerializer(serializers.ModelSerializer):
    """Data user yang aman dibagikan ke user lain: TANPA email, password, dll."""

    # SerializerMethodField -> nilainya diambil dari method get_<nama_field>.
    campus = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'campus']

    def get_campus(self, user):
        return campus_short_name(user)


class LeaderboardRowSerializer(serializers.Serializer):
    """Satu baris leaderboard.

    Inputnya dict dari services.leaderboard_rows, contoh:
        {'pos': 1, 'user': <User>, 'scans': 5, 'avg': 420, 'kg': 2.1, 'is_me': False, 'gap': False}
    source='...' -> ambil nilai dari key/atribut lain. 'user.username' = dict['user'].username.
    """

    pos = serializers.IntegerField()
    username = serializers.CharField(source='user.username')
    campus = serializers.SerializerMethodField()
    scans = serializers.IntegerField()
    avg_co2 = serializers.IntegerField(source='avg')        # rata-rata gram CO2 per scan
    total_kg = serializers.FloatField(source='kg')          # total emisi dalam kg
    is_me = serializers.BooleanField()                      # baris milik user yang login?
    gap = serializers.BooleanField()                        # tampilkan "⋯" sebelum baris ini?

    def get_campus(self, row):
        return campus_short_name(row['user'])


class CampusRankSerializer(serializers.ModelSerializer):
    """Satu kampus di Campus War.

    Field selain id/name/short_name/city BUKAN kolom database: nilainya ditempel ke objek
    University oleh services.ranked_campuses (c.pos, c.avg_co2, ...). Karena itu ditulis manual
    dan read_only. Nilai None (kampus belum masuk peringkat) otomatis menjadi null di JSON.
    """

    pos = serializers.IntegerField(read_only=True)
    avg_co2 = serializers.IntegerField(read_only=True)
    scans = serializers.IntegerField(read_only=True)
    active_members = serializers.IntegerField(read_only=True)
    member_count = serializers.IntegerField(read_only=True)
    total_kg = serializers.FloatField(read_only=True)

    class Meta:
        model = University
        fields = ['id', 'name', 'short_name', 'city', 'pos', 'avg_co2', 'scans',
                  'active_members', 'member_count', 'total_kg']


class FriendRowSerializer(serializers.Serializer):
    """Satu teman: dict {'user': <User dengan atribut xp>, 'xp': int, 'friendship': <Friendship>}."""

    user = UserBriefSerializer()
    xp = serializers.IntegerField()
    # id Friendship dibutuhkan aplikasi untuk tombol "Hapus teman" (POST .../<id>/delete/).
    friendship_id = serializers.IntegerField(source='friendship.id')


class PendingRequestSerializer(serializers.ModelSerializer):
    """Permintaan teman yang masih menunggu (PENDING).

    `user` = "orang satunya" dilihat dari user yang login (lihat Friendship.other).
    User yang login dikirim lewat context: PendingRequestSerializer(qs, many=True, context={'me': me}).
    """

    user = serializers.SerializerMethodField()
    # Waktu kasar seperti di web, contoh "2 jam lalu".
    created_ago = serializers.SerializerMethodField()

    class Meta:
        model = Friendship
        fields = ['id', 'user', 'status', 'created_at', 'created_ago']

    def get_user(self, friendship):
        return UserBriefSerializer(friendship.other(self.context['me'])).data

    def get_created_ago(self, friendship):
        from .services import time_ago
        return time_ago(friendship.created_at)


class SearchResultSerializer(serializers.Serializer):
    """Hasil pencarian: dict {'user': <User>, 'status': 'none'|'friends'|'sent'|'received', 'friendship': ...}."""

    user = UserBriefSerializer()
    status = serializers.CharField()
    friendship_id = serializers.SerializerMethodField()

    def get_friendship_id(self, row):
        # friendship bisa None (belum pernah berhubungan) -> null di JSON.
        return row['friendship'].id if row['friendship'] else None


class FriendRequestSerializer(serializers.Serializer):
    """INPUT Create Friendship: aturan sama dengan FriendRequestForm (forms.py).

    Dipakai di api_views: FriendRequestSerializer(data=request.data, context={'sender': request.user})
    """

    username = serializers.CharField(max_length=150, error_messages={
        'required': 'Username wajib diisi.',
        'blank': 'Username wajib diisi.',
    })

    def validate_username(self, value):
        """Dipanggil otomatis oleh is_valid() (aturan DRF: validate_<nama_field>).

        Menyimpan User tujuan di self.receiver supaya view tidak perlu mencarinya lagi.
        """
        username = value.strip()
        receiver = User.objects.filter(username=username).first()
        if receiver is None:
            raise serializers.ValidationError(f'User "{username}" tidak ditemukan.')
        if receiver == self.context.get('sender'):
            raise serializers.ValidationError('Kamu tidak bisa menambahkan dirimu sendiri.')
        self.receiver = receiver
        return username


class FriendResponseSerializer(serializers.Serializer):
    """INPUT Update Friendship: hanya 'accept' (terima) atau 'reject' (tolak)."""

    action = serializers.ChoiceField(choices=['accept', 'reject'], error_messages={
        'required': 'Pilih terima atau tolak.',
        'invalid_choice': 'Pilihan harus terima atau tolak.',
    })


class CampusChoiceSerializer(serializers.ModelSerializer):
    """INPUT Create/Update CampusMembership. Field user diisi view dari user yang login."""

    class Meta:
        model = CampusMembership
        fields = ['university']
        # extra_kwargs -> mengatur field yang dibuat otomatis; di sini hanya pesan error-nya.
        extra_kwargs = {'university': {'error_messages': {
            'required': 'Pilih kampus dulu.',
            'null': 'Pilih kampus dulu.',
            'does_not_exist': 'Kampus tidak ditemukan.',
            'incorrect_type': 'Kampus tidak ditemukan.',
        }}}


# ---------- Community ----------

class CanteenPinSerializer(serializers.Serializer):
    """Satu pin kantin di peta. Inputnya dict dari services.canteen_pins."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    faculty = serializers.CharField()
    lat = serializers.FloatField()
    lng = serializers.FloatField()
    post_count = serializers.IntegerField()
    avg_co2 = serializers.IntegerField(allow_null=True)   # null -> belum ada foto
    status = serializers.CharField()                      # green / yellow / red / none


class CommunityPostSerializer(serializers.Serializer):
    """Satu foto makanan di panel kantin. Inputnya dict dari services.canteen_posts.

    photo_url dibuat absolut (https://...) oleh view supaya bisa langsung dibuka aplikasi.
    """

    id = serializers.IntegerField()
    photo_url = serializers.CharField()
    food_name = serializers.CharField(allow_blank=True)
    price = serializers.IntegerField(allow_null=True)
    co2 = serializers.IntegerField()
    status = serializers.CharField()
    username = serializers.CharField()
    time_ago = serializers.CharField()
    is_mine = serializers.BooleanField()


class ShareableLogSerializer(serializers.ModelSerializer):
    """Log scan milik user, untuk dipilih saat membagikan foto ke Community."""

    name = serializers.SerializerMethodField()
    time_ago = serializers.SerializerMethodField()
    shared = serializers.SerializerMethodField()

    class Meta:
        model = FoodLog
        fields = ['id', 'name', 'co2_grams', 'scanned_at', 'time_ago', 'shared']

    def get_name(self, log):
        if log.custom_name:
            return log.custom_name
        return log.food_item.name if log.food_item_id else 'Makanan'

    def get_time_ago(self, log):
        from .services import time_ago
        return time_ago(log.scanned_at)

    def get_shared(self, log):
        # Dihitung di view lewat annotate supaya tidak 1 query per log.
        return bool(getattr(log, 'share_count', 0))


MAX_PHOTO_BYTES = 5 * 1024 * 1024   # foto lebih dari 5 MB ditolak


class CommunityShareSerializer(serializers.Serializer):
    """INPUT bagikan foto makanan ke peta Community (versi mobile dari form di halaman scan web).

    Aturan (sama dengan web, ditambah pengecekan yang lebih ketat karena datang dari API):
        photo          : wajib, base64 gambar (boleh diawali "data:image/...;base64,"), maks 5 MB
        log_ids        : wajib, id log scan MILIK user ini yang belum pernah dibagikan
        canteen        : wajib, id kantin aktif ATAU "other"
        custom_location: wajib kalau canteen = "other" (maks 100 karakter)
        food_name      : opsional (maks 100), kosong -> gabungan nama makanan dari log
        price          : opsional, angka bulat Rp1 - Rp1.000.000
    Dipakai: CommunityShareSerializer(data=request.data, context={'user': request.user})
    """

    photo = serializers.CharField(error_messages={'required': 'Pilih foto makanannya dulu.',
                                                  'blank': 'Pilih foto makanannya dulu.'})
    log_ids = serializers.ListField(
        child=serializers.IntegerField(), allow_empty=False,
        error_messages={'required': 'Pilih minimal satu makanan dari log scan kamu.',
                        'empty': 'Pilih minimal satu makanan dari log scan kamu.',
                        'not_a_list': 'Pilih minimal satu makanan dari log scan kamu.'},
    )
    canteen = serializers.CharField(error_messages={'required': 'Pilih lokasi makanmu.',
                                                    'blank': 'Pilih lokasi makanmu.'})
    custom_location = serializers.CharField(max_length=100, required=False, allow_blank=True,
                                            error_messages={'max_length': 'Nama lokasi maksimal 100 karakter.'})
    food_name = serializers.CharField(max_length=100, required=False, allow_blank=True,
                                      error_messages={'max_length': 'Nama makanan maksimal 100 karakter.'})
    price = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=MAX_PRICE,
                                     error_messages={'invalid': 'Harga harus berupa angka.',
                                                     'min_value': 'Harga minimal Rp1.',
                                                     'max_value': 'Harga maksimal Rp1.000.000.'})

    def validate_photo(self, value):
        """Base64 -> bytes -> pastikan benar-benar gambar dan tidak terlalu besar."""
        data = value.split(',', 1)[1] if value.startswith('data:') else value
        try:
            raw = base64.b64decode(data, validate=True)
        except (binascii.Error, ValueError):
            raise serializers.ValidationError('Foto tidak bisa dibaca. Coba pilih foto lain.')
        if len(raw) > MAX_PHOTO_BYTES:
            raise serializers.ValidationError('Foto terlalu besar (maksimal 5 MB).')
        try:
            Image.open(io.BytesIO(raw)).verify()   # verify() -> error kalau bukan gambar
        except (UnidentifiedImageError, OSError, SyntaxError):
            raise serializers.ValidationError('File yang dipilih bukan gambar.')
        self.photo_bytes = raw
        return value

    def validate_log_ids(self, value):
        """Semua log harus milik user ini dan belum pernah dibagikan (cek kepemilikan)."""
        ids = list(dict.fromkeys(value))   # buang id kembar, urutan tetap
        found = FoodLog.objects.filter(pk__in=ids, user=self.context['user']).in_bulk()
        logs = [found[i] for i in ids if i in found]   # urutan sama dengan pilihan user
        if len(logs) != len(ids):
            raise serializers.ValidationError('Ada makanan yang tidak ditemukan di log scan kamu.')
        if CommunityPost.objects.filter(food_logs__in=logs).exists():
            raise serializers.ValidationError('Makanan ini sudah pernah dibagikan ke Community.')
        self.logs = logs
        return ids

    def validate_canteen(self, value):
        value = value.strip()
        if value == 'other':
            self.canteen = None
            return value
        canteen = Canteen.objects.filter(pk=int(value), is_active=True).first() if value.isdigit() else None
        if canteen is None:
            raise serializers.ValidationError('Kantin tidak ditemukan.')
        self.canteen = canteen
        return value

    def validate(self, attrs):
        """Pengecekan yang melibatkan lebih dari satu field."""
        if attrs['canteen'] == 'other' and not attrs.get('custom_location', '').strip():
            raise serializers.ValidationError({'custom_location': 'Tulis nama lokasinya, misal "warung dekat kos".'})
        return attrs

    def create(self, validated_data):
        """Dipanggil serializer.save(): simpan CommunityPost lalu hubungkan ke log scan."""
        logs = self.logs
        food_name = validated_data.get('food_name', '').strip()
        if not food_name:
            food_name = ', '.join(log.custom_name for log in logs if log.custom_name)[:100]
        post = CommunityPost.objects.create(
            user=self.context['user'],
            photo=compress_photo(self.photo_bytes),
            total_co2_grams=sum(log.co2_grams for log in logs),
            canteen=self.canteen,
            custom_location=validated_data.get('custom_location', '').strip() if self.canteen is None else '',
            food_name=food_name,
            price=validated_data.get('price'),
            is_shared=True,
        )
        post.food_logs.set(logs)
        return post


class NearestSerializer(serializers.Serializer):
    """INPUT koordinat GPS dari aplikasi (lat, lng, akurasi dalam meter)."""

    lat = serializers.FloatField(min_value=-90, max_value=90, error_messages={
        'required': 'lat dan lng wajib diisi.', 'invalid': 'lat dan lng wajib berupa angka.',
        'min_value': 'Koordinat tidak valid.', 'max_value': 'Koordinat tidak valid.'})
    lng = serializers.FloatField(min_value=-180, max_value=180, error_messages={
        'required': 'lat dan lng wajib diisi.', 'invalid': 'lat dan lng wajib berupa angka.',
        'min_value': 'Koordinat tidak valid.', 'max_value': 'Koordinat tidak valid.'})
    accuracy = serializers.FloatField(required=False, allow_null=True, min_value=0)


def first_error(serializer):
    """Pesan error pertama dari serializer, sebagai satu kalimat (pasangan forms.first_error).

    Error bisa bersarang (contoh error per elemen list: {0: ['...']}), jadi dibuka sampai
    ketemu teks pertama.
    """
    def first(value):
        if isinstance(value, dict):
            for item in value.values():
                return first(item)
            return None
        if isinstance(value, (list, tuple)):
            return first(value[0]) if value else None
        return str(value)
    return first(serializer.errors) or 'Data tidak valid.'
