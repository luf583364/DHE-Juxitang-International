"""Local-only trial settings. Public deployment requires a separate review."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
TESTING = os.environ.get('OECN_TESTING') == '1'
VAR_DIR = Path(os.environ.get('OECN_VAR_DIR', BASE_DIR / 'var')).resolve()
for public_dir in (BASE_DIR / 'static', BASE_DIR / 'static-built', BASE_DIR.parent / 'redesign-prototype'):
    if VAR_DIR.is_relative_to(public_dir.resolve()):
        raise RuntimeError('Private trial data must not be stored in a public asset directory.')
TRIAL_BIND = ('127.0.0.1', 8877)
DEBUG = False
ALLOWED_HOSTS = ['127.0.0.1', 'localhost'] + (['testserver'] if TESTING else [])
if TESTING:
    SECRET_KEY = 'only-for-isolated-tests-never-a-running-trial-secret'
else:
    try:
        SECRET_KEY = (VAR_DIR / 'secret.key').read_text(encoding='ascii').strip()
    except FileNotFoundError:
        raise RuntimeError('Run python tools/setup_local.py before starting the trial.') from None

INSTALLED_APPS = [
    'django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes',
    'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles',
    'accounts', 'events', 'trading', 'documents',
]
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'config.middleware.LocalTrialMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'
TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'], 'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.request',
        'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
    ]},
}]
DATABASES = {'default': {
    'ENGINE': 'django.db.backends.sqlite3', 'NAME': VAR_DIR / 'app.sqlite3',
    # ponytail: one SQLite writer; add row locks/PostgreSQL before high concurrency or multiple hosts.
    'OPTIONS': {'transaction_mode': 'IMMEDIATE', 'timeout': 5},
    'TEST': {'NAME': os.environ.get('OECN_TEST_DB', str(VAR_DIR / 'test.sqlite3'))},
}}
AUTH_USER_MODEL = 'accounts.User'
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]
LANGUAGE_CODE = 'en'
LANGUAGES = [('en', 'English'), ('zh-hans', '简体中文')]
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
STATIC_URL = '/static/'
SERVE_LOCAL_STATIC = True
STATIC_ROOT = BASE_DIR / 'static-built'
STATICFILES_DIRS = [BASE_DIR / 'static']
MEDIA_ROOT = VAR_DIR / 'private-media'
MEDIA_URL = '/never-public-media/'
SESSION_COOKIE_NAME = 'oecn_trial_session'
CSRF_COOKIE_NAME = 'oecn_trial_csrf'
SESSION_COOKIE_PATH = CSRF_COOKIE_PATH = '/app/'
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = 'Strict'
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = False  # Loopback HTTP only; not a production setting.
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'no-referrer'
X_FRAME_OPTIONS = 'DENY'
LOGIN_URL = '/app/login/'
LOGIN_REDIRECT_URL = '/app/'
LOGOUT_REDIRECT_URL = '/app/login/'
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
FILE_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
FILE_UPLOAD_HANDLERS = [
    'documents.storage.SizeLimitUploadHandler',
    'django.core.files.uploadhandler.MemoryFileUploadHandler',
    'django.core.files.uploadhandler.TemporaryFileUploadHandler',
]
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 100
# Requests may carry invitation tokens; never write request paths or form bodies to logs.
LOGGING = {
    'version': 1, 'disable_existing_loggers': False,
    'handlers': {'discard': {'class': 'logging.NullHandler'}},
    'loggers': {name: {'handlers': ['discard'], 'propagate': False}
                for name in ['django.request', 'django.server', 'django.security']},
}


# Registration email: local trial outbox by default; SMTP configured only on the server.
REGISTRATION_EMAIL_MODE = os.environ.get('OECN_REGISTRATION_EMAIL_MODE','local')
if REGISTRATION_EMAIL_MODE not in ('local','smtp','disabled'):
    raise RuntimeError('OECN_REGISTRATION_EMAIL_MODE must be local, smtp or disabled')
if REGISTRATION_EMAIL_MODE == 'disabled':
    EMAIL_BACKEND = 'django.core.mail.backends.dummy.EmailBackend'
EMAIL_HOST = os.environ.get('OECN_SMTP_HOST','')
EMAIL_PORT = 587 if REGISTRATION_EMAIL_MODE == 'disabled' else int(os.environ.get('OECN_SMTP_PORT','587'))
EMAIL_HOST_USER = os.environ.get('OECN_SMTP_USER','')
EMAIL_HOST_PASSWORD = os.environ.get('OECN_SMTP_PASSWORD','')
EMAIL_USE_TLS = os.environ.get('OECN_SMTP_TLS','1') == '1'
EMAIL_USE_SSL = os.environ.get('OECN_SMTP_SSL','0') == '1'
DEFAULT_FROM_EMAIL = os.environ.get('OECN_SMTP_FROM','')

if REGISTRATION_EMAIL_MODE == 'smtp' and EMAIL_USE_TLS and EMAIL_USE_SSL:
    raise RuntimeError('Choose either OECN_SMTP_TLS or OECN_SMTP_SSL, not both')
