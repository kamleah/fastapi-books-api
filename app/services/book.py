
"""Service layer for books: validation, transactions and outbox events.

Every create/update/delete here writes an OutboxEvent in the SAME transaction
as the book change (see app/models/outbox_event.py). That guarantees the
search index will eventually match the database.
"""
import math

from sqlalchemy.orm import Session

from app.models.book import Book
from app.models.outbox_event import OutboxEvent
from app.repositories import author as author_repository
from app.repositories import book as book_repository
from app.schemas.book import BookCreate, BookUpdate
from app.core.events import (
    publish_book_created,
    publish_book_creation_email,
)


def create_book(
    db: Session,
    data: BookCreate,
) -> Book:
    # Rule 1: the author must exist (otherwise the foreign key would fail).
    # Correct repository method: get_by_id()
    """Validate (author exists, ISBN unique), save the book + an outbox event atomically, then
    call the notification hooks.
    """
    author = author_repository.get_by_id(db, data.author_id)

    if not author:
        raise ValueError("Author with this ID does not exist")

    # Rule 2: ISBNs are unique. Checking first gives a friendly error instead of a raw
    # database error.
    existing_book = book_repository.get_book_by_isbn(
        db,
        data.isbn,
    )

    if existing_book:
        raise ValueError("Book with this ISBN already exists")

    try:
        book = book_repository.create_book(
            db=db,
            title=data.title,
            isbn=data.isbn,
            price=data.price,
            author_id=data.author_id,
            description=data.description,
        )

        # ONE transaction, TWO rows (book + outbox event). `commit()` saves both or
        # neither.
        # Store the event in the same transaction.
        outbox_event = OutboxEvent(
            event_type="book_created",
            aggregate_id=book.id,
            payload={
                "book_id": book.id,
                "title": book.title,
                "isbn": book.isbn,
                "price": float(book.price),
                "description": book.description,
                "author_id": author.id,
                "author_name": author.name,
                "author_email": author.email,
            },
        )

        db.add(outbox_event)
        db.commit()
        db.refresh(book)

    except Exception:
        db.rollback()
        raise

    # Runs only AFTER a successful commit, so we never announce a book that failed to save.
    # Preserve existing event publishing behavior.
    publish_book_created(book)

    publish_book_creation_email(
        book=book,
        author_email=author.email,
    )

    return book


def get_book(
    db: Session,
    book_id: int,
) -> Book | None:
    """Return one book or None."""
    return book_repository.get_book_by_id(db, book_id)


def get_books(
    db: Session,
    page: int = 1,
    page_size: int = 10,
    search: str | None = None,
    author_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    sort_by: str = "id",
    order: str = "asc",
) -> dict:
    """Validate paging/price arguments and return one page of books as a dict (items + total +
    paging metadata).
    """
    if page < 1:
        raise ValueError("Page must be greater than or equal to 1")

    if page_size < 1 or page_size > 100:
        raise ValueError("Page size must be between 1 and 100")

    if min_price is not None and max_price is not None:
        if min_price > max_price:
            raise ValueError("Minimum price cannot exceed maximum price")

    items = book_repository.get_books(
        db=db,
        page=page,
        page_size=page_size,
        search=search,
        author_id=author_id,
        min_price=min_price,
        max_price=max_price,
        sort_by=sort_by,
        order=order,
    )

    total = book_repository.count_books(
        db=db,
        search=search,
        author_id=author_id,
        min_price=min_price,
        max_price=max_price,
    )

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total else 0,
    }


def update_book(
    db: Session,
    book_id: int,
    data: BookUpdate,
) -> Book | None:
    """Partially update a book. Returns None if it does not exist; raises ValueError if a rule is broken."""
    book = book_repository.get_book_by_id(db, book_id)

    if book is None:
        return None

    updates = data.model_dump(exclude_unset=True)

    if not updates:
        return book

    # These columns are NOT NULL in the database, so an explicit null from the client is rejected.
    for field in ("title", "isbn", "price", "author_id"):
        if field in updates and updates[field] is None:
            raise ValueError(f"{field.replace('_', ' ').title()} cannot be null")

    if "title" in updates and not updates["title"].strip():
        raise ValueError("Title cannot be empty")

    if "isbn" in updates:
        existing = book_repository.get_book_by_isbn(
            db,
            updates["isbn"],
        )

        if existing and existing.id != book.id:
            raise ValueError("Book with this ISBN already exists")

    # Resolve the target author using the actual repository API.
    # Use the new author_id if one was sent, otherwise keep the current one - then
    # make sure that author exists.
    target_author_id = updates.get("author_id", book.author_id)

    author = author_repository.get_by_id(
        db,
        target_author_id,
    )

    if author is None:
        raise ValueError("Author with this ID does not exist")

    try:
        book = book_repository.update_book(
            db,
            book,
            updates,
        )

        # Same outbox idea as create: the worker will refresh the search index.
        # Store the update event atomically with the book update.
        outbox_event = OutboxEvent(
            event_type="book_updated",
            aggregate_id=book.id,
            payload={
                "book_id": book.id,
                "title": book.title,
                "isbn": book.isbn,
                "price": float(book.price),
                "description": book.description,
                "author_id": author.id,
                "author_name": author.name,
                "author_email": author.email,
            },
        )

        db.add(outbox_event)
        db.commit()
        db.refresh(book)

    except Exception:
        db.rollback()
        raise

    return book


def delete_book(
    db: Session,
    book_id: int,
) -> bool:
    """Delete a book and record a `book_deleted` outbox event. Returns False if it does not exist."""
    book = book_repository.get_book_by_id(db, book_id)

    if book is None:
        return False

    try:
        outbox_event = OutboxEvent(
            event_type="book_deleted",
            aggregate_id=book.id,
            payload={
                "book_id": book.id,
            },
        )

        db.add(outbox_event)

        book_repository.delete_book(db, book)

        # The repository's delete already commits; this final commit keeps the intent explicit.
        # Commit deletion and outbox event atomically.
        db.commit()

    except Exception:
        db.rollback()
        raise

    return True
