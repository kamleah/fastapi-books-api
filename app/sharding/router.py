
"""Demo endpoints for tenant sharding  ->  /api/sharding/*

Pass the tenant as a query parameter (`?tenant_id=1`); the request is routed to that tenant's
shard. `GET /api/sharding/debug/shards` shows how the data is spread across the shards.
"""
from fastapi import APIRouter, HTTPException, Query, Path
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from app.sharding.database import (
    engines,
    get_shard_id,
    get_shard_session,
    get_shard_session_for_shard,
)

from app.sharding.database import (
    engines,
    get_shard_id,
    get_shard_session,
)
from app.sharding.models import ShardedBook
from app.sharding.schemas import (
    ShardedBookCreate,
    ShardedBookResponse,
)

router = APIRouter(prefix="/api/sharding", tags=["Database Sharding"])


@router.post("/books", response_model=ShardedBookResponse)
def create_book(
    payload: ShardedBookCreate,
    tenant_id: int = Query(..., ge=1, le=2_147_483_647),
):
    shard_id = get_shard_id(tenant_id)

    try:
        with get_shard_session(tenant_id) as session:
            book = ShardedBook(
                tenant_id=tenant_id,
                title=payload.title,
                author=payload.author,
            )
            session.add(book)
            session.commit()
            session.refresh(book)

            return book

    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Database operation failed on shard-{shard_id}",
        ) from exc


@router.get("/books", response_model=list[ShardedBookResponse])
def list_books(tenant_id: int = Query(..., ge=1)):
    shard_id = get_shard_id(tenant_id)

    try:
        with get_shard_session(tenant_id) as session:
            statement = (
                select(ShardedBook)
                .where(ShardedBook.tenant_id == tenant_id)
                .order_by(ShardedBook.id)
            )
            return list(session.scalars(statement).all())

    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Database operation failed on shard-{shard_id}",
        ) from exc


@router.get("/books/{book_id}", response_model=ShardedBookResponse)
def get_book(
    book_id: int = Path(..., ge=1),
    tenant_id: int = Query(..., ge=1, le=2_147_483_647),
):
    shard_id = get_shard_id(tenant_id)

    try:
        with get_shard_session(tenant_id) as session:
            statement = select(ShardedBook).where(
                ShardedBook.id == book_id,
                ShardedBook.tenant_id == tenant_id,
            )
            book = session.scalar(statement)

            if book is None:
                raise HTTPException(
                    status_code=404,
                    detail="Book not found for this tenant",
                )

            return book

    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Database operation failed on shard-{shard_id}",
        ) from exc


@router.get("/debug/shards")
def inspect_shards():
    results = []

    for shard_id, engine in engines.items():
        try:
            with engine.connect() as connection:
                count = connection.scalar(
                    select(func.count()).select_from(ShardedBook)
                )

                results.append({
                    "shard_id": shard_id,
                    "database": "shard_db",
                    "book_count": count,
                    "status": "connected",
                })

        except SQLAlchemyError:
            results.append({
                "shard_id": shard_id,
                "database": "shard_db",
                "book_count": None,
                "status": "unavailable",
            })

    return {
        "shard_count": len(results),
        "shards": results,
    }



@router.get("/all-books", response_model=list[ShardedBookResponse])
def list_all_books():
    all_books = []

    for shard_id, engine in engines.items():
        try:
            with get_shard_session_for_shard(shard_id) as session:
                statement = (
                    select(ShardedBook)
                    .order_by(ShardedBook.tenant_id, ShardedBook.id)
                )
                books = session.scalars(statement).all()
                all_books.extend(books)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Could not read books from shard-{shard_id}",
            ) from exc

    return all_books
