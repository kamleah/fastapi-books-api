"""Pydantic schemas for author lists and partial updates.
"""
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.relationship import AuthorResponse


class PaginatedAuthorsResponse(BaseModel):
    """Envelope for a page of authors: the items plus paging info the UI needs to draw page buttons."""
    items: list[AuthorResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class AuthorUpdate(BaseModel):
    """Body of a partial update. Every field is optional; only the fields the client sends are changed."""
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )
    email: str | None = Field(
        default=None,
        max_length=255,
    )