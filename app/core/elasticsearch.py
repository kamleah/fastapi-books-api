"""Elasticsearch client and index names.

Elasticsearch (ES) is a search engine we use next to PostgreSQL:
  * `books`          index -> keyword search (typo tolerant)
  * `books_semantic` index -> vector search ("find books about X" by meaning)
PostgreSQL stays the source of truth; ES only holds searchable copies.
"""
import os

from elasticsearch import Elasticsearch

# Inside Docker the hostname is the Compose service name `elasticsearch`.
ELASTICSEARCH_URL = os.getenv(
    "ELASTICSEARCH_URL",
    "http://elasticsearch:9200",
)

BOOKS_INDEX = os.getenv("BOOKS_INDEX", "books")
SEMANTIC_BOOKS_INDEX = os.getenv(
    "SEMANTIC_BOOKS_INDEX",
    "books_semantic",
)

# One client for the whole process; it keeps an internal HTTP connection pool.
es_client = Elasticsearch(
    ELASTICSEARCH_URL,
    request_timeout=30,
)

# Backward-compatible alias
# Older modules import the name `es`, so we keep it as an alias.
es = es_client


def get_elasticsearch() -> Elasticsearch:
    """Return the configured Elasticsearch client."""
    return es_client
