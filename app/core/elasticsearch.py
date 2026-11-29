import os

from elasticsearch import Elasticsearch

ELASTICSEARCH_URL = os.getenv(
    "ELASTICSEARCH_URL",
    "http://elasticsearch:9200",
)

BOOKS_INDEX = os.getenv("BOOKS_INDEX", "books")
SEMANTIC_BOOKS_INDEX = os.getenv(
    "SEMANTIC_BOOKS_INDEX",
    "books_semantic",
)

es_client = Elasticsearch(
    ELASTICSEARCH_URL,
    request_timeout=30,
)

# Backward-compatible alias
es = es_client


def get_elasticsearch() -> Elasticsearch:
    """Return the configured Elasticsearch client."""
    return es_client
