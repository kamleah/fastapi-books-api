from fastapi import APIRouter, Depends, HTTPException, Query
from elasticsearch import ApiError, ConnectionError as ESConnectionError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.search import search_books


router = APIRouter(
    prefix="/api/v1/search",
    tags=["Search"],
)


@router.get("")
def search(
    q: str = Query(min_length=1, max_length=200),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    # The DB dependency is retained for consistency and future filters.
    try:
        return search_books(query=q, page=page, size=size)
    except ESConnectionError as exc:
        raise HTTPException(
            status_code=503,
            detail="Search service is unavailable.",
        ) from exc
    except ApiError as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to complete search.",
        ) from exc