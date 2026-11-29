"""Rebuild the Elasticsearch `books` index from PostgreSQL.

Run it inside the API container after seeding data:
    docker compose exec api python -m scripts.reindex_books
"""
from app.core.database import SessionLocal
from app.services.search import reindex_all_books


def main():
    with SessionLocal() as db:
        count = reindex_all_books(db)

    print(f"Indexed {count} books into Elasticsearch.")


if __name__ == "__main__":
    main()