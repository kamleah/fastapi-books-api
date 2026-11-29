
"""Learning module: DATABASE SHARDING by tenant.

Sharding splits one big dataset across several databases. Here each tenant is
assigned to one of 3 PostgreSQL servers (shard-0/1/2 in docker-compose.yml),
so all of a tenant's rows live together.
"""
import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session


SHARD_COUNT = 3

SHARD_DATABASE_URLS = {
    0: os.getenv(
        "SHARD_0_DATABASE_URL",
        "postgresql+psycopg://shard_user:shard_password@localhost:5433/shard_db",
    ),
    1: os.getenv(
        "SHARD_1_DATABASE_URL",
        "postgresql+psycopg://shard_user:shard_password@localhost:5434/shard_db",
    ),
    2: os.getenv(
        "SHARD_2_DATABASE_URL",
        "postgresql+psycopg://shard_user:shard_password@localhost:5435/shard_db",
    ),
}

engines = {
    shard_id: create_engine(
        url,
        pool_pre_ping=True,
    )
    for shard_id, url in SHARD_DATABASE_URLS.items()
}

SessionFactories = {
    shard_id: sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    for shard_id, engine in engines.items()
}


def get_shard_id(tenant_id: int) -> int:
    """Route each tenant consistently to one of three shards."""
    if tenant_id < 1:
        raise ValueError("tenant_id must be greater than or equal to 1")

    # The routing rule: tenant 1 -> shard 1, 2 -> 2, 3 -> 0, 4 -> 1 ... The same
    # tenant always lands on the same shard.
    return tenant_id % SHARD_COUNT


@contextmanager
def get_shard_session(tenant_id: int):
    """Create and safely close a session for the tenant's shard."""
    shard_id = get_shard_id(tenant_id)
    session: Session = SessionFactories[shard_id]()

    try:
        yield session
    finally:
        session.close()

@contextmanager
def get_shard_session_for_shard(shard_id: int):
    if shard_id not in SessionFactories:
        raise ValueError(f"Invalid shard ID: {shard_id}")

    session: Session = SessionFactories[shard_id]()

    try:
        yield session
    finally:
        session.close()