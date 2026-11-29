
"""Repository layer for books: all SQL for the `books` table lives here.

See app/repositories/author.py for the rules of this layer.
"""
from sqlalchemy.orm import Session
from app.models.outbox_event import OutboxEvent
from app.models.book import Book
from sqlalchemy import func, or_, select

from app.models.book import Book

def create_book(
    db: Session,
    title: str,
    isbn: str,
    price: float,
    author_id: int,
    description: str | None = None,
) -> Book:
    """Add a book to the session and `flush()` to get its generated id WITHOUT committing."""
    book = Book(
        title=title,
        isbn=isbn,
        price=price,
        author_id=author_id,
        description=description,
    )
    db.add(book)
    db.flush()  # Get the generated ID without committing
    return book


def get_book_by_id(
    db: Session,
    book_id: int,
) -> Book | None:
    """Return one book or None."""
    stmt = select(Book).where(Book.id == book_id)
    return db.scalar(stmt)


def get_book_by_isbn(
    db: Session,
    isbn: str,
) -> Book | None:
    """Return the book with this ISBN or None (used to reject duplicates)."""
    stmt = select(Book).where(Book.isbn == isbn)
    return db.scalar(stmt)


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
) -> list[Book]:
    """Return one filtered, sorted, paginated page of books.

    The query is built step by step: start with SELECT, then add WHERE clauses
    only for the filters the caller actually supplied.
    """
    stmt = select(Book)

    # 1. Search by title or ISBN
    if search:
        # `%` is the SQL wildcard; `ilike` is a case-insensitive LIKE. The value is bound as a parameter, so it is safe from SQL injection.
        search_term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Book.title.ilike(search_term),
                Book.isbn.ilike(search_term),
            )
        )

    # 2. Filter by author
    if author_id is not None:
        stmt = stmt.where(Book.author_id == author_id)

    # 3. Filter by price range
    if min_price is not None:
        stmt = stmt.where(Book.price >= min_price)

    if max_price is not None:
        stmt = stmt.where(Book.price <= max_price)

    # 4. Sort using an allowlist of columns
    # Never put user input straight into ORDER BY. We map the allowed names to real
    # columns instead (an 'allowlist').
    sort_columns = {
        "id": Book.id,
        "title": Book.title,
        "price": Book.price,
    }

    sort_column = sort_columns[sort_by]

    if order == "desc":
        # Secondary sort on id keeps the order stable when two rows tie (important for
        # pagination).
        stmt = stmt.order_by(sort_column.desc(), Book.id.asc())
    else:
        stmt = stmt.order_by(sort_column.asc(), Book.id.asc())

    # 5. Apply pagination after filtering and sorting
    offset = (page - 1) * page_size
    stmt = stmt.offset(offset).limit(page_size)

    return list(db.scalars(stmt).all())


def count_books(
    db: Session,
    search: str | None = None,
    author_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
) -> int:
    """Count books matching the same filters as `get_books` (so the UI can show 'page 2 of 9')."""
    stmt = select(func.count()).select_from(Book)

    if search:
        search_term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Book.title.ilike(search_term),
                Book.isbn.ilike(search_term),
            )
        )

    if author_id is not None:
        stmt = stmt.where(Book.author_id == author_id)

    if min_price is not None:
        stmt = stmt.where(Book.price >= min_price)

    if max_price is not None:
        stmt = stmt.where(Book.price <= max_price)

    return db.scalar(stmt) or 0


def delete_book(db: Session, book: Book) -> None:
    """Delete a book and commit."""
    db.delete(book)
    db.commit()


def update_book(
    db: Session,
    book: Book,
    updates: dict,
) -> Book:
    """Apply a dict of changes to a book. `flush`, no commit - the service commits together
    with the outbox event.
    """
    for field, value in updates.items():
        setattr(book, field, value)

    db.flush()
    return book
