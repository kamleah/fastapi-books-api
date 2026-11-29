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
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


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


DATABASE_URL = _database_url()
