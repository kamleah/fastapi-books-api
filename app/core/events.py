import logging
from typing import Any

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
    Compatibility hook for book-creation email notifications.

    Email delivery is not configured in the restored source.
    """
    logger.info(
        "Book-creation email notification skipped: "
        "book_id=%s, recipient_configured=%s",
        getattr(book, "id", None),
        bool(author_email),
    )
