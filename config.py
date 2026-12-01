"""Central configuration. Importing this module loads .env exactly once."""
import logging
import os

from dotenv import load_dotenv

load_dotenv()

log = logging.getLogger(__name__)


def _normalize_db_url(url: str) -> str:
    """psycopg 3 needs the 'postgresql+psycopg' dialect; plain 'postgresql://'
    would make SQLAlchemy look for psycopg2."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


DEV_SECRET = "dev-only-change-me"

SECRET_KEY = os.getenv("SECRET_KEY") or DEV_SECRET
if SECRET_KEY == DEV_SECRET:
    log.warning("SECRET_KEY is not set; using an insecure development key.")

# AES-256 key material for password storage (NFR 4). Set in .env for real use.
PASSWORD_AES_KEY = os.getenv("PASSWORD_AES_KEY") or "dev-only-aes-key-change-me"

DATABASE_URL = _normalize_db_url(
    os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:admin@localhost:5432/kohinoor_db",
    )
)

# "simulate" (default, works offline for the fictional airline) or "aviationstack"
PROVIDER_MODE = os.getenv("PROVIDER_MODE", "simulate").lower()
AVIATIONSTACK_BASE = os.getenv("AVIATIONSTACK_BASE", "http://api.aviationstack.com/v1")
AVIATIONSTACK_KEY = os.getenv("AVIATIONSTACK_KEY")

POLL_INTERVAL_MINUTES = int(os.getenv("POLL_INTERVAL_MINUTES", "5"))
