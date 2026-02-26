import os
from pathlib import Path
from celery.schedules import crontab
from datetime import timedelta
from dotenv import load_dotenv
from django.core.management.utils import get_random_secret_key

# Load environment variables from .env file
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# -----------------------------------------------------------------------------
# 1. SECURITY SETTINGS
# -----------------------------------------------------------------------------

# SECRET_KEY - Load from environment or use default for development
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', "8U1HJZTUvUmN_GrYC9esirqAJKVlHKIf1ayUFruCchDlL-JXEC0bnnMY5Cz13BJ45Oc")

if not SECRET_KEY and not os.getenv('DJANGO_SECRET_KEY'):
    raise ValueError(
        "DJANGO_SECRET_KEY environment variable is required! "
        "Generate one with: python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'"
    )

DEBUG = os.getenv('DEBUG', 'True').lower() in ('true', '1', 'yes')

# ALLOWED_HOSTS - Must be configured
ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

# Security settings for production
if not DEBUG:
    # HTTPS enforcement
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

    # Security headers
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'

    # HSTS (HTTP Strict Transport Security)
    SECURE_HSTS_SECONDS = 31536000  # 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

    # Proxy configuration (if using nginx/load balancer)
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# -----------------------------------------------------------------------------
# 2. APPLICATION DEFINITION
# -----------------------------------------------------------------------------

INSTALLED_APPS = [
    # Default Django apps
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # Third-party apps
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'django_celery_beat',
    'django_celery_results',

    # Storage
    'cloudinary_storage',
    'cloudinary',

    # API Documentation
    'drf_yasg',

    # Local apps
    'social_manager',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "social_media_manager.urls"

# CORS Configuration
CORS_ALLOWED_ORIGINS = os.getenv(
    'CORS_ALLOWED_ORIGINS',
    'http://localhost:3000,http://localhost:8000'
).split(',')

CORS_ALLOW_CREDENTIALS = True

# REST Framework Configuration
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle'
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '100/day',
        'user': '1000/day',
        'burst': '60/min',
    },
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_RENDERER_CLASSES': (
        'rest_framework.renderers.JSONRenderer',
    ),
}

# JWT Configuration
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(days=7),      # ✅ Changed from 1 hour to 7 days
    'REFRESH_TOKEN_LIFETIME': timedelta(days=30),    # ✅ Changed from 7 days to 30 days
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.debug",
                "django.template.context_processors.static",
                "django.template.context_processors.media",
            ],
        },
    },
]

WSGI_APPLICATION = "social_media_manager.wsgi.application"

# -----------------------------------------------------------------------------
# 3. DATABASE
# -----------------------------------------------------------------------------

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv('DB_NAME', 'ai_social_db'),
        "USER": os.getenv('DB_USER', 'postgres'),
        "PASSWORD": os.getenv('DB_PASSWORD', ''),
        "HOST": os.getenv('DB_HOST', 'localhost'),
        "PORT": os.getenv('DB_PORT', '5432'),
        'OPTIONS': {
            'connect_timeout': 10,
        },
        'CONN_MAX_AGE': 600,  # Connection pooling
    }
}

if not DATABASES['default']['PASSWORD']:
    if not DEBUG:
        raise ValueError("DB_PASSWORD environment variable is required in production!")
    else:
        print("⚠️ WARNING: Database password not set. This is OK for development only.")

# Redis Cache Configuration
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": os.getenv('REDIS_URL', 'redis://localhost:6379/1'),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            "SOCKET_CONNECT_TIMEOUT": 5,
            "SOCKET_TIMEOUT": 5,
            "COMPRESSOR": "django_redis.compressors.zlib.ZlibCompressor",
            "CONNECTION_POOL_KWARGS": {
                "max_connections": 50,
                "retry_on_timeout": True
            }
        },
        "KEY_PREFIX": "social_manager",
        "TIMEOUT": 300,  # 5 minutes default
    }
}

# -----------------------------------------------------------------------------
# 4. PASSWORD VALIDATION & AUTH
# -----------------------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

AUTH_USER_MODEL = 'social_manager.User'

# -----------------------------------------------------------------------------
# 5. INTERNATIONALIZATION & TIMEZONE
# -----------------------------------------------------------------------------

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.getenv('TIME_ZONE', 'UTC')  # Configurable
USE_I18N = True
USE_TZ = True

# -----------------------------------------------------------------------------
# 6. STATIC & MEDIA FILES
# -----------------------------------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"] if (BASE_DIR / "static").exists() else []

# Media files - MUST use cloud storage in production
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / "media"

# File Upload Settings
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10MB
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10MB

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# -----------------------------------------------------------------------------
# 7. CLOUDINARY CONFIGURATION
# -----------------------------------------------------------------------------

USE_CLOUDINARY = os.getenv('USE_CLOUDINARY', 'False').lower() in ('true', '1', 'yes')

if USE_CLOUDINARY:
    CLOUDINARY_STORAGE = {
        'CLOUD_NAME': os.getenv('CLOUDINARY_CLOUD_NAME'),
        'API_KEY': os.getenv('CLOUDINARY_API_KEY'),
        'API_SECRET': os.getenv('CLOUDINARY_API_SECRET')
    }

    # Validate Cloudinary settings
    if not all([
        CLOUDINARY_STORAGE['CLOUD_NAME'],
        CLOUDINARY_STORAGE['API_KEY'],
        CLOUDINARY_STORAGE['API_SECRET']
    ]):
        raise ValueError(
            "Cloudinary is enabled but credentials are missing. "
            "Set CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET."
        )

    DEFAULT_FILE_STORAGE = 'cloudinary_storage.storage.MediaCloudinaryStorage'
    print("✅ Using Cloudinary for media storage")
else:
    if not DEBUG:
        print("⚠️ WARNING: Not using cloud storage in production. Media URLs may not work for social media APIs.")

# -----------------------------------------------------------------------------
# 8. CELERY & ASYNC TASKS
# -----------------------------------------------------------------------------

CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/0')
CELERY_RESULT_BACKEND = 'django-db'  # Store results in database
CELERY_CACHE_BACKEND = 'default'

# Celery Configuration
CELERY_ACCEPT_CONTENT = ['application/json']
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TASK_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60  # 30 minutes
CELERY_RESULT_EXTENDED = True
CELERY_RESULT_EXPIRES = 3600  # 1 hour

# Celery Beat Schedule
CELERY_BEAT_SCHEDULE = {
    'post-scheduled-posts': {
        'task': 'social_manager.tasks.post_scheduled_posts',
        'schedule': crontab(minute='*'),  # Every minute
    },
    'fetch-analytics-updates': {
        'task': 'social_manager.tasks.fetch_analytics_updates',
        'schedule': crontab(minute=0, hour='*'),  # Every hour
    },
    'run-auto-reply-engine': {
        'task': 'social_manager.tasks.run_auto_reply_engine',
        'schedule': crontab(minute='*/5'),  # Every 5 minutes
    },
    'capture-growth-snapshots': {
        'task': 'social_manager.tasks.capture_growth_snapshots',
        'schedule': crontab(minute=0, hour=0),  # Daily at midnight
    },
    'track-competitors': {
        'task': 'social_manager.tasks.track_competitors',
        'schedule': crontab(minute=0, hour=2),  # Daily at 2 AM
    },
    'update-goal-progress': {
        'task': 'social_manager.tasks.update_goal_progress',
        'schedule': crontab(minute=0, hour='*/6'),  # Every 6 hours
    },
    'process-post-queues': {
        'task': 'social_manager.tasks.process_post_queues',
        'schedule': crontab(minute=0, hour=8),  # Daily at 8 AM
    },
}

# -----------------------------------------------------------------------------
# 9. EMAIL CONFIGURATION
# -----------------------------------------------------------------------------

EMAIL_BACKEND = os.getenv(
    'EMAIL_BACKEND',
    'django.core.mail.backends.console.EmailBackend'  # Default for development
)

# SMTP Settings (for production)
if EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend':
    EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.gmail.com')
    EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
    EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'True').lower() in ('true', '1', 'yes')
    EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER')
    EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')

    if not EMAIL_HOST_USER or not EMAIL_HOST_PASSWORD:
        print("⚠️ WARNING: EMAIL_HOST_USER or EMAIL_HOST_PASSWORD not set")

DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'noreply@socialmanager.com')
SERVER_EMAIL = DEFAULT_FROM_EMAIL
ADMINS = [('Admin', os.getenv('ADMIN_EMAIL', 'admin@socialmanager.com'))]

# -----------------------------------------------------------------------------
# 10. LOGGING
# -----------------------------------------------------------------------------

# Create logs directory
LOGS_DIR = BASE_DIR / 'logs'
LOGS_DIR.mkdir(exist_ok=True)

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{levelname}] {asctime} {name} {module}.{funcName}:{lineno} - {message}',
            'style': '{',
            'datefmt': '%Y-%m-%d %H:%M:%S',
        },
        'simple': {
            'format': '[{levelname}] {message}',
            'style': '{',
        },
    },
    'filters': {
        'require_debug_false': {
            '()': 'django.utils.log.RequireDebugFalse',
        },
        'require_debug_true': {
            '()': 'django.utils.log.RequireDebugTrue',
        },
    },
    'handlers': {
        'console': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
            'filters': ['require_debug_true'],
        },
        'file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOGS_DIR / 'django.log',
            'maxBytes': 1024 * 1024 * 15,  # 15MB
            'backupCount': 10,
            'formatter': 'verbose',
        },
        'error_file': {
            'level': 'ERROR',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOGS_DIR / 'errors.log',
            'maxBytes': 1024 * 1024 * 15,  # 15MB
            'backupCount': 10,
            'formatter': 'verbose',
        },
        'celery_file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOGS_DIR / 'celery.log',
            'maxBytes': 1024 * 1024 * 15,  # 15MB
            'backupCount': 5,
            'formatter': 'verbose',
        },
        'mail_admins': {
            'level': 'ERROR',
            'class': 'django.utils.log.AdminEmailHandler',
            'filters': ['require_debug_false'],
            'formatter': 'verbose',
        }
    },
    'loggers': {
        'django': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
        },
        'django.request': {
            'handlers': ['error_file', 'mail_admins'],
            'level': 'ERROR',
            'propagate': False,
        },
        'social_manager': {
            'handlers': ['console', 'file', 'error_file'],
            'level': 'INFO',
            'propagate': False,
        },
        'celery': {
            'handlers': ['console', 'celery_file'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

# -----------------------------------------------------------------------------
# 11. THIRD-PARTY API KEYS & SECRETS
# -----------------------------------------------------------------------------

# Fernet Encryption Key (REQUIRED for encrypted token storage)
FERNET_KEYS = [os.getenv('FERNET_KEY', 'GENERATE_NEW_KEY_FOR_PRODUCTION')]
if not FERNET_KEYS[0] or FERNET_KEYS[0] == 'GENERATE_NEW_KEY_FOR_PRODUCTION':
    if not DEBUG:
        raise ValueError(
            "FERNET_KEY environment variable is required! "
            "Generate one with: python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'"
        )
    else:
        # Generate temporary key for development
        from cryptography.fernet import Fernet

        FERNET_KEYS = [Fernet.generate_key().decode()]
        print(f"⚠️ Using temporary FERNET_KEY: {FERNET_KEYS[0]}")

# Twitter API
TWITTER_CONSUMER_KEY = os.getenv('TWITTER_CONSUMER_KEY', '')
TWITTER_CONSUMER_SECRET = os.getenv('TWITTER_CONSUMER_SECRET', '')
TWITTER_BEARER_TOKEN = os.getenv('TWITTER_BEARER_TOKEN', '')

# Facebook API (also used for Instagram)
FACEBOOK_APP_ID = os.getenv('FACEBOOK_APP_ID', '')
FACEBOOK_APP_SECRET = os.getenv('FACEBOOK_APP_SECRET', '')

# LinkedIn API
LINKEDIN_CLIENT_ID = os.getenv('LINKEDIN_CLIENT_ID', '')
LINKEDIN_CLIENT_SECRET = os.getenv('LINKEDIN_CLIENT_SECRET', '')

# Google Gemini AI
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '')

# Validate critical API keys in production
if not DEBUG:
    missing_keys = []

    if not all([TWITTER_CONSUMER_KEY, TWITTER_CONSUMER_SECRET]):
        missing_keys.append('Twitter API credentials')

    if not all([FACEBOOK_APP_ID, FACEBOOK_APP_SECRET]):
        missing_keys.append('Facebook API credentials')

    if not all([LINKEDIN_CLIENT_ID, LINKEDIN_CLIENT_SECRET]):
        missing_keys.append('LinkedIn API credentials')

    if missing_keys:
        raise ValueError(f"Missing required API credentials in production: {', '.join(missing_keys)}")
else:
    # Development warnings
    if not GEMINI_API_KEY:
        print("⚠️ WARNING: GEMINI_API_KEY not set - AI features will not work")
    if not TWITTER_CONSUMER_KEY:
        print("⚠️ WARNING: Twitter API credentials not set")
    if not FACEBOOK_APP_ID:
        print("⚠️ WARNING: Facebook API credentials not set")
    if not LINKEDIN_CLIENT_ID:
        print("⚠️ WARNING: LinkedIn API credentials not set")

# -----------------------------------------------------------------------------
# 12. DEVELOPMENT SETTINGS
# -----------------------------------------------------------------------------

if DEBUG:
    print("=" * 50)
    print("⚠️ RUNNING IN DEBUG MODE")
    print("=" * 50)

    # Disable some security features for development
    SECURE_SSL_REDIRECT = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False

    # Show debug toolbar if installed
    try:
        import debug_toolbar

        INSTALLED_APPS.append('debug_toolbar')
        MIDDLEWARE.insert(0, 'debug_toolbar.middleware.DebugToolbarMiddleware')
        INTERNAL_IPS = ['127.0.0.1', 'localhost']
    except ImportError:
        pass