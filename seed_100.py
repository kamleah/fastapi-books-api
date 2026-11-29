from decimal import Decimal

from app.core.database import SessionLocal
from app.models.author import Author
from app.models.book import Book


db = SessionLocal()

try:
    authors = []

    # Create 100 authors
    for i in range(1, 101):
        author = Author(
            name=f"Test Author {i}",
            email=f"author{i}@example.com",
        )
        db.add(author)
        authors.append(author)

    db.flush()

    # Create 100 books
    for i, author in enumerate(authors, start=1):
        book = Book(
            title=f"Test Book {i} - A Long Description Performance Testing Book",
            isbn=f"978000000{i:04d}",
            price=Decimal(f"{100 + i}.99"),
            author_id=author.id,
        )
        db.add(book)

    db.commit()

    print("Successfully created 100 authors and 100 books.")

finally:
    db.close()