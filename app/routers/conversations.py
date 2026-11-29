"""Saved-conversation endpoints  ->  /api/v1/conversations

Powers the chat sidebar: create, list, rename/archive, delete a conversation
and load its messages. All endpoints require a JWT and only touch the
caller's own conversations.
"""
import logging
import math
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.conversation import (
    ConversationCreate,
    ConversationUpdate,
    ConversationResponse,
    ConversationListResponse,
    ConversationMessagesResponse,
)
from app.services import conversation as conversation_service
from app.services.conversation import ConversationNotFoundError
from app.user_sharding.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/conversations",
    tags=["Conversations"],
)


@router.post(
    "",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    payload: ConversationCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return conversation_service.create_conversation(
        db,
        user_id=current_user["id"],
        title=payload.title,
        agent_type=payload.agent_type,
    )


@router.get(
    "",
    response_model=ConversationListResponse,
)
def list_conversations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    include_archived: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    items, total = conversation_service.list_conversations(
        db,
        user_id=current_user["id"],
        page=page,
        page_size=page_size,
        include_archived=include_archived,
    )

    return ConversationListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )


@router.get(
    "/{conversation_id}",
    response_model=ConversationResponse,
)
def get_conversation(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return conversation_service.get_conversation(
            db,
            conversation_id=conversation_id,
            user_id=current_user["id"],
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{conversation_id}",
    response_model=ConversationResponse,
)
def update_conversation(
    conversation_id: UUID,
    payload: ConversationUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if payload.title is None and payload.is_archived is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one field must be provided.",
        )

    try:
        return conversation_service.update_conversation(
            db,
            conversation_id=conversation_id,
            user_id=current_user["id"],
            title=payload.title,
            is_archived=payload.is_archived,
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc



@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_conversation(
    conversation_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    checkpointer = getattr(
        request.app.state,
        "langgraph_checkpointer",
        None,
    )

    if checkpointer is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Conversation memory is currently unavailable.",
        )

    try:
        await conversation_service.delete_conversation(
            db,
            conversation_id=conversation_id,
            user_id=current_user["id"],
            checkpointer=checkpointer,
        )

    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        ) from exc

    except Exception as exc:
        logger.exception("Conversation deletion failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete conversation.",
        ) from exc


@router.get(
    "/{conversation_id}/messages",
    response_model=ConversationMessagesResponse,
)
async def get_conversation_messages(
    conversation_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    checkpointer = getattr(
        request.app.state,
        "langgraph_checkpointer",
        None,
    )

    if checkpointer is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Conversation memory is currently unavailable.",
        )

    try:
        return await conversation_service.get_conversation_messages(
            db,
            conversation_id=conversation_id,
            user_id=current_user["id"],
            checkpointer=checkpointer,
        )

    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        ) from exc

    except Exception as exc:
        logger.exception("Failed to retrieve conversation messages")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve conversation messages.",
        ) from exc