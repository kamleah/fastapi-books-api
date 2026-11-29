"""HTTP endpoints for books  ->  /api/v1/books

A router should stay thin: declare the URL, let FastAPI validate the input,
call a service, then turn the result into an HTTP response or error.

  POST   /api/v1/books         create
  GET    /api/v1/books         list (search, filters, sorting, pagination)
  GET    /api/v1/books/{id}    read one
  PATCH  /api/v1/books/{id}    partial update
  DELETE /api/v1/books/{id}    delete

Tip: the first line of each function's docstring shows up as the endpoint
description in the Swagger UI at http://localhost:8000/docs.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.book import BookCreate, BookResponse
from app.services import book as book_service
from app.schemas.book import BookCreate, BookResponse, BookUpdate
from fastapi import APIRouter, Depends, HTTPException, Query, status

from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.schemas.book import (
    BookCreate,
    BookResponse,
    BookUpdate,
    PaginatedBooksResponse,
)

# `prefix` is added in front of every path below; `tags` groups these endpoints in Swagger.
router = APIRouter(
    prefix="/api/v1/books",
    tags=["Books"],
)


@router.post(
    "",
    response_model=BookResponse,
    # 201 = 'Created', the correct code for a POST that makes a new resource.
    status_code=status.HTTP_201_CREATED,
)
def create_book(
    # FastAPI reads the JSON body and validates it against BookCreate. Bad input gives
    # an automatic 422 error.
    data: BookCreate,
    db: Session = Depends(get_db),
):
    """Create a book. A broken business rule (unknown author, duplicate ISBN) becomes 409 Conflict."""
    try:
        # Dependency injection: FastAPI creates one DB session per request (`get_db`)
        # and passes it in as `db`.
        return book_service.create_book(
            db=db,
            data=data,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )


@router.get("", response_model=PaginatedBooksResponse)
def list_books(
    page: int = Query(default=1, ge=1),
    # `Query(...)` declares a URL query parameter with validation (ge = at least, le = at most).
    page_size: int = Query(default=10, ge=1, le=100),
    search: str | None = Query(default=None, min_length=1, max_length=100),
    author_id: int | None = Query(default=None, gt=0),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    # `Literal` limits the value to this fixed list; anything else is rejected with 422.
    sort_by: Literal["id", "title", "price"] = "id",
    order: Literal["asc", "desc"] = "asc",
    db: Session = Depends(get_db),
):
    """List books. Every query parameter is optional; FastAPI validates ranges and allowed values for us."""
    if (
        min_price is not None
        and max_price is not None
        and min_price > max_price
    ):
        raise HTTPException(
            status_code=400,
            detail="min_price cannot be greater than max_price",
        )

    return book_service.get_books(
        db=db,
        page=page,
        page_size=page_size,
        search=search,
        author_id=author_id,
        min_price=float(min_price) if min_price is not None else None,
        max_price=float(max_price) if max_price is not None else None,
        sort_by=sort_by,
        order=order,
    )


@router.get(
    "/{book_id}",
    response_model=BookResponse,
)
def get_book(
    book_id: int,
    db: Session = Depends(get_db),
):
    """Return one book, or 404 if it does not exist."""
    book = book_service.get_book(
        db=db,
        book_id=book_id,
    )

    if not book:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found",
        )

    return book


@router.delete(
    "/{book_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_book(
    book_id: int,
    db: Session = Depends(get_db),
):
    """Delete a book. 204 No Content on success, 404 if it does not exist."""
    deleted = book_service.delete_book(
        db=db,
        book_id=book_id,
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found",
        )


@router.patch(
    "/{book_id}",
    response_model=BookResponse,
)
def update_book(
    book_id: int,
    data: BookUpdate,
    db: Session = Depends(get_db),
):
    """Partially update a book. Only the fields present in the body are changed."""
    try:
        book = book_service.update_book(
            db=db,
            book_id=book_id,
            data=data,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    if not book:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found",
        )

    return book
