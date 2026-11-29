"""Pydantic schemas for books.

Naming convention used across the project:
  XCreate   -> request body when creating X
  XUpdate   -> request body for a partial update (all fields optional)
  XResponse -> what the API sends back
"""
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.relationship import AuthorSummary

class BookBase(BaseModel):
    """Fields shared by create and response. `Field(...)` adds validation rules (length, > 0, ...)."""
    title: str = Field(..., min_length=1, max_length=200, description="Book Title")
    isbn: str = Field(..., min_length=10, max_length=20, description="Book ISBN")
    # gt=0 -> must be greater than zero. max_digits/decimal_places mirror the database column.
    price: Decimal = Field(
        ..., gt=0, max_digits=10, decimal_places=2, description="Book Price"
    )
    author_id: int = Field(..., gt=0, description="Author ID")
    description: str | None = None


class BookCreate(BookBase):
    """Body of POST /api/v1/books. Same fields as BookBase."""
    pass



class BookUpdate(BaseModel):
    """Body of PATCH /api/v1/books/{id}. Everything optional; `None` means 'not provided'."""
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="Book Title",
    )
    isbn: str | None = Field(
        default=None,
        min_length=10,
        max_length=20,
        description="Book ISBN",
    )
    price: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=10,
        decimal_places=2,
        description="Book Price",
    )
    author_id: int | None = Field(
        default=None,
        gt=0,
        description="Author ID",
    )
    description: str | None = None



class BookResponse(BookBase):
    """A book as returned by the API (BookBase + the generated id)."""
    id: int

    model_config = ConfigDict(from_attributes=True)


class BookWithAuthorResponse(BookResponse):
    """A book with its author's id and name embedded."""
    author: AuthorSummary


class PaginatedBooksResponse(BaseModel):
    """One page of books plus total / page / page_size / total_pages."""
    items: list[BookResponse]
    total: int
    page: int
    page_size: int
    total_pages: int