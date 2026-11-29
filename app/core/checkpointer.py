"""PostgreSQL connection pool used by LangGraph to store AI chat memory.

LangGraph 'checkpoints' every step of an agent run. Saving them in
PostgreSQL means a conversation survives restarts and can be resumed by
its `thread_id` (see app/services/conversation.py).
"""
from sqlalchemy.engine import make_url
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.core.config import DATABASE_URL


def create_checkpoint_pool() -> AsyncConnectionPool:
    """
    Create an async PostgreSQL connection pool for LangGraph checkpoints.
    Uses the existing application DATABASE_URL.
    """

    # SQLAlchemy URLs look like `postgresql+psycopg://...`. psycopg itself wants plain
    # `postgresql://...`, so we strip the driver part.
    conninfo = (
        make_url(DATABASE_URL)
        .set(drivername="postgresql")
        .render_as_string(hide_password=False)
    )

    return AsyncConnectionPool(
        conninfo=conninfo,
        min_size=1,
        max_size=5,
        kwargs={
            # LangGraph's saver manages its own writes, so autocommit is required.
            "autocommit": True,
            "prepare_threshold": 0,
            "row_factory": dict_row,
        },
        # Do not open connections on construction; `lifespan` in main.py opens the
        # pool with `await pool.open()`.
        open=False,
    )