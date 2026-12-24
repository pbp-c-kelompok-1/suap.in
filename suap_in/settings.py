from pathlib import Path
import os
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get('SECRET_KEY', 'django-insecure-dev-key-change-in-production')

_PLACEHOLDER_SECRET_KEYS = {
    'your-secret-key-here',
    'django-insecure-dev-key-change-in-production',
    '',
}

DEBUG = os.environ.get('DEBUG', 'False') == 'True'

ALLOWED_HOSTS = [
    'localhost',
    '127.0.0.1',
    '10.0.2.2',
    'testserver',
    '.pws.cs.ui.ac.id',
    '10.0.2.2',  # alamat laptop dilihat dari emulator Android (untuk uji aplikasi Flutter)
]

CSRF_TRUSTED_ORIGINS = ['https://*.pws.cs.ui.ac.id'] + [
    origin.strip()
    for origin in os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]

SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'authentication',
    'scanner',
    'gamification',
    'social',
    'challenge',
    'story',
    'corsheaders',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'suap_in.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'suap_in.wsgi.application'

# Endpoint pooler Neon memakai PgBouncer transaction pooling, dan di mode itu
# server-side cursor milik Django tidak bertahan antar statement. Tanpa ini,
# merender form dengan ModelChoiceField bisa gagal dengan
# psycopg2.errors.InvalidCursorName.
_PG_BASE_OPTIONS = {'DISABLE_SERVER_SIDE_CURSORS': True}
_CONN_MAX_AGE = int(os.environ.get('CONN_MAX_AGE', '0'))

_database_url = os.environ.get('DATABASE_URL', '').strip()
if _database_url:
    _parsed = urlparse(_database_url)
    _query = parse_qs(_parsed.query)
    _pg_options = {}
    if _query.get('sslmode'):
        _pg_options['sslmode'] = _query['sslmode'][0]
    elif _parsed.hostname not in ('localhost', '127.0.0.1'):
        _pg_options['sslmode'] = 'require'
    _schema = os.environ.get('DB_SCHEMA', '').strip()
    if _schema:
        _pg_options['options'] = f'-c search_path={_schema}'
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': _parsed.path.lstrip('/') or 'postgres',
            'USER': unquote(_parsed.username or 'postgres'),
            'PASSWORD': unquote(_parsed.password or ''),
            'HOST': _parsed.hostname or 'localhost',
            'PORT': str(_parsed.port or 5432),
            'CONN_MAX_AGE': _CONN_MAX_AGE,
            **_PG_BASE_OPTIONS,
            **({'OPTIONS': _pg_options} if _pg_options else {}),
        }
    }
elif os.environ.get('DB_HOST'):
    _db_host = os.environ.get('DB_HOST', '')
    _pg_options = {}
    _schema = os.environ.get('DB_SCHEMA', 'public').strip()
    if _schema:
        _pg_options['options'] = f'-c search_path={_schema}'
    if os.environ.get('DB_SSLMODE'):
        _pg_options['sslmode'] = os.environ['DB_SSLMODE']
    elif _db_host not in ('localhost', '127.0.0.1'):
        _pg_options['sslmode'] = 'require'
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ.get('DB_NAME', 'postgres'),
            'USER': os.environ.get('DB_USER', 'postgres'),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': _db_host,
            'PORT': os.environ.get('DB_PORT', '5432'),
            'CONN_MAX_AGE': _CONN_MAX_AGE,
            **_PG_BASE_OPTIONS,
            'OPTIONS': _pg_options,
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'id'
TIME_ZONE = 'Asia/Jakarta'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
    },
}

# PWS tidak pernah menjalankan collectstatic dan tidak membaca Procfile, jadi
# STATIC_ROOT bisa terisi (dideploy lewat workflow) atau kosong (seseorang push
# manual). Dua keadaan itu butuh penanganan berbeda, dan memilihnya lewat
# variabel manual berarti cepat atau lambat ada yang salah menyetelnya.
#
# Kalau STATIC_ROOT terisi, WhiteNoise menyajikan dari sana, termasuk versi .gz
# hasil CompressedStaticFilesStorage. Diukur: tokens.css 1.478 byte turun jadi
# 667 byte dengan Content-Encoding: gzip.
#
# Kalau kosong, finders menyala dan berkas tersaji langsung dari direktori app.
# Tanpa kompresi, tapi situsnya utuh. Ini yang terjadi kalau collectstatic
# terlewat, dan jauh lebih baik daripada seluruh situs tampil tanpa gaya.
#
# Finders tidak bisa menyala bersamaan dengan kompresi: WhiteNoise menimpa entri
# dari STATIC_ROOT dengan entri finders, dan entri finders tidak punya .gz.
_STATIC_ROOT_TERISI = STATIC_ROOT.is_dir() and any(STATIC_ROOT.iterdir())
WHITENOISE_USE_FINDERS = not _STATIC_ROOT_TERISI
# Autorefresh membaca ulang berkas dari disk tiap permintaan; hanya untuk dev.
WHITENOISE_AUTOREFRESH = DEBUG

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = '/auth/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

if not DEBUG and SECRET_KEY in _PLACEHOLDER_SECRET_KEYS:
    raise ImproperlyConfigured(
        'SECRET_KEY masih memakai nilai contoh. Isi variabel SECRET_KEY dengan '
        'kunci acak sebelum menjalankan dengan DEBUG=False.'
    )

GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '')

EMAIL_BACKEND = os.environ.get('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = os.environ.get('EMAIL_HOST', '')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'True') == 'True'
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'Suap.in <noreply@suap.in>')

# --- Aplikasi mobile Flutter (PAS) ---
# Flutter yang dijalankan di Chrome (flutter run -d chrome) memanggil API dari origin lain
# (contoh http://localhost:54321 -> http://localhost:8000), jadi browser butuh izin CORS.
# Hanya localhost yang diizinkan, dan cookie login boleh ikut (CORS_ALLOW_CREDENTIALS).
CORS_ALLOWED_ORIGIN_REGEXES = [r'^http://(localhost|127\.0\.0\.1)(:\d+)?$']
CORS_ALLOW_CREDENTIALS = True

# Semua endpoint Django REST Framework mengenali user lewat session cookie (hasil login di
# /auth/api/login/). Versi ini tidak mewajibkan token CSRF karena aplikasi mobile tidak
# punya form HTML; lihat penjelasan di suap_in/api_auth.py.
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['suap_in.api_auth.MobileSessionAuthentication'],
}
