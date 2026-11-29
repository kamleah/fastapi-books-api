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
    name: str = Field(min_length=1, max_length=255)
    email: EmailStr | None = None


class AuthorUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None


class AuthorResponse(BaseModel):
    id: int
    name: str
    email: str | None = None

    model_config = ConfigDict(from_attributes=True)


@router.post("", response_model=AuthorResponse, status_code=201)
def create_author(payload: AuthorCreate, db: Session = Depends(get_db)):
    if payload.email and db.query(Author).filter(
        Author.email == str(payload.email)
    ).first():
        raise HTTPException(status_code=409, detail="Author email already exists")

    author = Author(name=payload.name.strip(), email=str(payload.email) if payload.email else None)
    db.add(author)
    db.commit()
    db.refresh(author)
    return author


# @router.get("", response_model=list[AuthorResponse])
# def list_authors(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
#     limit = max(1, min(limit, 500))
#     return db.query(Author).offset(max(skip, 0)).limit(limit).all()

@router.get(
    "",
    response_model=PaginatedAuthorsResponse,
)
def get_authors(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return author_service.get_authors(
        db=db,
        page=page,
        page_size=page_size,
    )


@router.get("/{author_id}", response_model=AuthorResponse)
def get_author(author_id: int, db: Session = Depends(get_db)):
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
    author = db.get(Author, author_id)
    if author is None:
        raise HTTPException(status_code=404, detail="Author not found")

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
    author = db.get(Author, author_id)
    if author is None:
        raise HTTPException(status_code=404, detail="Author not found")

    if getattr(author, "books", []):
        raise HTTPException(
            status_code=409,
            detail="Cannot delete an author who has books",
        )

    db.delete(author)
    db.commit()
    return None
