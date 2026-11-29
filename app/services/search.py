"""Elasticsearch helpers for keyword search.

Elasticsearch stores each book as a JSON 'document' inside an 'index'
(think: table). It builds an inverted index of the words, which makes text
search fast and lets it rank results by relevance.
"""
from elasticsearch import NotFoundError
from elasticsearch.helpers import bulk
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.elasticsearch import es_client, BOOKS_INDEX
from app.models.book import Book


# The 'mapping' is the index schema. `text` fields are analysed for full-text search;
# `keyword` fields are matched exactly (useful for sorting and ISBN).
BOOK_MAPPING = {
    "properties": {
        "book_id": {"type": "integer"},
        "title": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword"}},
        },
        "isbn": {"type": "keyword"},
        # scaled_float stores prices as integers internally (x100) - compact and exact
        # to 2 decimals.
        "price": {"type": "scaled_float", "scaling_factor": 100},
        "author_id": {"type": "integer"},
        "author_name": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword"}},
        },
        "author_email": {"type": "keyword"},
    }
}


def ensure_books_index() -> None:
    """Create the `books` index with our field mapping if it does not exist yet (safe to call many times)."""
    if not es_client.indices.exists(index=BOOKS_INDEX):
        es_client.indices.create(
            index=BOOKS_INDEX,
            mappings=BOOK_MAPPING,
        )


def index_book(book: Book) -> None:
    """Add or replace ONE book document. `refresh='wait_for'` waits until it is searchable."""
    ensure_books_index()

    es_client.index(
        index=BOOKS_INDEX,
        id=str(book.id),
        document={
            "book_id": book.id,
            "title": book.title,
            "isbn": book.isbn,
            "price": float(book.price),
            "author_id": book.author_id,
            "author_name": book.author.name,
            "author_email": book.author.email,
        },
        refresh="wait_for",
    )


def delete_book_from_index(book_id: int) -> None:
    """Remove one book document. A missing document is not an error."""
    try:
        es_client.delete(
            index=BOOKS_INDEX,
            id=str(book_id),
            refresh="wait_for",
        )
    except NotFoundError:
        pass


def reindex_all_books(db: Session) -> int:
    """Rebuild the whole index from PostgreSQL using one bulk request. Returns how many books
    were indexed. Run it via scripts/reindex_books.py.
    """
    ensure_books_index()

    books = db.scalars(
        # `joinedload` fetches each book's author in the same SQL query, avoiding one extra query per book (the 'N+1 problem').
        select(Book).options(joinedload(Book.author)).order_by(Book.id)
    ).all()

    actions = [
        {
            "_op_type": "index",
            "_index": BOOKS_INDEX,
            "_id": str(book.id),
            "_source": {
                "book_id": book.id,
                "title": book.title,
                "isbn": book.isbn,
                "price": float(book.price),
                "author_id": book.author_id,
                "author_name": book.author.name,
                "author_email": book.author.email,
            },
        }
        for book in books
    ]

    if actions:
        bulk(es_client, actions, refresh="wait_for")

    return len(actions)


def search_books(query: str, page: int = 1, size: int = 10) -> dict:
    """Run a fuzzy multi-field search and return a page of scored results."""
    ensure_books_index()

    response = es_client.search(
        index=BOOKS_INDEX,
        from_=(page - 1) * size,
        size=size,
        query={
            "multi_match": {
                "query": query,
                "fields": [
                    # `^3` is a boost: a match in the title counts 3x, an author name match 2x.
                    "title^3",
                    "author_name^2",
                    "isbn",
                    "author_email",
                ],
                "type": "best_fields",
                # Typo tolerance: 'hary poter' still finds 'Harry Potter'.
                "fuzziness": "AUTO",
            }
        },
    )

    return {
        "total": response["hits"]["total"]["value"],
        "page": page,
        "size": size,
        "results": [
            {
                **hit["_source"],
                "score": hit["_score"],
            }
            for hit in response["hits"]["hits"]
        ],
    }