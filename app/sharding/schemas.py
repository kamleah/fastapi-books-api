
"""Schemas for the sharded-books demo.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ShardedBookCreate(BaseModel):
    title: str = Field(
        min_length=2,
        max_length=255,
        description="Book title must contain 2–255 characters",
        examples=["FastAPI Basics"],
    )
    author: str = Field(
        min_length=2,
        max_length=255,
        description="Author name must contain 2–255 characters",
        examples=["Kamlesh Gupta"],
    )

    @field_validator("title", "author")
    @classmethod
    def validate_not_blank(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("This field cannot contain only spaces")

        return value


class ShardedBookResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    title: str
    author: str
    created_at: datetime
