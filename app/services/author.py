"""Service layer for authors: business rules live here.

Services call repositories, check rules ("emails must be unique"), manage the
transaction (commit / rollback) and raise `ValueError` when a rule is broken.
Callers (routers, the MCP server) turn those errors into HTTP / tool errors.
"""
import math

from sqlalchemy.orm import Session

from app.repositories import author as author_repository
from app.models.author import Author
from app.schemas.author import AuthorUpdate

def get_authors(
    db: Session,
    page: int = 1,
    page_size: int = 10,
) -> dict:
    """Return a dict shaped like PaginatedAuthorsResponse (items + paging metadata)."""
    items = author_repository.get_authors(
        db=db,
        page=page,
        page_size=page_size,
    )

    total = author_repository.count_authors(db)

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        # ceil(25 / 10) = 3 pages. With 0 rows the result is 0 pages.
        "total_pages": math.ceil(total / page_size),
    }


def get_author(
    db: Session,
    author_id: int,
) -> Author | None:
    """Return one author or None."""
    return author_repository.get_by_id(
        db=db,
        author_id=author_id,
    )

def create_author(
    db: Session,
    name: str,
    email: str | None = None,
) -> Author:
    """Trim the name, lower-case the email, reject duplicate emails, then create the author."""
    name = name.strip()

    if not name:
        raise ValueError("Author name cannot be empty")

    if email:
        email = email.strip().lower()

        existing_author = author_repository.get_by_email(
            db=db,
            email=email,
        )

        if existing_author:
            raise ValueError("An author with this email already exists")

    return author_repository.create(
        db=db,
        name=name,
        email=email,
    )

def update_author(
    db: Session,
    author_id: int,
    data: AuthorUpdate,
) -> Author | None:

    """Partially update an author. Returns None if the id does not exist; raises ValueError if
    a rule is broken.
    """
    author = author_repository.get_by_id(db, author_id)

    if not author:
        return None

    # `exclude_unset=True` keeps ONLY the fields the client sent, so a PATCH never overwrites other columns with None.
    updates = data.model_dump(exclude_unset=True)

    if not updates:
        raise ValueError("At least one field must be provided")

    if "name" in updates:
        if updates["name"] is None or not updates["name"].strip():
            raise ValueError("Author name cannot be empty")

        updates["name"] = updates["name"].strip()

    if "email" in updates and updates["email"] is not None:
        email = updates["email"].strip().lower()

        if not email:
            raise ValueError("Email cannot be empty. Use null to remove it.")

        existing = author_repository.get_by_email(db, email)

        if existing and existing.id != author.id:
            raise ValueError("An author with this email already exists")

        updates["email"] = email

    try:
        # Wrap the write in try/except: if anything fails we roll back so the DB is
        # never left half-updated.
        author = author_repository.update_author(
            db=db,
            author=author,
            updates=updates,
        )

        db.commit()
        db.refresh(author)

    except Exception:
        db.rollback()
        raise

    return author


def delete_author(db: Session, author_id: int) -> bool:
    """Delete an author only if they own no books. Returns False when the id does not exist."""
    author = author_repository.get_by_id(db=db, author_id=author_id)

    if author is None:
        return False

    # Business rule: refuse to delete an author who still has books (the foreign key would break).
    if author.books:
        raise ValueError(
            f"Cannot delete author ID {author_id}: "
            f"this author has {len(author.books)} associated book(s). "
            "Reassign or remove the books first."
        )

    try:
        author_repository.delete_author(db=db, author=author)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise