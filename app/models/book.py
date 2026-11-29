"""ORM model for the `books` table.

Note: this file uses the newer SQLAlchemy 2.0 style (`Mapped[...]` +
`mapped_column`), while author.py uses the classic `Column(...)` style.
Both work and can be mixed; prefer the 2.0 style for new code.
"""
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from sqlalchemy import Text


class Book(Base):
    """One book. Every book belongs to exactly one author (many-to-one)."""
    __tablename__ = "books"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    isbn: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False, index=True
    )
    # Numeric(10, 2) = up to 10 digits with 2 after the decimal point. Use Decimal
    # (not float) for money to avoid rounding errors.
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    # Foreign key: stores the id of a row in the `authors` table. The database refuses
    # ids that do not exist.
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id"), nullable=False)
    # Python-side link to the Author object (`book.author.name`).
    author: Mapped["Author"] = relationship(
        back_populates="books",
    )
    # Optional long text, added later by the migration `add_book_description`. Used by
    # semantic search / RAG.
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
