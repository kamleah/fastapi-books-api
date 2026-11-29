"""Shared pytest fixtures.

The tests run against an in-memory SQLite database, so they need NO Docker, PostgreSQL,
Elasticsearch, RabbitMQ, Kafka or Gemini key. Only the tables the tests use are created.
"""
import os

# Must be set before the app modules are imported (they read the environment at import time).
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")
os.environ.pop("KAFKA_BOOTSTRAP_SERVERS", None)

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.models.author import Author
from app.models.book import Book
from app.models.outbox_event import OutboxEvent
from app.models.report_job import ReportJob
from app.routers import author as author_router
from app.routers import books as books_router
from app.routers import reports as reports_router


@pytest.fixture()
def db():
    """A fresh empty database (and session) for every test."""
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # one shared connection, so the in-memory DB survives
    )
    Base.metadata.create_all(
        engine,
        tables=[Author.__table__, Book.__table__, OutboxEvent.__table__, ReportJob.__table__],
    )
    session = sessionmaker(bind=engine, autoflush=False)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db):
    """A TestClient for a mini app with the books, authors and reports routers."""
    app = FastAPI()
    app.include_router(author_router.router)
    app.include_router(books_router.router)
    app.include_router(reports_router.router)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


@pytest.fixture()
def author(client):
    """An existing author (id) that books can point to."""
    response = client.post("/api/v1/authors", json={"name": "Ada Lovelace", "email": "ada@example.com"})
    assert response.status_code == 201
    return response.json()


@pytest.fixture()
def make_book(client, author):
    """Factory: create a book through the API."""
    counter = {"n": 0}

    def _make(**overrides):
        counter["n"] += 1
        payload = {
            "title": f"Book {counter['n']}",
            "isbn": f"978000000{counter['n']:04d}",
            "price": "10.00",
            "author_id": author["id"],
        }
        payload.update(overrides)
        return client.post("/api/v1/books", json=payload)

    return _make
