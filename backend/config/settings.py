import os
from pathlib import Path
from datetime import timedelta

BASE_DIR = Path(__file__).resolve().parent.parent

# Muat backend/.env jika ada (development). Tidak menimpa env var yang sudah
# di-set (mis. dari cPanel "Environment Variables").
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / '.env', override=False)
except ImportError:
    pass

import warnings
_secret = os.environ.get('SECRET_KEY', '')
if not _secret:
    warnings.warn('SECRET_KEY env var not set! Using insecure fallback. Set it in cPanel environment variables.', stacklevel=2)
    _secret = 'django-ajistat-secret-key-change-in-production-2026'
SECRET_KEY = _secret

# Local: DEBUG=True by default, bisa di-override via env
DEBUG = os.environ.get('DEBUG', 'True') == 'True'

ALLOWED_HOSTS = [
    'aji-institute.com',
    'www.aji-institute.com',
    'api.aji-institute.com',
    'localhost',
    '127.0.0.1',
]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Third party
    'whitenoise.runserver_nostatic',
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    # Local apps
    'apps.users',
    'apps.programs',
    'apps.orders',
    'apps.cms',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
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

WSGI_APPLICATION = 'config.wsgi.application'

# ─── Database ─────────────────────────────────────────────────
# Default: SQLite (development & fallback). Production: MySQL/MariaDB cPanel
# dengan DB_ENGINE=mysql + DB_NAME/DB_USER/DB_PASSWORD (+ DB_HOST/DB_PORT).
# Rollback ke SQLite = hapus DB_ENGINE lalu restart.
SQLITE_PATH = Path(os.environ.get('SQLITE_PATH', BASE_DIR / 'db.sqlite3'))
DB_ENGINE = os.environ.get('DB_ENGINE', 'sqlite').strip().lower()

if DB_ENGINE == 'mysql':
    # PyMySQL: driver pure-Python (tidak perlu compile seperti mysqlclient di shared hosting)
    import pymysql
    pymysql.install_as_MySQLdb()

    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': os.environ['DB_NAME'],
            'USER': os.environ['DB_USER'],
            'PASSWORD': os.environ['DB_PASSWORD'],
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', '3306'),
            'CONN_MAX_AGE': int(os.environ.get('DB_CONN_MAX_AGE', 60)),
            'CONN_HEALTH_CHECKS': True,
            'OPTIONS': {
                'charset': 'utf8mb4',
                'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
            },
            'TEST': {'CHARSET': 'utf8mb4', 'COLLATION': 'utf8mb4_unicode_ci'},
        },
        # Database SQLite lama — hanya dibaca oleh `manage.py copy_sqlite_to_mysql`.
        # Dibuka READ-ONLY di level SQLite (mode=ro): tidak bisa ter-migrate/ter-tulis.
        'legacy_sqlite': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': f'file:{SQLITE_PATH}?mode=ro',
        },
    }
elif DB_ENGINE == 'sqlite':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': SQLITE_PATH,
        }
    }
else:
    raise RuntimeError(f"DB_ENGINE tidak dikenal: {DB_ENGINE!r} (pakai 'sqlite' atau 'mysql')")

AUTH_USER_MODEL = 'users.CustomUser'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
     'OPTIONS': {'user_attributes': ('email', 'name')}},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
     'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'id'
TIME_ZONE = 'Asia/Jakarta'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ─── REST Framework ───────────────────────────────────────────
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    # ─── Rate Limiting (Anti-Spam / Anti-Bot) ─────────────────
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '100/hour',   # maks 100 req/jam per IP (pengunjung biasa)
        'user': '1000/hour',  # maks 1000 req/jam untuk user yang login
        # Endpoint auth (ScopedRateThrottle, per IP / per user)
        'auth': '30/hour',        # login, register, verify, google
        'auth_email': '5/hour',   # kirim ulang email verifikasi
    },
}

# ─── Frontend & Auth tambahan ─────────────────────────────────
# URL frontend untuk link di email (verifikasi, dll). Tanpa trailing slash.
FRONTEND_URL = os.environ.get(
    'FRONTEND_URL',
    'http://localhost:3003' if DEBUG else 'https://aji-institute.com',
).rstrip('/')

# Masa berlaku link verifikasi email (detik)
EMAIL_VERIFICATION_MAX_AGE = int(os.environ.get('EMAIL_VERIFICATION_MAX_AGE', 60 * 60 * 24))

# Masa berlaku link reset password (detik). Dipakai default_token_generator Django.
PASSWORD_RESET_TIMEOUT = int(os.environ.get('PASSWORD_RESET_TIMEOUT', 60 * 60))

# Google Sign-In (Google Identity Services). Client ID tipe "Web application".
# Tidak butuh client secret — backend hanya memverifikasi ID token.
GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '')

# ─── Email ────────────────────────────────────────────────────
# Jika EMAIL_HOST tidak di-set, email dicetak ke console (development).
EMAIL_HOST = os.environ.get('EMAIL_HOST', '')
if EMAIL_HOST:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_PORT = int(os.environ.get('EMAIL_PORT', 465))
    EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
    EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
    EMAIL_USE_SSL = os.environ.get('EMAIL_USE_SSL', 'True' if EMAIL_PORT == 465 else 'False') == 'True'
    EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'True' if EMAIL_PORT == 587 else 'False') == 'True'
    EMAIL_TIMEOUT = 15
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'Aji Institute <noreply@aji-institute.com>')
SERVER_EMAIL = DEFAULT_FROM_EMAIL
# Balasan ke email noreply diarahkan ke alamat ini (kosong = tanpa Reply-To)
EMAIL_REPLY_TO = os.environ.get('EMAIL_REPLY_TO', '')

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'loggers': {'apps.users': {'handlers': ['console'], 'level': 'INFO'}},
}

# ─── JWT ──────────────────────────────────────────────────────
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=8),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

# ─── CORS ─────────────────────────────────────────────────────
CORS_ALLOWED_ORIGINS = [
    'https://aji-institute.com',
    'https://www.aji-institute.com',
    'https://ajistat.aji-institute.com',
    'http://aji-institute.com',       # HTTP fallback (redirect belum aktif)
    'http://www.aji-institute.com',   # HTTP fallback (redirect belum aktif)
    'http://localhost:3003',   # development (frontend utama: npm run dev)
    'http://localhost:3000',   # development (port default Next.js)
    'http://localhost:3001',   # development alt
]
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_ALL_ORIGINS = False  # Jaga keamanan — gunakan allowlist di atas


# --- Midtrans Payment Gateway ---
MIDTRANS_IS_PRODUCTION = os.environ.get('MIDTRANS_IS_PRODUCTION', 'False') == 'True'
MIDTRANS_SERVER_KEY = os.environ.get('MIDTRANS_SERVER_KEY', 'SB-Mid-server-YOUR_SERVER_KEY')
MIDTRANS_CLIENT_KEY = os.environ.get('MIDTRANS_CLIENT_KEY', 'SB-Mid-client-YOUR_CLIENT_KEY')

# ─── HTTPS Security (Aktif hanya di Production) ───────────────
if not DEBUG:
    SECURE_HSTS_SECONDS = 31536000          # 1 tahun
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_SSL_REDIRECT = True              # Redirect HTTP → HTTPS
    SESSION_COOKIE_SECURE = True            # Session cookie hanya via HTTPS
    CSRF_COOKIE_SECURE = True               # CSRF cookie hanya via HTTPS
    SECURE_BROWSER_XSS_FILTER = True
    X_FRAME_OPTIONS = 'DENY'
