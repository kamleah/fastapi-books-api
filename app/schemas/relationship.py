"""Small, reusable Author schemas that other schemas embed.

Schemas (Pydantic models) describe the JSON that goes in and out of the API
and validate it automatically. They are NOT database tables - those are the
models in app/models.
"""
from pydantic import BaseModel, ConfigDict


class AuthorSummary(BaseModel):
    """Minimal author info (id + name) embedded inside a book response."""
    id: int
    name: str

    # Lets Pydantic read values from an ORM object (`author.name`) instead of requiring a dict.
    model_config = ConfigDict(from_attributes=True)

class AuthorResponse(BaseModel):
    """Full author as returned by the API."""
    id: int
    name: str
    email: str | None = None

    model_config = ConfigDict(from_attributes=True)