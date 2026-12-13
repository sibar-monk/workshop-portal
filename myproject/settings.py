"""Django configuration for local assessment and future deployment."""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
# Explicit path: no accidental loading of a parent project's configuration.
# Environment variables supplied by a hosting service take precedence.
load_dotenv(BASE_DIR / '.env', override=False)

MODE = os.environ.get('DJANGO_MODE', 'assessment').strip().lower()
if MODE not in {'assessment', 'development', 'production'}:
    raise ImproperlyConfigured('DJANGO_MODE must be assessment, development or production.')
DEBUG = MODE == 'development'
IS_PRODUCTION = MODE == 'production'

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', '').strip()
if not SECRET_KEY or len(SECRET_KEY) < 50:
    raise ImproperlyConfigured('A private DJANGO_SECRET_KEY is required (at least 50 characters). '
                               'For local setup, run python setup_env.py.')
if not DEBUG and (SECRET_KEY.startswith('django-insecure-') or len(set(SECRET_KEY)) < 5):
    raise ImproperlyConfigured('Use a strong private secret key outside development mode.')


def env_list(name, default=''):
    return [value.strip() for value in os.environ.get(name, default).split(',') if value.strip()]


ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,[::1]' if not IS_PRODUCTION else '')
if IS_PRODUCTION and (not ALLOWED_HOSTS or any(host.startswith(('*', '.')) for host in ALLOWED_HOSTS)):
    raise ImproperlyConfigured('Production requires explicit allowed hostnames (no wildcards).')
CSRF_TRUSTED_ORIGINS = env_list('DJANGO_CSRF_TRUSTED_ORIGINS')
CSRF_FAILURE_VIEW = 'myapp.errors.csrf_failure'

# Classroom lookup preserves the mentor's ID-only requirement. A future
# production deployment requires the submitted email as an additional check.
STATUS_EMAIL_REQUIRED = IS_PRODUCTION
CONFIRMATION_SESSION_REQUIRED = IS_PRODUCTION

# These options assume HTTPS is configured by the future hosting environment.
SECURE_SSL_REDIRECT = IS_PRODUCTION
SESSION_COOKIE_SECURE = IS_PRODUCTION
CSRF_COOKIE_SECURE = IS_PRODUCTION
# Domain-wide HSTS policies are explicit opt-ins, not classroom defaults.
def env_flag(name):
    value = os.environ.get(name, 'false').strip().lower()
    if value not in {'true', 'false'}:
        raise ImproperlyConfigured(f'{name} must be true or false.')
    return value == 'true'


SECURE_HSTS_SECONDS = 0
if IS_PRODUCTION:
    try:
        SECURE_HSTS_SECONDS = int(os.environ.get('DJANGO_HSTS_SECONDS', '3600'))
    except ValueError:
        raise ImproperlyConfigured('DJANGO_HSTS_SECONDS must be a positive integer.')
    if SECURE_HSTS_SECONDS <= 0:
        raise ImproperlyConfigured('DJANGO_HSTS_SECONDS must be a positive integer.')
SECURE_HSTS_INCLUDE_SUBDOMAINS = IS_PRODUCTION and env_flag('DJANGO_HSTS_INCLUDE_SUBDOMAINS')
SECURE_HSTS_PRELOAD = IS_PRODUCTION and env_flag('DJANGO_HSTS_PRELOAD')
if SECURE_HSTS_PRELOAD and (not SECURE_HSTS_INCLUDE_SUBDOMAINS or SECURE_HSTS_SECONDS < 31536000):
    raise ImproperlyConfigured('HSTS preload requires includeSubDomains and at least 31536000 seconds.')
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'

# Application definition

INSTALLED_APPS = [
    'myproject.admin_config.PortalAdminConfig',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    # myapp takes precedence for the local-only runserver command.
    'myapp',
    'django.contrib.staticfiles',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'myapp.errors.BrandedMethodNotAllowedMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'myproject.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'myapp' / 'templates'],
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

WSGI_APPLICATION = 'myproject.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Console-only application logging. Do not log form contents or personal data.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'loggers': {
        'myapp': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False},
        # Retain CSRF rejection reasons in server logs even with DEBUG=False.
        'django.security.csrf': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False},
    },
}
