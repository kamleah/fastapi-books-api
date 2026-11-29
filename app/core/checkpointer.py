from sqlalchemy.engine import make_url
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.core.config import DATABASE_URL


def create_checkpoint_pool() -> AsyncConnectionPool:
    """
    Create an async PostgreSQL connection pool for LangGraph checkpoints.
    Uses the existing application DATABASE_URL.
    """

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
            "autocommit": True,
            "prepare_threshold": 0,
            "row_factory": dict_row,
        },
        open=False,
    )