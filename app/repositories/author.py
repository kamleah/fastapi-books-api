
from sqlalchemy.orm import Session
from sqlalchemy import func, select

from app.models import Author


def get_by_id(db: Session, author_id: int):
    return db.query(Author).filter(Author.id == author_id).first()


def get_by_email(db: Session, email: str):
    return db.query(Author).filter(Author.email == email).first()


def get_all(db: Session, skip: int = 0, limit: int = 100):
    return db.query(Author).offset(skip).limit(limit).all()


def create(db: Session, *, name: str, email: str | None = None):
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
    offset = (page - 1) * page_size

    stmt = (
        select(Author)
        .order_by(Author.id)
        .offset(offset)
        .limit(page_size)
    )

    return list(db.scalars(stmt).all())


def count_authors(db: Session) -> int:
    stmt = select(func.count()).select_from(Author)
    return db.scalar(stmt) or 0

def update_author(
    db: Session,
    author: Author,
    updates: dict,
) -> Author:
    for field, value in updates.items():
        setattr(author, field, value)

    db.flush()
    return author

def delete_author(db: Session, author: Author) -> None:
    db.delete(author)
    db.flush()