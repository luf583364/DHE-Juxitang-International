"""Single-host pilot with TLS by default and explicit private-LAN HTTP opt-in."""
import re
from ipaddress import IPv4Address, ip_network
from urllib.parse import urlsplit

from .settings import *

if TESTING:
    raise RuntimeError('Production must not use the isolated test secret.')
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith('django-insecure-'):
    raise RuntimeError('Production requires a strong private secret.key.')
if not os.environ.get('OECN_VAR_DIR') or not Path(os.environ['OECN_VAR_DIR']).is_absolute():
    raise RuntimeError('OECN_VAR_DIR must name an absolute private data directory.')
if VAR_DIR == BASE_DIR or VAR_DIR in BASE_DIR.parents:
    raise RuntimeError('Production data requires a dedicated directory.')

host = os.environ.get('OECN_HOST', '').lower()
lan_origin = os.environ.get('OECN_LAN_ORIGIN', '')
if lan_origin:
    # ponytail: HTTP is limited to one RFC1918 IPv4 origin; public access requires TLS.
    try:
        address = IPv4Address(host)
        port = urlsplit(lan_origin).port
    except ValueError:
        raise RuntimeError('OECN_LAN_ORIGIN requires an exact private IPv4 HTTP origin with a port.') from None
    if (not port or lan_origin != f'http://{address}:{port}'
            or not any(address in ip_network(network) for network in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))):
        raise RuntimeError('OECN_LAN_ORIGIN requires an exact private IPv4 HTTP origin with a port.')
elif len(host) > 253 or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', host):
    raise RuntimeError('OECN_HOST must be one explicit DNS hostname, without scheme, port or wildcard.')
ALLOWED_HOSTS = [host]
CSRF_TRUSTED_ORIGINS = [lan_origin or 'https://' + host]

static = os.environ.get('OECN_STATIC_ROOT', '')
if not static or not Path(static).is_absolute():
    raise RuntimeError('OECN_STATIC_ROOT must name an absolute public static directory.')
STATIC_ROOT = Path(static).resolve()
public_root = STATIC_ROOT.parent
if (VAR_DIR.is_relative_to(public_root) or public_root.is_relative_to(VAR_DIR)
        or BASE_DIR.is_relative_to(public_root) or public_root.is_relative_to(BASE_DIR)):
    raise RuntimeError('Public assets must be separate from private data and application code.')
SERVE_LOCAL_STATIC = False
MIDDLEWARE = [m.replace('config.middleware.LocalTrialMiddleware', 'config.middleware.SecurityHeadersMiddleware')
              for m in MIDDLEWARE]

SESSION_COOKIE_NAME = 'oecn_session'
CSRF_COOKIE_NAME = 'oecn_csrf'
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not bool(lan_origin)
SECURE_SSL_REDIRECT = not bool(lan_origin)
# Waitress validates the loopback TLS proxy and sets wsgi.url_scheme itself.
SECURE_PROXY_SSL_HEADER = None
SECURE_HSTS_SECONDS = 0 if lan_origin else 3600
# Start with the exact host only; enable subdomains/preload after a separate TLS review.
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_PRELOAD = False

if REGISTRATION_EMAIL_MODE == 'disabled':
    EMAIL_BACKEND = 'django.core.mail.backends.dummy.EmailBackend'
else:
    if REGISTRATION_EMAIL_MODE != 'smtp' or not all((EMAIL_HOST, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, DEFAULT_FROM_EMAIL)):
        raise RuntimeError('Production registration requires configured SMTP or disabled; local fixed codes are forbidden.')
    if 'REPLACE_ME' in (EMAIL_HOST, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, DEFAULT_FROM_EMAIL):
        raise RuntimeError('Replace all SMTP placeholders before starting production.')
    if EMAIL_USE_TLS == EMAIL_USE_SSL:
        raise RuntimeError('Production SMTP requires exactly one of STARTTLS or SSL.')
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_TIMEOUT = 15

# ponytail: one SQLite writer serializes pilot changes; migrate locks and backups before scaling out.
LOG_DIR = VAR_DIR / 'logs'
LOG_DIR.mkdir(exist_ok=True)
LOGGING = {
    'version': 1, 'disable_existing_loggers': False,
    'formatters': {'private': {'()': 'config.logging.PrivateFormatter'}},
    'handlers': {'private': {
        'class': 'logging.handlers.RotatingFileHandler', 'filename': LOG_DIR / 'application.log',
        'maxBytes': 5 * 1024 * 1024, 'backupCount': 5, 'encoding': 'utf-8', 'formatter': 'private',
    }},
    'root': {'handlers': ['private'], 'level': 'WARNING'},
    'loggers': {name: {'handlers': ['private'], 'level': 'WARNING', 'propagate': False}
                for name in ['django', 'django.request', 'django.server', 'django.security', 'waitress']},
}
