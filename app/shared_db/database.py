
"""Learning module: a SHARED database used by all tenants for reference data
(for example categories). Compare with app/sharding where data is split by tenant.
"""
import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

DATABASE_URL = os.getenv(
    "SHARED_DATABASE_URL",
    "postgresql+psycopg://shared_user:shared_password@localhost:5436/shared_db",
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)

SharedSessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def get_shared_db() -> Generator[Session, None, None]:
    db = SharedSessionLocal()
    try:
        yield db
    finally:
        db.close()
