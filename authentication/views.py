import json
import secrets
import time
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from scanner.models import FoodLog

from .forms import (
    ForgotPasswordForm,
    LoginForm,
    NewPasswordForm,
    OtpForm,
    RegisterForm,
)

OTP_SESSION_KEY = 'password_reset'
OTP_LIFETIME_SECONDS = 600
OTP_MAX_ATTEMPTS = 5


def register_view(request):
    if request.content_type == 'application/json' or request.headers.get('Accept') == 'application/json':
        from . import api_views
        return api_views.api_register(request)

    if request.user.is_authenticated:
        return redirect('gamification:dashboard')

    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f'Selamat datang, {user.username}!')
        return redirect('gamification:dashboard')

    return render(request, 'authentication/register.html', {'form': form})


# Empat piring yang dipakai adegan 3D di halaman depan. Nama lauknya adalah
# kunci ke tabel scanner.FoodItem: angka karbonnya dibaca dari sana saat
# halaman dirender, tidak ditulis ulang di sini, supaya kalau tim mengoreksi
# satu baris di basis data, halaman depan ikut berubah dan tidak pernah
# memajang angka yang sudah tidak dipakai aplikasinya sendiri.
_PIRING_DEPAN = [
    {
        'berkas': 'opor-nasi',
        'nama': 'Nasi putih dan opor ayam',
        'item': ['Nasi Putih', 'Opor Ayam'],
        'tukar': ('Opor Ayam', 'Tempe Goreng'),
    },
    {
        'berkas': 'geprek-nasi',
        'nama': 'Nasi putih dan ayam geprek',
        'item': ['Nasi Putih', 'Geprek Ayam'],
        'tukar': ('Geprek Ayam', 'Tahu Goreng'),
    },
    {
        'berkas': 'opor-telur',
        'nama': 'Opor ayam dan telur rebus',
        'item': ['Opor Ayam', 'Telur Rebus', 'Telur Rebus'],
        'tukar': ('Opor Ayam', 'Tempe Bacem'),
    },
    {
        'berkas': 'nasi-uduk-telur',
        'nama': 'Nasi uduk dan telur rebus',
        'item': ['Nasi Uduk', 'Telur Rebus'],
        'tukar': None,
    },
]


def _susun_piring_depan():
    """Mengubah _PIRING_DEPAN jadi data siap pakai untuk adegan di halaman depan.

    Piring yang salah satu lauknya tidak ada di basis data dilewati, bukan
    diisi angka cadangan: lebih baik halaman menampilkan tiga piring yang
    angkanya benar daripada empat yang satu di antaranya karangan.
    """
    from scanner.models import FoodItem

    nama_dibutuhkan = set()
    for p in _PIRING_DEPAN:
        nama_dibutuhkan.update(p['item'])
        if p['tukar']:
            nama_dibutuhkan.update(p['tukar'])
    tabel = {f.name: f for f in FoodItem.objects.filter(name__in=nama_dibutuhkan)}

    hasil = []
    for p in _PIRING_DEPAN:
        if any(n not in tabel for n in p['item']):
            continue

        # Lauk yang muncul dua kali digabung jadi satu baris berjumlah,
        # bukan dua baris kembar: dua "Telur Rebus 198 g" berurutan terbaca
        # seperti kesalahan tampilan, bukan seperti dua butir telur.
        baris, total, urut = [], 0.0, {}
        for nama in p['item']:
            f = tabel[nama]
            total += f.co2_per_serving_grams
            if nama in urut:
                b = urut[nama]
                b['jumlah'] += 1
                b['gram'] = round(f.co2_per_serving_grams * b['jumlah'])
                b['nama'] = f'{f.name} x{b["jumlah"]}'
            else:
                b = {
                    'nama': f.name,
                    'gram': round(f.co2_per_serving_grams),
                    'porsi': f.serving_size_description,
                    'jumlah': 1,
                }
                urut[nama] = b
                baris.append(b)

        saran = None
        if p['tukar'] and all(n in tabel for n in p['tukar']):
            dari, ke = (tabel[n] for n in p['tukar'])
            hemat = dari.co2_per_serving_grams - ke.co2_per_serving_grams
            if hemat > 0:
                saran = {
                    'dari': dari.name,
                    'ke': ke.name,
                    'hemat': round(hemat),
                }

        bulat_total = round(total)
        hasil.append({
            'berkas': p['berkas'],
            'nama': p['nama'],
            'item': baris,
            'total': bulat_total,
            # Pemisah ribuan ditulis di sini, bukan lewat filter intcomma,
            # karena intcomma memakai koma sementara penulisan angka Indonesia
            # memakai titik.
            'total_tampil': f'{bulat_total:,}'.replace(',', '.'),
            'saran': saran,
            # Kalimatnya disusun sekali di sini. Template dan adegan 3D
            # sama-sama memakainya, dan kalau masing-masing menyusun sendiri,
            # suatu saat keduanya akan berbeda bunyi untuk data yang sama.
            'saran_teks': (
                'Tukar {} dengan {}, hemat {} g.'.format(
                    saran['dari'].lower(), saran['ke'].lower(), saran['hemat'])
                if saran else ''
            ),
            'sumber': sorted({tabel[n].source for n in p['item']}),
        })
    return hasil


def _angka_id(n, desimal=0):
    """Menulis angka dengan cara Indonesia: titik ribuan, koma desimal."""
    teks = f'{n:,.{desimal}f}'
    return teks.replace(',', '\u00A0').replace('.', ',').replace('\u00A0', '.')


def _rentang_emisi():
    """Sebaran emisi dari tabel FoodItem, untuk bagian "Jaraknya sejauh ini".

    Semua angka dibaca dari basis data, tidak satu pun ditulis di template.
    Yang ditampilkan adalah hal yang memang menarik dari datanya sendiri:
    jarak antara yang paling rendah dan yang paling tinggi ternyata ribuan
    kali lipat, dan itu baru terbaca kalau angkanya disandingkan.
    """
    from scanner.models import FoodItem

    urut = list(
        FoodItem.objects
        .exclude(co2_per_serving_grams__isnull=True)
        .exclude(co2_per_serving_grams=0)
        .order_by('co2_per_serving_grams')
        .values_list('name', 'co2_per_serving_grams', 'category')
    )
    if len(urut) < 6:
        return None

    tertinggi = urut[-1][1]

    def baris(r):
        nama, g, kategori = r
        # Lebar batang memakai akar pangkat tiga, bukan skala lurus: dengan
        # jarak 0,3 sampai 3.150 g, skala lurus membuat semua yang rendah
        # jadi garis tak terlihat, padahal justru jaraknya yang mau dibaca.
        #
        # Angkanya bulat, bukan pecahan, karena LANGUAGE_CODE proyek ini 'id'
        # dan Django menulis pecahan dengan koma. "--lebar:4,6%" bukan CSS
        # yang sah, dan browser membuang seluruh aturan itu, jadi batangnya
        # melebar penuh dan grafiknya berbohong.
        return {
            'nama': nama,
            'kategori': kategori,
            'gram_tampil': _angka_id(g, 0 if g >= 10 else 1),
            'lebar': int(round((g / tertinggi) ** (1 / 3) * 100)),
        }

    jumlah = FoodItem.objects.count()
    jumlah_lokal = FoodItem.objects.filter(is_indonesian=True).count()

    return {
        'bawah': [baris(r) for r in urut[:3]],
        'atas': [baris(r) for r in reversed(urut[-3:])],
        'jumlah': jumlah,
        'jumlah_lokal': jumlah_lokal,
        # Bilangan bulat, bukan pecahan: nilainya masuk ke custom property CSS,
        # dan dengan LANGUAGE_CODE 'id' Django menulis pecahan memakai koma,
        # yang membuat deklarasi CSS-nya tidak sah dan dibuang browser.
        'persen_lokal': round(jumlah_lokal * 100 / jumlah) if jumlah else 0,
        'jumlah_kategori': (
            FoodItem.objects.exclude(category='').values('category').distinct().count()
        ),
        'kelipatan': _angka_id(round(urut[-1][1] / urut[0][1])),
    }


# Modul yang benar-benar ada di aplikasi ini, bukan daftar fitur yang dikarang.
# Tiap baris menunjuk ke satu app Django di repo yang sama.
_MODUL = [
    {'nama': 'Scan', 'app': 'scanner',
     'isi': 'Foto piringmu, lauknya dikenali satu per satu, emisinya dijumlahkan.'},
    {'nama': 'Misi dan streak', 'app': 'challenge',
     'isi': 'Misi harian, streak yang bisa dibekukan kalau sehari terlewat.'},
    {'nama': 'Lencana', 'app': 'gamification',
     'isi': 'XP, level, dan lencana yang terbuka sendiri saat syaratnya terpenuhi.'},
    {'nama': 'Cerita', 'app': 'story',
     'isi': 'Komik bersambung yang episodenya terbuka mengikuti levelmu.'},
    {'nama': 'Kampus dan teman', 'app': 'social',
     'isi': 'Peringkat antar kampus, kantin, dan catatan teman yang kamu ikuti.'},
]


def landing_view(request):
    """Halaman depan untuk tamu.

    Dulu `/` selalu merender dashboard, dan tamu mendapat kerangka dashboard
    tanpa isi: tidak menjelaskan apa pun dan tidak mengajak mendaftar.
    """
    piring = _susun_piring_depan()
    return render(request, 'authentication/landing.html', {
        'piring': piring,
        'piring_json': json.dumps(piring, ensure_ascii=False),
        'rentang': _rentang_emisi(),
        'modul': _MODUL,
    })


def login_view(request):
    if request.content_type == 'application/json' or request.headers.get('Accept') == 'application/json':
        from . import api_views
        return api_views.api_login(request)

    if request.user.is_authenticated:
        return redirect('gamification:dashboard')

    next_url = request.POST.get('next') or request.GET.get('next') or ''
    if not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = ''

    form = LoginForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        identifier = form.cleaned_data['identifier'].strip()
        username = identifier
        if '@' in identifier:
            match = User.objects.filter(email__iexact=identifier).first()
            if match:
                username = match.get_username()

        user = authenticate(request, username=username, password=form.cleaned_data['password'])
        if user is not None:
            login(request, user)
            if not form.cleaned_data['remember']:
                request.session.set_expiry(0)
            return redirect(next_url or 'gamification:dashboard')
        form.add_error(None, 'Email/username atau password salah.')

    return render(request, 'authentication/login.html', {'form': form, 'next': next_url})


def logout_view(request):
    if request.content_type == 'application/json' or request.headers.get('Accept') == 'application/json':
        from . import api_views
        return api_views.api_logout(request)

    logout(request)
    messages.success(request, 'Kamu sudah keluar.')
    return redirect('authentication:login')


def forgot_password_view(request):
    form = ForgotPasswordForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        email = form.cleaned_data['email'].strip().lower()
        user = User.objects.filter(email__iexact=email).first()
        code = f'{secrets.randbelow(10 ** 6):06d}'

        if user:
            send_mail(
                subject='Kode verifikasi Suap.in',
                message=(
                    f'Halo {user.username},\n\n'
                    f'Kode verifikasi untuk reset password kamu adalah: {code}\n'
                    f'Kode berlaku selama {OTP_LIFETIME_SECONDS // 60} menit.\n\n'
                    'Abaikan email ini jika kamu tidak merasa memintanya.'
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=True,
            )

        request.session[OTP_SESSION_KEY] = {
            'user_id': user.pk if user else None,
            'email': email,
            'code': code,
            'expires': time.time() + OTP_LIFETIME_SECONDS,
            'attempts': 0,
            'verified': False,
        }
        return redirect('authentication:verify_otp')

    return render(request, 'authentication/forgot_password.html', {'form': form})


def verify_otp_view(request):
    state = request.session.get(OTP_SESSION_KEY)
    if not state:
        return redirect('authentication:forgot_password')

    form = OtpForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        if time.time() > state['expires'] or state['attempts'] >= OTP_MAX_ATTEMPTS:
            request.session.pop(OTP_SESSION_KEY, None)
            messages.error(request, 'Kode sudah kedaluwarsa. Minta kode baru.')
            return redirect('authentication:forgot_password')

        if state['user_id'] and secrets.compare_digest(form.cleaned_data['code'], state['code']):
            state['verified'] = True
            request.session[OTP_SESSION_KEY] = state
            return redirect('authentication:reset_password')

        state['attempts'] += 1
        request.session[OTP_SESSION_KEY] = state
        form.add_error('code', 'Kode tidak valid.')

    context = {'form': form, 'email': state['email']}
    return render(request, 'authentication/verify_otp.html', context)


def reset_password_view(request):
    state = request.session.get(OTP_SESSION_KEY)
    if not state or not state.get('verified') or not state.get('user_id'):
        return redirect('authentication:forgot_password')

    user = get_object_or_404(User, pk=state['user_id'])
    form = NewPasswordForm(user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user.set_password(form.cleaned_data['password1'])
        user.save()
        request.session.pop(OTP_SESSION_KEY, None)
        return redirect('authentication:password_changed')

    return render(request, 'authentication/reset_password.html', {'form': form})


def password_changed_view(request):
    return render(request, 'authentication/password_changed.html')


def build_weekly_chart(user):
    today = timezone.localdate()
    start = today - timedelta(days=6)
    rows = (
        FoodLog.objects.filter(user=user, scanned_at__date__gte=start)
        .annotate(day=TruncDate('scanned_at'))
        .values('day')
        .annotate(total=Sum('co2_grams'))
    )
    totals = {row['day']: row['total'] or 0 for row in rows}

    day_names = ['Sen', 'Sel', 'Rab', 'Kam', 'Jum', 'Sab', 'Min']
    width, height, pad_top, pad_bottom = 560, 170, 18, 18
    column = width / 7
    days = [start + timedelta(days=i) for i in range(7)]
    values = [totals.get(day, 0) for day in days]
    peak = max(values) or 1

    points = []
    for index, (day, value) in enumerate(zip(days, values)):
        x = column * (index + 0.5)
        y = pad_top + (height - pad_top - pad_bottom) * (1 - value / peak)
        points.append({
            'x': f'{x:.1f}',
            'y': f'{y:.1f}',
            'label': day_names[day.weekday()],
            'value': round(value),
        })

    return {
        'width': width,
        'height': height,
        'polyline': ' '.join(f"{p['x']},{p['y']}" for p in points),
        'points': points,
        'has_data': any(values),
    }


def profile_view(request, username):
    profile_user = get_object_or_404(User, username=username)
    logs = FoodLog.objects.filter(user=profile_user)
    stats = logs.aggregate(scans=Count('id'), total_co2=Sum('co2_grams'))
    active_days = (
        logs.annotate(day=TruncDate('scanned_at')).order_by().values('day').distinct().count()
    )

    context = {
        'profile_user': profile_user,
        'is_own_profile': request.user.is_authenticated and request.user == profile_user,
        'scan_count': stats['scans'] or 0,
        'total_co2': round(stats['total_co2'] or 0),
        'active_days': active_days,
        'chart': build_weekly_chart(profile_user),
    }
    return render(request, 'authentication/profile.html', context)
