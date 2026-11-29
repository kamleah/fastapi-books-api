from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.relationship import AuthorSummary

class BookBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="Book Title")
    isbn: str = Field(..., min_length=10, max_length=20, description="Book ISBN")
    price: Decimal = Field(
        ..., gt=0, max_digits=10, decimal_places=2, description="Book Price"
    )
    author_id: int = Field(..., gt=0, description="Author ID")
    description: str | None = None


class BookCreate(BookBase):
    pass



class BookUpdate(BaseModel):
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
    id: int

    model_config = ConfigDict(from_attributes=True)


class BookWithAuthorResponse(BookResponse):
    author: AuthorSummary


class PaginatedBooksResponse(BaseModel):
    items: list[BookResponse]
    total: int
    page: int
    page_size: int
    total_pages: int