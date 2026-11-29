"""SQLAlchemy engine/session setup shared by API and workers."""
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import DATABASE_URL

# pool_pre_ping avoids reusing stale connections after a DB restart.
# The engine owns the pool of PostgreSQL connections. Create it once per process.
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
# A factory for sessions. autocommit=False means WE decide when to `commit()`;
# autoflush=False means pending changes are not sent to the DB until we flush or
# commit.
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
# Parent class of every ORM model (Author, Book, ...). Alembic reads `Base.metadata`
# to find the tables.
Base = declarative_base()


# Used as `db: Session = Depends(get_db)` in routers. FastAPI runs the code before
# `yield`, injects the session, then runs `finally` after the response is sent.
def get_db():
    """FastAPI dependency: one session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
