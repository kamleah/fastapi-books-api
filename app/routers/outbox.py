import hmac
import os
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.outbox_event import OutboxEvent


router = APIRouter(
    prefix="/api/v1/admin/outbox",
    tags=["Admin - Outbox"],
)


def verify_admin_api_key(
    x_admin_api_key: str | None = Header(
        default=None,
        alias="X-Admin-API-Key",
    ),
) -> None:
    configured_key = os.getenv("ADMIN_API_KEY")

    # Fail closed if the secret hasn't been configured.
    if not configured_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin API authentication is not configured.",
        )

    if (
        not x_admin_api_key
        or not hmac.compare_digest(x_admin_api_key, configured_key)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing admin API key.",
            headers={"WWW-Authenticate": "ApiKey"},
        )


class DeadLetterResponse(BaseModel):
    id: int
    event_type: str
    aggregate_id: int
    payload: dict[str, Any]
    attempts: int
    last_error: str | None
    created_at: datetime
    dead_lettered_at: datetime | None


class RetryResponse(BaseModel):
    id: int
    event_type: str
    status: str
    message: str


@router.get(
    "/dead-letters",
    response_model=list[DeadLetterResponse],
    dependencies=[Depends(verify_admin_api_key)],
)
def list_dead_letters(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    statement = (
        select(OutboxEvent)
        .where(OutboxEvent.dead_lettered_at.is_not(None))
        .order_by(desc(OutboxEvent.dead_lettered_at))
        .offset(offset)
        .limit(limit)
    )

    return db.scalars(statement).all()


@router.post(
    "/{event_id}/retry",
    response_model=RetryResponse,
    dependencies=[Depends(verify_admin_api_key)],
)
def retry_dead_letter(
    event_id: int,
    db: Session = Depends(get_db),
):
    event = db.get(OutboxEvent, event_id)

    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Outbox event not found.",
        )

    if event.dead_lettered_at is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This event is not in the dead-letter state.",
        )

    event.dead_lettered_at = None
    event.attempts = 0
    event.last_error = None
    event.next_retry_at = None
    event.processed_at = None

    db.commit()

    return RetryResponse(
        id=event.id,
        event_type=event.event_type,
        status="queued",
        message="Event requeued for processing.",
    )


@router.get(
    "/dead-letters/{event_id}",
    response_model=DeadLetterResponse,
    dependencies=[Depends(verify_admin_api_key)],
)
def get_dead_letter(
    event_id: int,
    db: Session = Depends(get_db),
):
    event = db.get(OutboxEvent, event_id)

    if event is None or event.dead_lettered_at is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dead-letter event not found.",
        )

    return event
