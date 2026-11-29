"""Production configuration CANDIDATE, never selected by local Compose.
Setting the input flags is not evidence of HTTPS, restoration or load validation.
Only trusted reverse proxies may reach the application listener.
"""
import os
from django.core.exceptions import ImproperlyConfigured
from config.production_contract import validate_production_inputs
try:
    _deployment = validate_production_inputs(os.environ)
except ValueError as exc:
    raise ImproperlyConfigured(str(exc)) from exc
from .base import *

DEBUG = False
ALLOWED_HOSTS = [_deployment.host]
CSRF_TRUSTED_ORIGINS = ['https://' + _deployment.host, 'https://servicewechat.com']
ADC_READ_ONLY = _deployment.read_only
# Direct formal installations require enrollment by default. Synthetic packages
# retain their configured behavior unless an operator explicitly enables it.
_mfa_default = '0' if ADC_CLINICAL_SYNTHETIC else '1'
_mfa_setting = os.environ.get('ADC_REQUIRE_HIGH_PRIVILEGE_MFA', _mfa_default)
if _mfa_setting not in ('0', '1'):
    raise ImproperlyConfigured('ADC_REQUIRE_HIGH_PRIVILEGE_MFA must be 0 or 1.')
ADC_REQUIRE_HIGH_PRIVILEGE_MFA = _mfa_setting == '1'
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 3600
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO','https')
SECURE_HSTS_SECONDS = 3600
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
SECURE_REFERRER_POLICY = 'same-origin'
DATABASES['default']['OPTIONS']['sslmode'] = _deployment.sslmode
DATABASES['default']['OPTIONS']['options'] = '-c statement_timeout=15000 -c lock_timeout=5000'
DATABASES['default']['CONN_MAX_AGE'] = env_int(os.environ, 'ADC_DB_CONN_MAX_AGE', 60)
# Keep the same validated shared cache selected by base for all Gunicorn workers.
