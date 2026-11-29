"""HTTP endpoints for authors  ->  /api/v1/authors

NOTE for learners: unlike books.py, most handlers here talk to the database
directly instead of going through app/services/author.py (the service layer is
used by the paginated list endpoint and by the MCP tools). Both styles work;
for new features prefer router -> service -> repository.
"""
from app.schemas.author import PaginatedAuthorsResponse
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy.orm import Session
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.services import author as author_service
from app.core.database import get_db
from app.models import Author

router = APIRouter(prefix="/api/v1/authors", tags=["Authors"])


class AuthorCreate(BaseModel):
    """Request body for creating an author. `EmailStr` validates the email format."""
    name: str = Field(min_length=1, max_length=255)
    email: EmailStr | None = None


class AuthorUpdate(BaseModel):
    """Request body for a partial update (all fields optional)."""
    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None


class AuthorResponse(BaseModel):
    """An author as returned by the API."""
    id: int
    name: str
    email: str | None = None

    model_config = ConfigDict(from_attributes=True)


@router.post("", response_model=AuthorResponse, status_code=201)
def create_author(payload: AuthorCreate, db: Session = Depends(get_db)):
    """Create an author. Returns 409 if the email is already used."""
    if payload.email and db.query(Author).filter(
        Author.email == str(payload.email)
    ).first():
        raise HTTPException(status_code=409, detail="Author email already exists")

    author = Author(name=payload.name.strip(), email=str(payload.email) if payload.email else None)
    db.add(author)
    db.commit()
    db.refresh(author)
    return author


# Old non-paginated version, kept for reference. Replaced by the paginated endpoint below.
# @router.get("", response_model=list[AuthorResponse])
# def list_authors(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
#     limit = max(1, min(limit, 500))
#     return db.query(Author).offset(max(skip, 0)).limit(limit).all()

@router.get(
    "",
    # `response_model` filters and documents the response shape.
    response_model=PaginatedAuthorsResponse,
)
def get_authors(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """List authors, one page at a time (`page`, `page_size`)."""
    return author_service.get_authors(
        db=db,
        page=page,
        page_size=page_size,
    )


@router.get("/{author_id}", response_model=AuthorResponse)
# `author_id` comes from the URL path (/authors/7). `db.get(Model, pk)` loads one row by primary key.
def get_author(author_id: int, db: Session = Depends(get_db)):
    """Return one author, or 404."""
    author = db.get(Author, author_id)
    if author is None:
        raise HTTPException(status_code=404, detail="Author not found")
    return author


@router.patch("/{author_id}", response_model=AuthorResponse)
def update_author(
    author_id: int,
    payload: AuthorUpdate,
    db: Session = Depends(get_db),
):
    """Partially update an author's name and/or email."""
    author = db.get(Author, author_id)
    if author is None:
        raise HTTPException(status_code=404, detail="Author not found")

    # Only the fields the client really sent - this is what makes PATCH 'partial'.
    changes = payload.model_dump(exclude_unset=True)

    if "name" in changes:
        if changes["name"] is None:
            raise HTTPException(status_code=422, detail="Name cannot be null")
        author.name = changes["name"].strip()

    if "email" in changes:
        author.email = str(changes["email"]) if changes["email"] else None

    db.commit()
    db.refresh(author)
    return author


@router.delete("/{author_id}", status_code=204)
def delete_author(author_id: int, db: Session = Depends(get_db)):
    """Delete an author. Returns 409 if they still have books, 404 if the id is unknown."""
    author = db.get(Author, author_id)
    if author is None:
        raise HTTPException(status_code=404, detail="Author not found")

    # Business rule: an author who still owns books cannot be deleted.
    if getattr(author, "books", []):
        raise HTTPException(
            status_code=409,
            detail="Cannot delete an author who has books",
        )

    db.delete(author)
    db.commit()
    return None
