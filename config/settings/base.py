import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured
from config.env import load_env, read_secret
from config.runtime_settings import env_flag, env_int, shared_caches

BASE_DIR = Path(__file__).resolve().parents[2]
load_env(BASE_DIR / ".env")
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Run: python scripts/init_local.py (missing/short local secret).")
DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "django.contrib.messages", "django.contrib.staticfiles", "django.contrib.postgres",
    "accounts", "registry", "patients", "scheduling", "care", "finance", "adc_core", "portal", "assistants", "workspaces", "coordination", "notifications", "equipment", "operations", "reception", "clinical", "insurance", "supplies",
]
MIDDLEWARE = [
    "adc_core.request_trace.RequestTraceMiddleware",
    "django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware",
    "clinical.read_audit.SensitiveReadMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware", "adc_core.security.PrivateResponseMiddleware", "workspaces.middleware.WorkspaceMiddleware", "adc_core.middleware.ReadOnlyDemoMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
              "OPTIONS": {"context_processors": ["django.template.context_processors.request", "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages", "adc_core.context.navigation", "guidance.context.guide_context", "adc_core.request_trace.support_context", "portal.course_roles.experience_context"]}}]
WSGI_APPLICATION = "config.wsgi.application"
AUTH_USER_MODEL = "accounts.UserAccount"
DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql", "NAME": os.environ.get("POSTGRES_DB", "adc_local"),
                         "USER": os.environ.get("POSTGRES_USER", "adc_local"), "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
                         "HOST": os.environ.get("DB_HOST", "127.0.0.1"), "PORT": os.environ.get("DB_PORT", "54329"),
                         "CONN_MAX_AGE": env_int(os.environ, 'ADC_DB_CONN_MAX_AGE', 0),
                         "CONN_HEALTH_CHECKS": True,
                         "DISABLE_SERVER_SIDE_CURSORS": env_flag(os.environ, 'ADC_DB_DISABLE_SERVER_SIDE_CURSORS'),
                         "OPTIONS": {"connect_timeout": 8}}}
if not DATABASES["default"]["PASSWORD"]:
    raise ImproperlyConfigured("POSTGRES_PASSWORD must be set; there is no SQLite fallback.")
CACHES = shared_caches(os.environ.get('ADC_CACHE_URL', ''))
ADC_OBJECT_STORAGE_ENABLED = env_flag(os.environ, 'ADC_OBJECT_STORAGE_ENABLED')
ADC_OBJECT_STORAGE_DUAL_WRITE = env_flag(os.environ, 'ADC_OBJECT_STORAGE_DUAL_WRITE', True)
ADC_OBJECT_STORAGE_BACKEND = os.environ.get('ADC_OBJECT_STORAGE_BACKEND', 'local_private')
if ADC_OBJECT_STORAGE_BACKEND not in ('local_private', 's3_compatible'):
    raise ImproperlyConfigured('ADC_OBJECT_STORAGE_BACKEND must name an approved private backend.')
ADC_OBJECT_STORAGE_ROOT = os.environ.get('ADC_OBJECT_STORAGE_ROOT', str(BASE_DIR.parent / '.adc-private-objects'))
ADC_OBJECT_STORAGE_ENDPOINT = os.environ.get('ADC_OBJECT_STORAGE_ENDPOINT', '')
ADC_OBJECT_STORAGE_ALLOWED_HOSTS = tuple(value.strip().lower() for value in
    os.environ.get('ADC_OBJECT_STORAGE_ALLOWED_HOSTS', '').split(',') if value.strip())
ADC_OBJECT_STORAGE_PRIVATE_CIDRS = tuple(value.strip() for value in
    os.environ.get('ADC_OBJECT_STORAGE_PRIVATE_CIDRS', '').split(',') if value.strip())
ADC_OBJECT_STORAGE_BUCKET = os.environ.get('ADC_OBJECT_STORAGE_BUCKET', '')
ADC_OBJECT_STORAGE_REGION = os.environ.get('ADC_OBJECT_STORAGE_REGION', 'us-east-1')
ADC_OBJECT_STORAGE_CA_FILE = os.environ.get('ADC_OBJECT_STORAGE_CA_FILE', '')
try:
    ADC_OBJECT_STORAGE_ACCESS_KEY = read_secret('ADC_OBJECT_STORAGE_ACCESS_KEY')
    ADC_OBJECT_STORAGE_SECRET_KEY = read_secret('ADC_OBJECT_STORAGE_SECRET_KEY')
    ADC_OBJECT_STORAGE_SESSION_TOKEN = read_secret('ADC_OBJECT_STORAGE_SESSION_TOKEN')
except ValueError as error:
    raise ImproperlyConfigured(str(error)) from None

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "select_role"
LOGOUT_REDIRECT_URL = "login"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
ADC_READ_ONLY = os.environ.get("ADC_READ_ONLY", "0") == "1"
ADC_CLINICAL_SYNTHETIC = os.environ.get("ADC_RC_SYNTHETIC", "0") == "1"
ADC_CLINIC_INSTALLATION = os.environ.get("ADC_CLINIC_INSTALLATION", "")
ADC_REQUIRE_HIGH_PRIVILEGE_MFA = os.environ.get("ADC_REQUIRE_HIGH_PRIVILEGE_MFA", "0") == "1"
ADC_PRESCRIPTION_REHEARSAL = os.environ.get("ADC_PRESCRIPTION_REHEARSAL", "0") == "1"
ADC_DISPENSING_REHEARSAL = os.environ.get("ADC_DISPENSING_REHEARSAL", "0") == "1"
ADC_STOCK_REHEARSAL = os.environ.get("ADC_STOCK_REHEARSAL", "0") == "1"
ADC_PATIENT_AUTH_MODE = os.environ.get('ADC_PATIENT_AUTH_MODE', 'demo' if ADC_CLINICAL_SYNTHETIC else 'live')
ADC_PATIENT_IDENTITY_PROVIDER = os.environ.get('ADC_PATIENT_IDENTITY_PROVIDER', 'local' if ADC_CLINICAL_SYNTHETIC and ADC_PATIENT_AUTH_MODE=='demo' else 'disabled')
ADC_TEACHER_TEST_MODE = os.environ.get('ADC_TEACHER_TEST_MODE') == '1'
ADC_COURSE_ROLE_FILE = os.environ.get('ADC_COURSE_ROLE_FILE', '')
ADC_PUBLIC_TRIAL_ROLE_FILE = os.environ.get('ADC_PUBLIC_TRIAL_ROLE_FILE', '')
ADC_SMS_PROVIDER = os.environ.get('ADC_SMS_PROVIDER', 'disabled')
ADC_SMS_SECRET_ID = os.environ.get('ADC_SMS_SECRET_ID', '')
ADC_SMS_SECRET_KEY = os.environ.get('ADC_SMS_SECRET_KEY', '')
ADC_SMS_APP_ID = os.environ.get('ADC_SMS_APP_ID', '')
ADC_SMS_SIGN_NAME = os.environ.get('ADC_SMS_SIGN_NAME', '')
ADC_SMS_TEMPLATE_ID = os.environ.get('ADC_SMS_TEMPLATE_ID', '')
ADC_SMS_REGION = os.environ.get('ADC_SMS_REGION', 'ap-guangzhou')
ADC_SMS_GLOBAL_DAILY_LIMIT = int(os.environ.get('ADC_SMS_GLOBAL_DAILY_LIMIT', '200'))
ADC_WECHAT_MINI_APP_ID = os.environ.get('ADC_WECHAT_MINI_APP_ID', '')
try:
    ADC_WECHAT_MINI_APP_SECRET = read_secret('ADC_WECHAT_MINI_APP_SECRET')
except ValueError as error:
    raise ImproperlyConfigured(str(error)) from None
ADC_WECHAT_WEB_APP_ID = os.environ.get('ADC_WECHAT_WEB_APP_ID', '')
ADC_WECHAT_WEB_APP_SECRET = os.environ.get('ADC_WECHAT_WEB_APP_SECRET', '')
ADC_WECHAT_MP_APP_ID = os.environ.get('ADC_WECHAT_MP_APP_ID', '')
ADC_WECHAT_MP_APP_SECRET = os.environ.get('ADC_WECHAT_MP_APP_SECRET', '')
ADC_WECHAT_PHONE_ENABLED = os.environ.get('ADC_WECHAT_PHONE_ENABLED') == '1'
ADC_WECHAT_QR_ENABLED = os.environ.get('ADC_WECHAT_QR_ENABLED', '1') == '1'
ADC_WECHAT_QR_ENV_VERSION = os.environ.get('ADC_WECHAT_QR_ENV_VERSION', 'develop')
ADC_CLOUDBASE_ENV_ID = os.environ.get('ADC_CLOUDBASE_ENV_ID', '')
ADC_CLOUDBASE_REGION = os.environ.get('ADC_CLOUDBASE_REGION', 'ap-shanghai')
ADC_CLOUDBASE_PUBLISHABLE_KEY = os.environ.get('ADC_CLOUDBASE_PUBLISHABLE_KEY', '')
ADC_SMS_FREE_QUOTA_CONFIRMED = os.environ.get('ADC_SMS_FREE_QUOTA_CONFIRMED') == '1'
ADC_SMS_ALLOWED_TEST_PHONES = tuple(x.strip() for x in os.environ.get('ADC_SMS_ALLOWED_TEST_PHONES','').split(',') if x.strip())
ADC_SMS_LIVE_TEST_LIMIT = int(os.environ.get('ADC_SMS_LIVE_TEST_LIMIT', '10'))
ADC_VERSION = "1.0.0-rc.1"
# A production label requires the production settings and explicit deployment
# stage. Synthetic or local/staging environments retain a compact visible label.
ADC_PUBLIC_ENVIRONMENT_LABEL = '' if (os.environ.get('DJANGO_SETTINGS_MODULE') == 'config.settings.production'
    and os.environ.get('ADC_DEPLOYMENT_STAGE') == 'production'
    and os.environ.get('ADC_RC_SYNTHETIC') != '1') else '非生产环境'
from adc_core.operational_logging import logging_config
LOGGING = logging_config()
CSRF_FAILURE_VIEW = 'adc_core.request_trace.csrf_failure'
# WeChat supplies this fixed Referer host; it is transport metadata, never login
# authority. CSRF secrets, sessions and workspace signatures are still required.
CSRF_TRUSTED_ORIGINS = ['https://servicewechat.com']

# AI is a server-side intent classifier, not a clinical or autonomous agent.
AI_MODE = os.environ.get("AI_MODE", "demo")
if AI_MODE not in ("demo", "remote", "disabled"):
    raise ImproperlyConfigured("AI_MODE must be demo, remote or disabled.")
AI_API_KEY = os.environ.get("AI_API_KEY", os.environ.get("OPENAI_API_KEY", ""))
AI_BASE_URL = os.environ.get("AI_BASE_URL", "https://api.openai.com/v1")
AI_MODEL = os.environ.get("AI_MODEL", "")
AI_ALLOWED_HOSTS = [x.strip().lower() for x in os.environ.get("AI_ALLOWED_HOSTS", "api.openai.com").split(",") if x.strip()]
AI_TIMEOUT_SECONDS = int(os.environ.get("AI_TIMEOUT_SECONDS", "20"))
AI_TOKEN_LIMIT_FIELD = os.environ.get("AI_TOKEN_LIMIT_FIELD", "max_completion_tokens")
AI_USER_MINUTE_LIMIT = int(os.environ.get("AI_USER_MINUTE_LIMIT", "10"))
AI_USER_DAILY_LIMIT = int(os.environ.get("AI_USER_DAILY_LIMIT", "100"))
AI_GLOBAL_DAILY_LIMIT = int(os.environ.get("AI_GLOBAL_DAILY_LIMIT", "1000"))
if min(AI_USER_MINUTE_LIMIT,AI_USER_DAILY_LIMIT,AI_GLOBAL_DAILY_LIMIT) < 1:
    raise ImproperlyConfigured("AI limits must be positive.")
