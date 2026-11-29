from pydantic import BaseModel, ConfigDict, Field

from app.schemas.relationship import AuthorResponse


class PaginatedAuthorsResponse(BaseModel):
    items: list[AuthorResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class AuthorUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )
    email: str | None = Field(
        default=None,
        max_length=255,
    )