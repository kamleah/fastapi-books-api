
"""ORM model for the `authors` table.

An ORM (Object Relational Mapper) lets us work with Python objects instead of
raw SQL: `Author(name="Ada")` becomes a row in the `authors` table.
"""
from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import relationship

from app.core.database import Base


class Author(Base):
    # The real table name in PostgreSQL.
    """One author. An author can have many books (one-to-many)."""
    __tablename__ = "authors"

    # Primary key. `index=True` adds a database index so lookups by id are fast.
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    # `unique=True` -> two authors cannot share an email. `nullable=True` -> email is optional.
    email = Column(String(255), unique=True, nullable=True)

    # Not a column! This gives `author.books` (a list of Book objects).
    # `back_populates` links it to `Book.author`.
    books = relationship("Book", back_populates="author")
