
"""Semantic (vector) search over books using Elasticsearch `dense_vector` + kNN.

Keyword search matches WORDS; semantic search matches MEANING, so
"stories about wizards at school" can find Harry Potter even if those words
are not in the title.

Flow:  book text -> embedding (Gemini) -> stored in ES   (indexing)
       query text -> embedding (Gemini) -> nearest vectors in ES   (searching)
"""
from app.core.elasticsearch import es_client
from app.models.book import Book
from app.services.genai.embeddings import generate_embedding

SEMANTIC_BOOKS_INDEX = "books_semantic"
# Size of each embedding. Changing the embedding model usually means changing this and
# re-indexing everything.
VECTOR_DIMENSIONS = 3072


def ensure_semantic_index() -> None:
    """Create the `books_semantic` index (with a cosine-similarity vector field) if it does not exist."""
    if es_client.indices.exists(index=SEMANTIC_BOOKS_INDEX):
        return

    es_client.indices.create(
        index=SEMANTIC_BOOKS_INDEX,
        mappings={
            "properties": {
                "book_id": {"type": "integer"},
                "title": {"type": "text"},
                "isbn": {"type": "keyword"},
                "author_id": {"type": "integer"},
                "author_name": {"type": "text"},
                "description": {"type": "text"},
                "search_text": {"type": "text"},
                "embedding": {
                    "type": "dense_vector",
                    "dims": VECTOR_DIMENSIONS,
                    "index": True,
                    # Cosine similarity compares the DIRECTION of two vectors (1.0 =
                    # identical meaning).
                    "similarity": "cosine",
                },
            }
        },
    )


async def index_book_semantically(book: Book) -> None:
    """Embed one book's title/author/ISBN/description and store it in the semantic index."""
    ensure_semantic_index()

    author_name = book.author.name if book.author else "Unknown author"
    description = getattr(book, "description", None) or ""

    search_text = (
        f"Book title: {book.title}. "
        f"Author: {author_name}. "
        f"ISBN: {book.isbn}. "
        f"Description: {description}"
    )

    vector = await generate_embedding(search_text)

    es_client.index(
        index=SEMANTIC_BOOKS_INDEX,
        id=str(book.id),
        document={
            "book_id": book.id,
            "title": book.title,
            "isbn": book.isbn,
            "author_id": book.author_id,
            "author_name": author_name,
            "description": description,
            "search_text": search_text,
            "embedding": vector,
        },
        refresh="wait_for",
    )


async def semantic_search_books(
    query: str,
    size: int = 10,
) -> dict:
    """Embed the query and return the `size` nearest books, each with a similarity `score`."""
    ensure_semantic_index()

    query_vector = await generate_embedding(query)

    response = es_client.search(
        index=SEMANTIC_BOOKS_INDEX,
        size=size,
        knn={
            "field": "embedding",
            "query_vector": query_vector,
            "k": size,
            # kNN is approximate: ES checks this many candidates per shard, then keeps
            # the best `k`. More candidates = slower but more accurate.
            "num_candidates": max(size * 10, 100),
        },
        source=[
            "book_id",
            "title",
            "isbn",
            "author_id",
            "author_name",
            "description",
        ],
    )

    hits = response["hits"]["hits"]

    return {
        "query": query,
        "total": len(hits),
        "results": [
            {
                **hit["_source"],
                "score": hit["_score"],
            }
            for hit in hits
        ],
    }
