"""Central configuration helpers.

Secrets should be supplied through environment variables or a local .env file.
In Docker, the default PostgreSQL hostname is the Compose service name ``postgres``;
on the host machine, the default remains ``localhost``.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env relative to this file, not the process working directory.
# Explicit environment variables (such as those supplied by Compose/Inspector) win.
# parents[2] walks up from app/core/config.py to the project root (where .env lives).
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


# Leading underscore = 'private helper'. It is only meant to be used inside this file.
def _database_url() -> str:
    # MCP Inspector may launch the MCP server as a child process without forwarding
    # DATABASE_URL. Use the Docker Compose service hostname when running in a
    # container, while preserving localhost for normal host-machine development.
    default_host = "postgres" if Path("/.dockerenv").exists() else "localhost"
    default_url = (
        "postgresql+psycopg://books_user:books_password"
        f"@{default_host}:5432/books_db"
    )

    value = os.getenv("DATABASE_URL", default_url)

    # SQLAlchemy 2 + psycopg 3 requires the explicit driver name.
    if value.startswith("postgres://"):
        value = value.replace("postgres://", "postgresql+psycopg://", 1)
    elif value.startswith("postgresql://"):
        value = value.replace("postgresql://", "postgresql+psycopg://", 1)

    return value


# Evaluated once when the module is first imported; everything else just imports `DATABASE_URL`.
DATABASE_URL = _database_url()

# One default chat model for the whole project. Override with GEMINI_MODEL in .env.
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"


def get_gemini_model_name() -> str:
    """Return the Gemini chat model name (GEMINI_MODEL env var or the project default)."""
    return os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
