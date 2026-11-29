
"""Repository layer for authors: the ONLY place that talks SQL about authors.

Rules of thumb for this layer:
  * no business rules, no HTTP errors - just read and write data
  * functions take a `Session` and return model objects
  * `flush()` sends SQL to the DB inside the open transaction; the SERVICE
    decides when to `commit()`
"""
from sqlalchemy.orm import Session
from sqlalchemy import func, select

from app.models import Author


def get_by_id(db: Session, author_id: int):
    """Return the author with this id, or None."""
    return db.query(Author).filter(Author.id == author_id).first()


def get_by_email(db: Session, email: str):
    """Return the author with this email, or None (emails are unique)."""
    return db.query(Author).filter(Author.email == email).first()


def get_all(db: Session, skip: int = 0, limit: int = 100):
    """Simple offset/limit list (older helper; the paginated `get_authors` is preferred)."""
    return db.query(Author).offset(skip).limit(limit).all()


def create(db: Session, *, name: str, email: str | None = None):
    """Insert an author and COMMIT. `refresh` reloads the row so `author.id` is populated."""
    author = Author(name=name, email=email)
    db.add(author)
    db.commit()
    db.refresh(author)
    return author


def get_authors(
    db: Session,
    page: int = 1,
    page_size: int = 10,
):
    # Pagination maths: page 3 with 10 per page skips the first 20 rows.
    """One page of authors ordered by id. Page 1 = offset 0."""
    offset = (page - 1) * page_size

    stmt = (
        select(Author)
        .order_by(Author.id)
        .offset(offset)
        .limit(page_size)
    )

    return list(db.scalars(stmt).all())


def count_authors(db: Session) -> int:
    """Total number of authors (needed to compute total_pages)."""
    stmt = select(func.count()).select_from(Author)
    return db.scalar(stmt) or 0

def update_author(
    db: Session,
    author: Author,
    updates: dict,
) -> Author:
    """Apply a dict of changes to an author. `flush`, no commit - the caller commits."""
    for field, value in updates.items():
        setattr(author, field, value)

    db.flush()
    return author

def delete_author(db: Session, author: Author) -> None:
    """Delete an author. `flush`, no commit - the caller commits."""
    db.delete(author)
    db.flush()