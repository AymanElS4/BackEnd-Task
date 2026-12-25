"""
Django settings for config project.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv(
    "DJANGO_SECRET_KEY",
    "django-insecure-dev-only-change-in-production",
)

DEBUG = os.getenv("DJANGO_DEBUG", "True").lower() in {"1", "true", "yes"}

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "apps.fuel",
    "apps.route_plans",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DB_ENGINE = os.getenv("DB_ENGINE", "postgresql").lower()
if DB_ENGINE == "sqlite3":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("DB_NAME", "fuel_route"),
            "USER": os.getenv("DB_USER", "postgres"),
            "PASSWORD": os.getenv("DB_PASSWORD", "postgres"),
            "HOST": os.getenv("DB_HOST", "localhost"),
            "PORT": os.getenv("DB_PORT", "5432"),
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
}

# External APIs (HeiGIT OpenRouteService & Photon)
HEIGIT_API_KEY = os.getenv("HEIGIT_API_KEY", "")
HEIGIT_ROUTING_BASE_URL = os.getenv(
    "HEIGIT_ROUTING_BASE_URL",
    "https://api.heigit.org/openrouteservice/v2",
)
HEIGIT_PHOTON_BASE_URL = os.getenv(
    "HEIGIT_PHOTON_BASE_URL",
    "https://api.heigit.org/photon/v1",
)

# Dataset & Domain Configuration
FUEL_DATASET_PATH = os.getenv(
    "FUEL_DATASET_PATH",
    str(BASE_DIR / "data" / "fuel-prices-for-be-assessment.xlsx"),
)
ROUTE_CORRIDOR_MILES = float(os.getenv("ROUTE_CORRIDOR_MILES", "5"))
ROUTE_CACHE_TTL_HOURS = int(os.getenv("ROUTE_CACHE_TTL_HOURS", "168"))
PLAN_CACHE_TTL_HOURS = int(os.getenv("PLAN_CACHE_TTL_HOURS", "24"))
DEFAULT_VEHICLE_MPG = float(os.getenv("DEFAULT_VEHICLE_MPG", "10"))
DEFAULT_VEHICLE_MAX_RANGE_MILES = float(
    os.getenv("DEFAULT_VEHICLE_MAX_RANGE_MILES", "500")
)

# Price normalization policy
US_PRICE_CURRENCY = os.getenv("US_PRICE_CURRENCY", "USD") or None
US_PRICE_VOLUME_UNIT = os.getenv("US_PRICE_VOLUME_UNIT", "GALLON") or None
CA_PRICE_CURRENCY = os.getenv("CA_PRICE_CURRENCY", "") or None
CA_PRICE_VOLUME_UNIT = os.getenv("CA_PRICE_VOLUME_UNIT", "") or None
CAD_PER_USD = os.getenv("CAD_PER_USD", "") or None

PRICING_POLICY_VERSION = "v1"
ALGORITHM_VERSION = "greedy-v1"
INITIAL_TANK_POLICY_VERSION = "full-tank-nearest-origin-v1"
