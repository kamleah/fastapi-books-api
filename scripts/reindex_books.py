from app.core.database import SessionLocal
from app.services.search import reindex_all_books


def main():
    with SessionLocal() as db:
        count = reindex_all_books(db)

    print(f"Indexed {count} books into Elasticsearch.")


if __name__ == "__main__":
    main()