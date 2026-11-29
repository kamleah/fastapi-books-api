"""ORM model for the `outbox_events` table (the 'Transactional Outbox' pattern).

THE PROBLEM: when a book is saved we must also update Elasticsearch. If we
called Elasticsearch directly and it was down, the two systems would
disagree.

THE SOLUTION: in the SAME database transaction that saves the book we also
insert an OutboxEvent row. A background worker (app/workers/outbox_worker.py)
reads unprocessed rows and updates Elasticsearch, retrying on failure.
Either both rows are saved or neither is.
"""
from datetime import datetime

from sqlalchemy import DateTime, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime
from app.core.database import Base


class OutboxEvent(Base):
    """One pending 'something happened' message, waiting to be delivered by the worker."""
    __tablename__ = "outbox_events"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    # What happened: book_created, book_updated or book_deleted.
    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    # id of the thing the event is about (the book id).
    aggregate_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )

    # JSON snapshot of the data the worker needs, so it never has to re-query the book.
    payload: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    # How many times processing has failed so far.
    attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    # Text of the most recent failure, for debugging.
    last_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # NULL = not delivered yet. Set when the worker succeeds.
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Do not retry before this time (exponential back-off).
    next_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Set after too many failures. 'Dead letter' events are skipped and must be
    # inspected by an admin (see /api/v1/admin/outbox).
    dead_lettered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
