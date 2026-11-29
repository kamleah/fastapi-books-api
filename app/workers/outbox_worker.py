import logging
import time
from datetime import datetime, timedelta, timezone

from elasticsearch import NotFoundError
from sqlalchemy import or_, select

from app.core.database import SessionLocal
from app.core.elasticsearch import es_client, BOOKS_INDEX
from app.models.outbox_event import OutboxEvent
from app.services.search import ensure_books_index
import asyncio

from app.services.genai.embeddings import generate_embedding
from app.services.genai.semantic_search import (
    SEMANTIC_BOOKS_INDEX,
    ensure_semantic_index,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 5
BATCH_SIZE = 20
MAX_RETRY_DELAY_SECONDS = 120
MAX_RETRY_ATTEMPTS = 5


def retry_delay_seconds(attempts: int) -> int:
    """Exponential backoff: 5, 10, 20, 40 seconds, capped at 120."""
    attempts = max(1, attempts)
    return min(
        5 * (2 ** (attempts - 1)),
        MAX_RETRY_DELAY_SECONDS,
    )


def index_semantic_payload(document_id: str, payload: dict) -> None:
    """Index the book metadata in the separate semantic index."""
    title = payload.get("title")
    isbn = payload.get("isbn")

    if not title or not isbn:
        raise ValueError(
            "Book event payload must include title and isbn "
            "for semantic indexing."
        )

    author_name = payload.get("author_name") or "Unknown author"
    description = payload.get("description") or ""

    search_text = (
        f"Book title: {title}. "
        f"Author: {author_name}. "
        f"ISBN: {isbn}."
        f"Description: {description}"
    )

    vector = asyncio.run(generate_embedding(search_text))

    ensure_semantic_index()

    es_client.index(
        index=SEMANTIC_BOOKS_INDEX,
        id=document_id,
        document={
            "book_id": int(document_id),
            "title": title,
            "isbn": isbn,
            "author_id": payload.get("author_id"),
            "author_name": author_name,
            "search_text": search_text,
            "embedding": vector,
        },
        refresh="wait_for",
    )


def process_event(event: OutboxEvent) -> None:
    """Apply one outbox event to Elasticsearch."""
    payload = event.payload
    document_id = str(event.aggregate_id)

    if event.event_type in {"book_created", "book_updated"}:
        # Preserve the existing keyword-search index update.
        es_client.index(
            index=BOOKS_INDEX,
            id=document_id,
            document=payload,
            refresh="wait_for",
        )

        # Also update the separate semantic-search index.
        index_semantic_payload(document_id, payload)

    elif event.event_type == "book_deleted":
        # Delete from the existing keyword index.
        try:
            es_client.delete(
                index=BOOKS_INDEX,
                id=document_id,
                refresh="wait_for",
            )
        except NotFoundError:
            pass

        # Delete from the semantic index as well.
        try:
            es_client.delete(
                index=SEMANTIC_BOOKS_INDEX,
                id=document_id,
                refresh="wait_for",
            )
        except NotFoundError:
            pass

    else:
        raise ValueError(
            f"Unsupported event type: {event.event_type}"
        )


def process_pending_events() -> int:
    """Process due events that have not been processed or dead-lettered."""
    processed_count = 0
    now = datetime.now(timezone.utc)

    with SessionLocal() as db:
        events = db.scalars(
            select(OutboxEvent)
            .where(
                OutboxEvent.processed_at.is_(None),
                OutboxEvent.dead_lettered_at.is_(None),
                or_(
                    OutboxEvent.next_retry_at.is_(None),
                    OutboxEvent.next_retry_at <= now,
                ),
            )
            .order_by(OutboxEvent.id)
            .limit(BATCH_SIZE)
        ).all()

        for event in events:
            event_id = event.id
            event_type = event.event_type

            try:
                process_event(event)

                event.processed_at = datetime.now(timezone.utc)
                event.last_error = None
                event.next_retry_at = None

                db.commit()
                processed_count += 1

                logger.info(
                    "Processed outbox event id=%s type=%s failures=%s",
                    event_id,
                    event_type,
                    event.attempts,
                )

            except Exception as exc:
                db.rollback()

                # Reload the event after rollback.
                failed_event = db.get(OutboxEvent, event_id)

                if failed_event is not None:
                    failed_event.attempts += 1
                    failed_event.last_error = str(exc)[:4000]

                    if failed_event.attempts >= MAX_RETRY_ATTEMPTS:
                        failed_event.dead_lettered_at = (
                            datetime.now(timezone.utc)
                        )
                        failed_event.next_retry_at = None

                        db.commit()

                        logger.error(
                            "Outbox event id=%s type=%s moved to dead letter "
                            "after %s failed attempts",
                            event_id,
                            event_type,
                            failed_event.attempts,
                        )

                    else:
                        delay = retry_delay_seconds(
                            failed_event.attempts
                        )
                        failed_event.next_retry_at = (
                            datetime.now(timezone.utc)
                            + timedelta(seconds=delay)
                        )

                        db.commit()

                        logger.warning(
                            "Outbox event id=%s type=%s failed; "
                            "attempt=%s retry_in=%s_seconds",
                            event_id,
                            event_type,
                            failed_event.attempts,
                            delay,
                        )

                logger.exception(
                    "Failed to process outbox event id=%s",
                    event_id,
                )

    return processed_count


def main() -> None:
    logger.info("Starting outbox worker")

    while True:
        try:
            ensure_books_index()
            count = process_pending_events()

            if count:
                logger.info(
                    "Processed %s outbox event(s)",
                    count,
                )

        except Exception:
            logger.exception("Outbox polling cycle failed")

        time.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()