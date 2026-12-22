# ruff: noqa: E501
"""Base settings to build other settings files upon."""

from pathlib import Path

import django.conf.locale
import environ
from django.utils.translation import gettext_lazy as _

from ams.utils.html_allowlist import ALLOWED_ATTRIBUTES
from ams.utils.html_allowlist import ALLOWED_STYLE_PROPERTIES
from ams.utils.html_allowlist import ALLOWED_TAGS

BASE_DIR = Path(__file__).resolve(strict=True).parent.parent.parent
# ams/
APPS_DIR = BASE_DIR / "ams"
env = environ.Env()

READ_DOT_ENV_FILE = env.bool("DJANGO_READ_DOT_ENV_FILE", default=False)
if READ_DOT_ENV_FILE:
    # OS environment variables take precedence over variables from .env
    env.read_env(str(BASE_DIR / ".env"))

# GENERAL
# ------------------------------------------------------------------------------
ENVIRONMENT = env("ENVIRONMENT", default="local")
# https://docs.djangoproject.com/en/dev/ref/settings/#debug
DEBUG = env.bool("DJANGO_DEBUG", False)
# Local time zone. Choices are
# http://en.wikipedia.org/wiki/List_of_tz_zones_by_name
# though not all of them may be available with every OS.
# In Windows, this must be set to your system time zone.
TIME_ZONE = "Pacific/Auckland"
# https://docs.djangoproject.com/en/dev/ref/settings/#language-code
LANGUAGE_CODE = "en"
# https://docs.djangoproject.com/en/dev/ref/settings/#languages
# All languages the codebase has translation scaffolding for. Which of these
# are actually exposed to users is controlled by AMS_ENABLED_LANGUAGES below.
AVAILABLE_LANGUAGES = [
    ("en", _("English")),
    ("mi", _("Te Reo Māori")),
]
EXTRA_LANG_INFO = {
    "mi": {
        "bidi": False,
        "code": "mi",
        "name": "Te Reo Māori",
        "name_local": "Te Reo Māori",
    },
}
django.conf.locale.LANG_INFO.update(EXTRA_LANG_INFO)

# See docs/docs/developer/feature-flags.md. "en" should always be included.
# AMS_ENABLED_LANGUAGES also controls the order languages are shown in the UI.
AMS_ENABLED_LANGUAGES = env.list("AMS_ENABLED_LANGUAGES", default=["en"])
_available_languages = dict(AVAILABLE_LANGUAGES)
LANGUAGES = [
    (code, _available_languages[code])
    for code in AMS_ENABLED_LANGUAGES
    if code in _available_languages
]
# Same set as LANGUAGES but always in AVAILABLE_LANGUAGES' fixed order. Use
# this (not LANGUAGES) for model field `choices` so migration state doesn't
# depend on the order of the AMS_ENABLED_LANGUAGES env var.
ENABLED_LANGUAGES = [
    (code, name) for code, name in AVAILABLE_LANGUAGES if code in AMS_ENABLED_LANGUAGES
]

# https://docs.djangoproject.com/en/dev/ref/settings/#site-id
SITE_ID = 1
# https://docs.djangoproject.com/en/dev/ref/settings/#use-i18n
USE_I18N = True
# https://docs.djangoproject.com/en/dev/ref/settings/#use-tz
USE_TZ = True
# https://docs.djangoproject.com/en/dev/ref/settings/#locale-paths
LOCALE_PATHS = [str(BASE_DIR / "locale")]

# MODELTRANSLATION
# ------------------------------------------------------------------------------
MODELTRANSLATION_DEFAULT_LANGUAGE = "en"
# Fixed from AVAILABLE_LANGUAGES so _en/_mi columns are always generated in
# migrations regardless of which languages are enabled at runtime.
MODELTRANSLATION_LANGUAGES = tuple(code for code, _ in AVAILABLE_LANGUAGES)
# Used for the language tabs in the Django admin. The same as modeltranslation's default,
# but set here as the Content Security Policy needs to allow it.
JQUERY_UI_URL = "https://ajax.googleapis.com/ajax/libs/jqueryui/1.12.1/jquery-ui.min.js"

# DATABASES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#databases
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB"),
        "USER": env("POSTGRES_USER"),
        "PASSWORD": env("POSTGRES_PASSWORD"),
        "HOST": env("POSTGRES_HOST"),
        "PORT": env("POSTGRES_PORT", default="5432"),
        "ATOMIC_REQUESTS": True,
    },
}
# https://docs.djangoproject.com/en/stable/ref/settings/#std:setting-DEFAULT_AUTO_FIELD
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# CACHES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#caches
DATA_STORE_CONNECTION_STRING = env("DATA_STORE_CONNECTION_STRING", default=None)
if DATA_STORE_CONNECTION_STRING:
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": DATA_STORE_CONNECTION_STRING,
            "KEY_PREFIX": f"ams-{ENVIRONMENT}",
        },
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.dummy.DummyCache",
            "LOCATION": "default-cache",
        },
    }


# URLS
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#root-urlconf
ROOT_URLCONF = "config.urls"
APPEND_SLASH = True
# https://docs.djangoproject.com/en/dev/ref/settings/#wsgi-application
WSGI_APPLICATION = "config.wsgi.application"

# APPS
# ------------------------------------------------------------------------------
DJANGO_APPS = [
    "modeltranslation",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.sites",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.admin",
    "django.contrib.postgres",
    "django.forms",
]
THIRD_PARTY_APPS = [
    "crispy_forms",
    "crispy_bootstrap5",
    "django_tables2",
    "allauth",
    "allauth.account",
    "allauth.mfa",
    "allauth.socialaccount",
    "wagtail.contrib.forms",
    "wagtail.contrib.redirects",
    "wagtail.contrib.settings",
    "wagtail.embeds",
    "wagtail.sites",
    "ams.users.wagtail_apps.AmsWagtailUsersAppConfig",  # Used instead of wagtail.users
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail.locales",
    "wagtail",
    "wagtailmenus",
    "modelcluster",
    "taggit",
    "storages",
    "imagekit",
    "wagtail_color_panel",
    "colorfield",
    "tinymce",
    "djmoney",
    "django_filters",
]

LOCAL_APPS = [
    "ams.users",
    "ams.organisations",
    "ams.cms",
    "ams.memberships",
    "ams.billing",
    "ams.utils",
    "ams.forum",
    "ams.terms",
    "ams.entities",
    "ams.events",
    "ams.resources",
]
# https://docs.djangoproject.com/en/dev/ref/settings/#installed-apps
INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# MIGRATIONS
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#migration-modules
MIGRATION_MODULES = {"sites": "ams.contrib.sites.migrations"}

# AUTHENTICATION
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#authentication-backends
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
# https://docs.djangoproject.com/en/dev/ref/settings/#auth-user-model
AUTH_USER_MODEL = "users.User"
# https://docs.djangoproject.com/en/dev/ref/settings/#login-redirect-url
LOGIN_REDIRECT_URL = "users:redirect"
# https://docs.djangoproject.com/en/dev/ref/settings/#login-url
LOGIN_URL = "account_login"

# PASSWORDS
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#password-hashers
PASSWORD_HASHERS = [
    # https://docs.djangoproject.com/en/dev/topics/auth/passwords/#using-argon2-with-django
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
]
# https://docs.djangoproject.com/en/dev/ref/settings/#auth-password-validators
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# MIDDLEWARE
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#middleware
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "ams.utils.middleware.site_by_path.PathBasedSiteMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "wagtail.contrib.redirects.middleware.RedirectMiddleware",
]

# STATIC
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#static-root
STATIC_ROOT = str(BASE_DIR / "staticfiles")
# https://docs.djangoproject.com/en/dev/ref/settings/#static-url
STATIC_URL = "/static/"
# https://docs.djangoproject.com/en/dev/ref/contrib/staticfiles/#std:setting-STATICFILES_DIRS
STATICFILES_DIRS = [str(APPS_DIR / "static")]
# https://docs.djangoproject.com/en/dev/ref/contrib/staticfiles/#staticfiles-finders
STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]

# MEDIA
# ------------------------------------------------------------------------------
STORAGES = {
    "default": {
        "BACKEND": "config.storage_backends.PublicMediaStorage",
        "OPTIONS": {
            "bucket_name": env("DJANGO_MEDIA_PUBLIC_BUCKET_NAME"),
            "endpoint_url": env("DJANGO_MEDIA_PUBLIC_ENDPOINT_URL"),
            "access_key": env("DJANGO_MEDIA_PUBLIC_ACCESS_KEY"),
            "secret_key": env("DJANGO_MEDIA_PUBLIC_SECRET_KEY"),
            "region_name": env("DJANGO_MEDIA_PUBLIC_REGION_NAME", default=None),
            "custom_domain": env("DJANGO_MEDIA_PUBLIC_CUSTOM_DOMAIN", default=None),
        },
    },
    "private": {
        "BACKEND": "config.storage_backends.PrivateMediaStorage",
        "OPTIONS": {
            "bucket_name": env("DJANGO_MEDIA_PRIVATE_BUCKET_NAME"),
            "endpoint_url": env("DJANGO_MEDIA_PRIVATE_ENDPOINT_URL"),
            "access_key": env("DJANGO_MEDIA_PRIVATE_ACCESS_KEY"),
            "secret_key": env("DJANGO_MEDIA_PRIVATE_SECRET_KEY"),
            "region_name": env("DJANGO_MEDIA_PRIVATE_REGION_NAME", default=None),
            "custom_domain": env("DJANGO_MEDIA_PRIVATE_CUSTOM_DOMAIN", default=None),
        },
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}


# TEMPLATES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#templates
TEMPLATES = [
    {
        # https://docs.djangoproject.com/en/dev/ref/settings/#std:setting-TEMPLATES-BACKEND
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # https://docs.djangoproject.com/en/dev/ref/settings/#dirs
        "DIRS": [str(APPS_DIR / "templates")],
        # https://docs.djangoproject.com/en/dev/ref/settings/#app-dirs
        "APP_DIRS": True,
        "OPTIONS": {
            # https://docs.djangoproject.com/en/dev/ref/settings/#template-context-processors
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.template.context_processors.i18n",
                "django.template.context_processors.media",
                "django.template.context_processors.static",
                "django.template.context_processors.tz",
                "django.contrib.messages.context_processors.messages",
                "wagtail.contrib.settings.context_processors.settings",
                "ams.users.context_processors.allauth_settings",
                "wagtailmenus.context_processors.wagtailmenus",
            ],
            "libraries": {
                "icon": "config.templatetags.icon",
                "translate_url": "config.templatetags.translate_url",
                "localise_url": "config.templatetags.localise_url",
                "theme": "ams.cms.templatetags.theme",
                "breadcrumbs": "ams.utils.templatetags.breadcrumbs",
                "utils": "ams.utils.templatetags.utils",
            },
        },
    },
]

# https://docs.djangoproject.com/en/dev/ref/settings/#form-renderer
FORM_RENDERER = "django.forms.renderers.TemplatesSetting"

# http://django-crispy-forms.readthedocs.io/en/latest/install.html#template-packs
CRISPY_TEMPLATE_PACK = "bootstrap5"
CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"

# TINYMCE
# ------------------------------------------------------------------------------
# https://django-tinymce.readthedocs.io/en/latest/installation.html#configuration
# django-tinymce's defaults, minus the media (embeds) and anchor (ids) plugins.
# The editor removes anything outside the same allow-list the server sanitises
# with (ams/utils/html_allowlist.py), so editors rarely hit a validation error.
TINYMCE_DEFAULT_CONFIG = {
    "theme": "silver",
    "height": 500,
    "menubar": False,
    "browser_spellcheck": True,
    "plugins": "advlist,autolink,lists,link,image,charmap,preview,searchreplace,"
    "visualblocks,code,fullscreen,insertdatetime,table,help,wordcount",
    "toolbar": "undo redo | blocks | bold italic backcolor | alignleft aligncenter "
    "alignright alignjustify | bullist numlist outdent indent | removeformat | help",
    "valid_elements": ",".join(
        [
            "@[{}]".format("|".join(sorted(ALLOWED_ATTRIBUTES["*"]))),
            *(
                "{}[{}]".format(tag, "|".join(sorted(ALLOWED_ATTRIBUTES[tag])))
                if tag in ALLOWED_ATTRIBUTES
                else tag
                for tag in sorted(ALLOWED_TAGS)
            ),
        ],
    ),
    "valid_styles": {"*": ",".join(sorted(ALLOWED_STYLE_PROPERTIES))},
    "paste_data_images": False,
}

# FIXTURES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#fixture-dirs
FIXTURE_DIRS = (str(APPS_DIR / "fixtures"),)

# SECURITY
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#session-cookie-httponly
SESSION_COOKIE_HTTPONLY = True
# https://docs.djangoproject.com/en/dev/ref/settings/#csrf-cookie-httponly
CSRF_COOKIE_HTTPONLY = True
# https://docs.djangoproject.com/en/dev/ref/settings/#x-frame-options
X_FRAME_OPTIONS = "DENY"
# Extra sources that the Content Security Policy lets scripts load from, such as an
# analytics service. The policy is only sent in production.
CSP_SCRIPT_SRC = env.list("DJANGO_CSP_SCRIPT_SRC", default=[])

# EMAIL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#email-backend
EMAIL_BACKEND = env(
    "DJANGO_EMAIL_BACKEND",
    default="django.core.mail.backends.smtp.EmailBackend",
)
# https://docs.djangoproject.com/en/dev/ref/settings/#email-timeout
EMAIL_TIMEOUT = 5
# Plaintext email generation settings
# If a .txt template doesn't exist, plaintext is auto-generated from HTML
EMAIL_PLAINTEXT_IGNORE_LINKS = False  # Include link URLs in plaintext
EMAIL_PLAINTEXT_BODY_WIDTH = 78  # Characters per line in plaintext

# ADMIN
# ------------------------------------------------------------------------------
# Django Admin URL.
ADMIN_URL = "admin/"
# https://docs.djangoproject.com/en/dev/ref/settings/#admins
ADMINS = [("""DTTA""", "admin@dtta.org.nz")]
# https://docs.djangoproject.com/en/dev/ref/settings/#managers
MANAGERS = ADMINS
# https://cookiecutter-django.readthedocs.io/en/latest/settings.html#other-environment-settings
# Force the `admin` sign in process to go through the `django-allauth` workflow
DJANGO_ADMIN_FORCE_ALLAUTH = env.bool("DJANGO_ADMIN_FORCE_ALLAUTH", default=True)

# LOGGING
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#logging
# See https://docs.djangoproject.com/en/dev/topics/logging for
# more details on how to customize your logging configuration.
LOG_LEVEL = env("DJANGO_LOG_LEVEL", default="INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "%(levelname)s %(asctime)s %(module)s %(process)d %(thread)d %(message)s",
        },
    },
    "handlers": {
        "console": {
            "level": LOG_LEVEL,
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {"level": LOG_LEVEL, "handlers": ["console"]},
}


# django-allauth
# ------------------------------------------------------------------------------


def display_user(user):
    return user.get_full_name()


# https://docs.allauth.org/en/latest/account/configuration.html
ACCOUNT_ALLOW_REGISTRATION = env.bool("DJANGO_ACCOUNT_ALLOW_REGISTRATION", True)
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = [
    "email*",
    "password1*",
    "password2*",
    "username*",
]
ACCOUNT_USER_DISPLAY = display_user
ACCOUNT_USER_MODEL_USERNAME_FIELD = "username"
ACCOUNT_USERNAME_MIN_LENGTH = 3
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_ADAPTER = "ams.users.adapters.AccountAdapter"
# https://docs.allauth.org/en/latest/account/forms.html
ACCOUNT_FORMS = {"signup": "ams.users.forms.UserSignupForm"}
# https://docs.allauth.org/en/latest/socialaccount/configuration.html
SOCIALACCOUNT_ADAPTER = "ams.users.adapters.SocialAccountAdapter"
# https://docs.allauth.org/en/latest/socialaccount/configuration.html
SOCIALACCOUNT_FORMS = {"signup": "ams.users.forms.UserSocialSignupForm"}
MFA_ADAPTER = "ams.users.adapters.MFAAdapter"
MFA_TOTP_ISSUER = env("MFA_TOTP_ISSUER", default="")


# Wagtail
# ------------------------------------------------------------------------------
DATA_UPLOAD_MAX_NUMBER_FIELDS = 10_000
WAGTAIL_ENABLE_UPDATE_CHECK = "lts"
WAGTAIL_SITE_NAME = "Content management system"
WAGTAIL_APPEND_SLASH = True
WAGTAIL_I18N_ENABLED = True
WAGTAIL_CONTENT_LANGUAGES = LANGUAGES
WAGTAILADMIN_BASE_URL = env("SITE_DOMAIN", default="ams.com") + "/cms/"
WAGTAILIMAGES_EXTENSIONS = ["avif", "gif", "jpg", "jpeg", "png", "webp", "svg"]
WAGTAILDOCS_DOCUMENT_MODEL = "cms.AMSDocument"
WAGTAILDOCS_SERVE_METHOD = "serve_view"
WAGTAILDOCS_EXTENSIONS = [
    *WAGTAILIMAGES_EXTENSIONS,
    "csv",
    "docx",
    "key",
    "odt",
    "pdf",
    "pptx",
    "rtf",
    "txt",
    "xlsx",
    "zip",
]
WAGTAILEMBEDS_RESPONSIVE_HTML = True
# The same as the default, but always over HTTPS
WAGTAIL_GRAVATAR_PROVIDER_URL = "https://www.gravatar.com/avatar"
WAGTAILMENUS_FLAT_MENUS_HANDLE_CHOICES = (
    ("footer-1", "Footer - Column 1"),
    ("footer-2", "Footer - Column 2"),
    ("footer-3", "Footer - Column 3"),
)
WAGTAIL_AMS_ADMIN_HELPERS = env.bool("DJANGO_WAGTAIL_AMS_ADMIN_HELPERS", default=True)


# Discourse SSO
# ------------------------------------------------------------------------------
DISCOURSE_REDIRECT_DOMAIN = env("DISCOURSE_REDIRECT_DOMAIN", default=None)
DISCOURSE_CONNECT_SECRET = env("DISCOURSE_CONNECT_SECRET", default=None)


# Django Tables2
# ------------------------------------------------------------------------------
DJANGO_TABLES2_TEMPLATE = "django_tables2/bootstrap5-responsive.html"
DJANGO_TABLES2_TABLE_ATTRS = {
    "class": "table align-middle",
}

# Sample data generation
# ------------------------------------------------------------------------------
# Admin
SAMPLE_DATA_ADMIN_EMAIL = env("SAMPLE_DATA_ADMIN_EMAIL", default="admin@ams.com")
SAMPLE_DATA_ADMIN_PASSWORD = env("SAMPLE_DATA_ADMIN_PASSWORD", default="password")
# User
SAMPLE_DATA_USER_EMAIL = env("SAMPLE_DATA_USER_EMAIL", default="user@ams.com")
SAMPLE_DATA_USER_PASSWORD = env("SAMPLE_DATA_USER_PASSWORD", default="password")


# Documentation
# ------------------------------------------------------------------------------
DOCUMENTATION_URL = env(
    "DOCUMENTATION_URL",
    default="https://digital-technologies-teachers-aotearoa.github.io/ams/",
)


# Other settings
# ------------------------------------------------------------------------------
DEPLOYED = env.bool("DEPLOYED", default=False)
SITE_DOMAIN = env("SITE_DOMAIN", default="ams.com")
SITE_PORT = env.int("SITE_PORT", default=80)
IMAGEKIT_CACHEFILE_DIR = "imagekit-modified"
XERO_DEBUG = env.bool("XERO_DEBUG", default=False)
XERO_EMAIL_INVOICES = env.bool("XERO_EMAIL_INVOICES", default=True)
NOTIFY_STAFF_ORGANISATION_EVENTS = env.bool(
    "AMS_NOTIFY_STAFF_ORGANISATION_EVENTS",
    default=True,
)
NOTIFY_STAFF_MEMBERSHIP_EVENTS = env.bool(
    "AMS_NOTIFY_STAFF_MEMBERSHIP_EVENTS",
    default=True,
)
REQUIRE_FREE_MEMBERSHIP_APPROVAL = env.bool(
    "AMS_REQUIRE_FREE_MEMBERSHIP_APPROVAL",
    default=False,
)
EVENTS_ENABLED = env.bool("AMS_EVENTS_ENABLED", default=False)
RESOURCES_ENABLED = env.bool("AMS_RESOURCES_ENABLED", default=False)
RESOURCE_VIEW_RETENTION_DAYS = 400
