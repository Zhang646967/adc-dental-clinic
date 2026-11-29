"""Typed deployment inputs with diagnostics that never echo configuration values."""
import importlib.util
import re
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured


def env_int(env, name, default, *, minimum=0, maximum=86400):
    value = env.get(name, str(default))
    if not re.fullmatch(r'[0-9]{1,6}', value) or not minimum <= int(value) <= maximum:
        raise ImproperlyConfigured(f'{name} is outside its permitted integer range.')
    return int(value)


def env_flag(env, name, default=False):
    value = env.get(name, '1' if default else '0')
    if value not in ('0', '1'):
        raise ImproperlyConfigured(f'{name} must be 0 or 1.')
    return value == '1'


def postgres_cache():
    return {'default': {
        'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
        'LOCATION': 'adc_shared_cache',
        'KEY_PREFIX': 'adc-v1',
    }}


def shared_caches(url):
    if not url:
        return postgres_cache()
    try:
        parsed = urlsplit(url)
        if (any(char.isspace() or ord(char) < 32 for char in url)
                or parsed.scheme not in ('redis', 'rediss') or not parsed.hostname
                or parsed.port == 0 or parsed.query or parsed.fragment
                or not re.fullmatch(r'(?:/[0-9]{1,3})?', parsed.path)):
            raise ValueError
    except ValueError:
        raise ImproperlyConfigured('ADC_CACHE_URL must be a valid Redis URL without option overrides.') from None
    if importlib.util.find_spec('redis') is None:
        raise ImproperlyConfigured('ADC_CACHE_URL requires the Redis driver.')
    options = {'socket_connect_timeout': 3, 'socket_timeout': 3}
    if parsed.scheme == 'rediss':
        options.update(ssl_cert_reqs='required', ssl_check_hostname=True)
    return {'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache', 'LOCATION': url,
        'KEY_PREFIX': 'adc-v1', 'OPTIONS': options,
    }}
