
from sqlalchemy.orm import Session
from app.models.outbox_event import OutboxEvent
from app.repositories import book as book_repository
from app.models.book import Book
from sqlalchemy import func, or_, select

from app.models.book import Book

def create_book(
    db: Session,
    title: str,
    isbn: str,
    price: float,
    author_id: int,
) -> Book:
    book = Book(
        title=title,
        isbn=isbn,
        price=price,
        author_id=author_id,
    )
    db.add(book)
    db.flush()  # Get the generated ID without committing
    return book


def get_book_by_id(
    db: Session,
    book_id: int,
) -> Book | None:
    stmt = select(Book).where(Book.id == book_id)
    return db.scalar(stmt)


def get_book_by_isbn(
    db: Session,
    isbn: str,
) -> Book | None:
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
    stmt = select(Book)

    # 1. Search by title or ISBN
    if search:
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
    sort_columns = {
        "id": Book.id,
        "title": Book.title,
        "price": Book.price,
    }

    sort_column = sort_columns[sort_by]

    if order == "desc":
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
    db.delete(book)
    db.commit()


def update_book(
    db: Session,
    book: Book,
    updates: dict,
) -> Book:
    for field, value in updates.items():
        setattr(book, field, value)

    db.flush()
    return book
