"""SCentral: frontend Django independiente de la base de datos de negocio."""
import os
from pathlib import Path
from urllib.parse import urlsplit
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

SECRET_KEY = os.getenv('SECRET_KEY', '')
if not SECRET_KEY or SECRET_KEY.startswith('REEMPLAZAR'):
    raise ImproperlyConfigured('Configura SECRET_KEY en el .env exclusivo de SCentral.')
DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'
ALLOWED_HOSTS = [s.strip() for s in os.getenv('ALLOWED_HOSTS', '127.0.0.1,localhost').split(',') if s.strip()]

SCENTRAL_API_URL = os.getenv('SCENTRAL_API_URL', 'http://127.0.0.1:8001/').rstrip('/') + '/'
SCENTRAL_ALLOW_HTTP_LOOPBACK_DEV = os.getenv('SCENTRAL_ALLOW_HTTP_LOOPBACK_DEV', 'False').lower() == 'true'
SCENTRAL_REQUEST_TIMEOUT = float(os.getenv('SCENTRAL_REQUEST_TIMEOUT', '8'))
SCENTRAL_CA_BUNDLE = os.getenv('SCENTRAL_CA_BUNDLE', '').strip()
# Nombres reales de cookies de SCentralAPI (no son las cookies del frontend).
SCENTRAL_SESSION_COOKIE_NAME = os.getenv('SCENTRAL_SESSION_COOKIE_NAME', 'vita_central_session').strip()
SCENTRAL_CSRF_COOKIE_NAME = os.getenv('SCENTRAL_CSRF_COOKIE_NAME', 'vita_central_csrf').strip()
# Se mantiene vitaweb2027 como predeterminado; 'vita' es el login alternativo.
SCENTRAL_LOGIN_STYLE = os.getenv('SCENTRAL_LOGIN_STYLE', 'vitaweb2027').strip().lower()
if SCENTRAL_LOGIN_STYLE not in {'vitaweb2027', 'vita'}:
    raise ImproperlyConfigured('SCENTRAL_LOGIN_STYLE debe ser vitaweb2027 o vita.')
# Personalización por nombre de cuenta: solo UI, los permisos los autoriza SCentralAPI.
SCENTRAL_QUICK_ACTIONS_BY_USER = os.getenv('SCENTRAL_QUICK_ACTIONS_BY_USER', '{"*": ["crear_sucursal", "crear_empleado", "crear_rol", "crear_asignacion"]}')
if not SCENTRAL_SESSION_COOKIE_NAME or not SCENTRAL_CSRF_COOKIE_NAME:
    raise ImproperlyConfigured('Configura los nombres de cookies de SCentralAPI.')
parsed = urlsplit(SCENTRAL_API_URL)
if parsed.scheme not in {'http', 'https'} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ('/', ''):
    raise ImproperlyConfigured('SCENTRAL_API_URL debe ser la URL raíz de SCentralAPI.')
if parsed.scheme != 'https' and not (
    DEBUG and SCENTRAL_ALLOW_HTTP_LOOPBACK_DEV and parsed.hostname in ('127.0.0.1', 'localhost', '::1')
):
    raise ImproperlyConfigured('SCentral requiere HTTPS, salvo HTTP exclusivamente en loopback de desarrollo.')

INSTALLED_APPS = [
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'panel',
]
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
ROOT_URLCONF = 'scweb.urls'
TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'panel' / 'templates'],
    'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.request',
        'django.contrib.messages.context_processors.messages',
        'panel.context.nav_context',
    ]},
}]
WSGI_APPLICATION = 'scweb.wsgi.application'
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'scweb_sessions.sqlite3'}}
LANGUAGE_CODE = 'es-mx'
TIME_ZONE = 'America/Merida'
USE_TZ = True
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_COOKIE_NAME = 'scweb_sessionid'  # No colisionar con SCentralAPI en 127.0.0.1:8001
CSRF_COOKIE_NAME = 'scweb_csrftoken'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_AGE = 1800
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
