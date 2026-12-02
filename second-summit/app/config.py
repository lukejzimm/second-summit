"""All settings come from environment variables, so one image runs everywhere."""
import os


def env(name, default=""):
    return os.environ.get(name, default).strip()


PG_SETTINGS = {
    "host": env("PG_HOST"),
    "port": env("PG_PORT", "5432"),
    "dbname": env("PG_DATABASE", "shop"),
    "user": env("PG_USER", "shop_app"),
    "password": os.environ.get("PG_PASSWORD", ""),
    "sslmode": env("PG_SSLMODE", "require"),
}
MONGO_URI = env("MONGO_URI")
MONGO_DATABASE = env("MONGO_DATABASE", "shop")
IMAGE_BASE_URL = env("IMAGE_BASE_URL").rstrip("/")
HOST_LABEL = env("HOST_LABEL", "Local")
APP_VERSION = env("APP_VERSION", "dev")
TIMEZONE = env("SHOP_TIMEZONE", "America/Los_Angeles")
