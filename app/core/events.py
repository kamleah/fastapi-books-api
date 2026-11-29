"""Hooks called after a book is created.

`publish_book_created` logs; `publish_book_creation_email` publishes a Kafka event
that the email-worker consumes. Add new side effects (webhooks, metrics) here.
Search indexing does not happen here - see app/workers/outbox_worker.py.
"""
import logging
from typing import Any

from app.services.notifications import send_email_notification

logger = logging.getLogger(__name__)


def publish_book_created(book: Any) -> None:
    """
    Compatibility hook for book-created notifications.

    Search indexing is handled separately by the transactional
    outbox worker. No Kafka implementation is currently available.
    """
    logger.info(
        "Book created: id=%s, title=%s",
        getattr(book, "id", None),
        getattr(book, "title", None),
    )


def publish_book_creation_email(
    book: Any,
    author_email: str | None,
) -> None:
    """
    Notify the author by email (through Kafka) that their book was created.

    The email-worker container consumes the event. Failures are logged and ignored
    (see app/services/notifications.py), so they never break book creation.
    """
    if not author_email:
        logger.info(
            "Book-creation email skipped: author has no email (book_id=%s)",
            getattr(book, "id", None),
        )
        return

    send_email_notification(
        to=author_email,
        subject=f"Your book '{getattr(book, 'title', '')}' was added",
        body=(
            f"Hello! Your book '{getattr(book, 'title', '')}' "
            f"(ISBN {getattr(book, 'isbn', '')}) has been added to the catalogue."
        ),
    )
