
"""Database access for conversations (SQL only, no business rules). Every function filters
by `user_id`.
"""
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation


def create_conversation(
    db: Session,
    *,
    user_id: UUID,
    title: str = "New conversation",
    agent_type: str = "book",
) -> Conversation:
    conversation = Conversation(
        user_id=user_id,
        title=title,
        agent_type=agent_type,
    )

    db.add(conversation)
    db.flush()

    return conversation


def get_conversation_by_id(
    db: Session,
    *,
    conversation_id: UUID,
    user_id: UUID,
) -> Conversation | None:
    stmt = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.user_id == user_id,
    )

    return db.scalar(stmt)


def get_conversations(
    db: Session,
    *,
    user_id: UUID,
    page: int = 1,
    page_size: int = 20,
    include_archived: bool = False,
) -> list[Conversation]:
    stmt = select(Conversation).where(
        Conversation.user_id == user_id
    )

    if not include_archived:
        stmt = stmt.where(Conversation.is_archived.is_(False))

    stmt = (
        stmt.order_by(
            Conversation.updated_at.desc(),
            Conversation.id.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    return list(db.scalars(stmt).all())


def count_conversations(
    db: Session,
    *,
    user_id: UUID,
    include_archived: bool = False,
) -> int:
    stmt = select(func.count()).select_from(Conversation).where(
        Conversation.user_id == user_id
    )

    if not include_archived:
        stmt = stmt.where(Conversation.is_archived.is_(False))

    return db.scalar(stmt) or 0


def update_conversation(
    db: Session,
    conversation: Conversation,
    *,
    title: str | None = None,
    is_archived: bool | None = None,
) -> Conversation:
    if title is not None:
        conversation.title = title

    if is_archived is not None:
        conversation.is_archived = is_archived

    db.flush()
    return conversation


def delete_conversation(
    db: Session,
    conversation: Conversation,
) -> None:
    db.delete(conversation)
    db.flush()



def touch_conversation(
    db: Session,
    conversation: Conversation,
) -> Conversation:
    """Update the last activity timestamp for a conversation."""
    conversation.updated_at = func.now()
    db.flush()
    return conversation

