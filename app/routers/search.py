"""HTTP endpoint for keyword search  ->  GET /api/v1/search?q=python

Searches the Elasticsearch `books` index (typo tolerant, ranked by relevance).
For search by MEANING see GET /genai/semantic-search in app/routers/genai.py.
"""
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
    # `q` is required (no default). Example: /api/v1/search?q=harry&page=1&size=10
    q: str = Query(min_length=1, max_length=200),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    # The DB dependency is retained for consistency and future filters.
    """Keyword search over title, author name, ISBN and author email. Returns 503 when
    Elasticsearch is down.
    """
    try:
        return search_books(query=q, page=page, size=size)
    # Elasticsearch is a separate service. If it is unreachable we answer 503 'Service
    # Unavailable' instead of crashing with 500.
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