from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = "dev-only-key-change-in-production"
DEBUG = True
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "planner",
]

MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "planner_project.urls"
WSGI_APPLICATION = "planner_project.wsgi.application"

# No Django database is used. All data is kept as JSON files in db/
DATABASES = {}

DB_DIR = BASE_DIR / "db"
OUT_DIR = BASE_DIR / "out"

USE_TZ = True
TIME_ZONE = "UTC"
