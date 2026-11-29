
"""Schemas for saved conversations and their message history.
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ConversationCreate(BaseModel):
    title: str = Field(
        default="New conversation",
        min_length=1,
        max_length=255,
    )
    agent_type: str = Field(
        default="book",
        min_length=1,
        max_length=50,
    )


class ConversationUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )
    is_archived: bool | None = None


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    title: str
    agent_type: str
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class ConversationListResponse(BaseModel):
    items: list[ConversationResponse]
    total: int
    page: int
    page_size: int
    total_pages: int



class ConversationMessageResponse(BaseModel):
    id: str
    role: str
    content: str


class ConversationMessagesResponse(BaseModel):
    conversation_id: UUID
    messages: list[ConversationMessageResponse]
    total: int
