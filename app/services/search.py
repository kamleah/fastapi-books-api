from elasticsearch import NotFoundError
from elasticsearch.helpers import bulk
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.elasticsearch import es_client, BOOKS_INDEX
from app.models.book import Book


BOOK_MAPPING = {
    "properties": {
        "book_id": {"type": "integer"},
        "title": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword"}},
        },
        "isbn": {"type": "keyword"},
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
    if not es_client.indices.exists(index=BOOKS_INDEX):
        es_client.indices.create(
            index=BOOKS_INDEX,
            mappings=BOOK_MAPPING,
        )


def index_book(book: Book) -> None:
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
    try:
        es_client.delete(
            index=BOOKS_INDEX,
            id=str(book_id),
            refresh="wait_for",
        )
    except NotFoundError:
        pass


def reindex_all_books(db: Session) -> int:
    ensure_books_index()

    books = db.scalars(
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
    ensure_books_index()

    response = es_client.search(
        index=BOOKS_INDEX,
        from_=(page - 1) * size,
        size=size,
        query={
            "multi_match": {
                "query": query,
                "fields": [
                    "title^3",
                    "author_name^2",
                    "isbn",
                    "author_email",
                ],
                "type": "best_fields",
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