"""Creates the shared-database tables (docker compose runs this for you in the `db-init` service).
"""
from app.shared_db.database import engine
from app.shared_db.models import SharedBase
from app.shared_db import models  # Registers shared models with metadata


def main() -> None:
    SharedBase.metadata.create_all(bind=engine)
    print("Shared database tables are ready.")


if __name__ == "__main__":
    main()