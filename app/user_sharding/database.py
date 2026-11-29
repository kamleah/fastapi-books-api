
"""Learning module: users sharded by EMAIL across 3 databases (user-shard-0/1/2).

Login looks the user up on the one shard their email maps to, so no cross-shard query is needed.
"""
import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


SHARD_COUNT = 3

USER_SHARD_DATABASE_URLS = {
    0: os.getenv(
        "USER_SHARD_0_DATABASE_URL",
        "postgresql+psycopg://users_user:users_password@localhost:5437/users_db",
    ),
    1: os.getenv(
        "USER_SHARD_1_DATABASE_URL",
        "postgresql+psycopg://users_user:users_password@localhost:5438/users_db",
    ),
    2: os.getenv(
        "USER_SHARD_2_DATABASE_URL",
        "postgresql+psycopg://users_user:users_password@localhost:5439/users_db",
    ),
}

user_shard_engines = {
    shard_id: create_engine(url, pool_pre_ping=True)
    for shard_id, url in USER_SHARD_DATABASE_URLS.items()
}

UserShardSessionFactories = {
    shard_id: sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    for shard_id, engine in user_shard_engines.items()
}


def get_user_shard_id(email: str) -> int:
    """Route the same normalized email to the same user shard."""
    normalized_email = email.strip().casefold()

    if not normalized_email:
        raise ValueError("Email must not be empty")

    # Stable across Python processes; unlike hash(), this is deterministic.
    # A simple stable hash: add up the bytes of the email, then take the remainder.
    # Python's built-in hash() changes per process, so it cannot be used for routing.
    checksum = sum(normalized_email.encode("utf-8"))
    return checksum % SHARD_COUNT


@contextmanager
def get_user_shard_session(email: str):
    """Open and safely close a session for the email's shard."""
    shard_id = get_user_shard_id(email)
    session: Session = UserShardSessionFactories[shard_id]()

    try:
        yield session
    finally:
        session.close()


@contextmanager
def get_user_shard_session_for_shard(shard_id: int):
    """Open a session for a specific shard, for administration and testing."""
    if shard_id not in UserShardSessionFactories:
        raise ValueError(f"Invalid user shard ID: {shard_id}")

    session: Session = UserShardSessionFactories[shard_id]()

    try:
        yield session
    finally:
        session.close()
