"""Demo endpoints for the shared database  ->  /api/shared/categories
"""
from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.shared_db.database import get_shared_db
from app.shared_db.models import SharedCategory
from app.shared_db.schemas import CategoryCreate, CategoryResponse

router = APIRouter(
    prefix="/api/shared/categories",
    tags=["Shared Database"],
)


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_category(
    payload: CategoryCreate,
    db: Session = Depends(get_shared_db),
):
    category = SharedCategory(
        name=payload.name,
        description=payload.description,
    )
    db.add(category)

    try:
        db.commit()
        db.refresh(category)
        return category
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A category with this name already exists",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Shared database is temporarily unavailable",
        ) from exc


@router.get("", response_model=list[CategoryResponse])
def list_categories(db: Session = Depends(get_shared_db)):
    statement = (
        select(SharedCategory)
        .where(SharedCategory.is_active.is_(True))
        .order_by(SharedCategory.name)
    )
    return db.scalars(statement).all()


@router.get("/{category_id}", response_model=CategoryResponse)
def get_category(
    category_id: int = Path(..., ge=1),
    db: Session = Depends(get_shared_db),
):
    category = db.get(SharedCategory, category_id)

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Category not found",
        )

    return category