
"""Business logic for saved conversations.

Ownership is enforced here: a conversation that belongs to someone else is
reported as 'not found' (ConversationNotFoundError) so its existence is not
leaked to other users.
"""
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.conversation import Conversation
from app.repositories import conversation as conversation_repository
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.checkpoint.base import BaseCheckpointSaver

from app.schemas.conversation import (
    ConversationMessageResponse,
    ConversationMessagesResponse,
)


class ConversationNotFoundError(Exception):
    """Raised when a conversation does not exist or isn't owned by the user."""


def create_conversation(
    db: Session,
    *,
    user_id: UUID,
    title: str = "New conversation",
    agent_type: str = "book",
) -> Conversation:
    """Create a new conversation row for this user."""
    try:
        conversation = conversation_repository.create_conversation(
            db,
            user_id=user_id,
            title=title,
            agent_type=agent_type,
        )
        db.commit()
        db.refresh(conversation)
        return conversation
    except Exception:
        db.rollback()
        raise


def get_conversation(
    db: Session,
    *,
    conversation_id: UUID,
    user_id: UUID,
) -> Conversation:
    """Return the user's conversation or raise ConversationNotFoundError."""
    conversation = conversation_repository.get_conversation_by_id(
        db,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    if conversation is None:
        raise ConversationNotFoundError("Conversation not found.")

    return conversation


def list_conversations(
    db: Session,
    *,
    user_id: UUID,
    page: int = 1,
    page_size: int = 20,
    include_archived: bool = False,
) -> tuple[list[Conversation], int]:
    """One page of the user's conversations, newest activity first (archived ones hidden by default)."""
    conversations = conversation_repository.get_conversations(
        db,
        user_id=user_id,
        page=page,
        page_size=page_size,
        include_archived=include_archived,
    )

    total = conversation_repository.count_conversations(
        db,
        user_id=user_id,
        include_archived=include_archived,
    )

    return conversations, total


def update_conversation(
    db: Session,
    *,
    conversation_id: UUID,
    user_id: UUID,
    title: str | None = None,
    is_archived: bool | None = None,
) -> Conversation:
    """Rename or archive/unarchive a conversation."""
    conversation = get_conversation(
        db,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    try:
        conversation = conversation_repository.update_conversation(
            db,
            conversation,
            title=title,
            is_archived=is_archived,
        )
        db.commit()
        db.refresh(conversation)
        return conversation
    except Exception:
        db.rollback()
        raise



async def delete_conversation(
    db: Session,
    *,
    conversation_id: UUID,
    user_id: UUID,
    checkpointer,
) -> None:
    # Verify ownership before touching checkpoint data.
    """Delete the conversation row AND its LangGraph memory (checkpoints) for that thread."""
    conversation = get_conversation(
        db,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    # Construct the same thread ID used by the Book Agent.
    thread_id = (
        f"user:{user_id}:"
        f"conversation:{conversation.id}"
    )

    try:
        # Remove LangGraph checkpoints and associated writes.
        await checkpointer.adelete_thread(thread_id)

        # Remove application-level conversation metadata.
        conversation_repository.delete_conversation(
            db,
            conversation,
        )

        db.commit()

    except Exception:
        db.rollback()
        raise



def touch_conversation(
    db: Session,
    *,
    conversation_id: UUID,
    user_id: UUID,
) -> Conversation:
    """Bump `updated_at` so the conversation moves to the top of the list."""
    conversation = get_conversation(
        db,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    try:
        conversation = conversation_repository.touch_conversation(
            db,
            conversation,
        )
        db.commit()
        db.refresh(conversation)
        return conversation
    except Exception:
        db.rollback()
        raise



async def get_conversation_messages(
    db: Session,
    *,
    conversation_id: UUID,
    user_id: UUID,
    checkpointer: BaseCheckpointSaver,
) -> ConversationMessagesResponse:
    # Validate conversation ownership.
    """Rebuild the visible chat history (human + AI messages) from the LangGraph checkpoint."""
    conversation = get_conversation(
        db,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    # Construct the same thread ID used by the Book Agent.
    thread_id = (
        f"user:{user_id}:"
        f"conversation:{conversation.id}"
    )

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    # Retrieve only the latest checkpoint.
    checkpoint = await checkpointer.aget_tuple(config)

    if checkpoint is None:
        return ConversationMessagesResponse(
            conversation_id=conversation.id,
            messages=[],
            total=0,
        )

    channel_values = checkpoint.checkpoint.get(
        "channel_values", {}
    )

    raw_messages = channel_values.get("messages", [])

    messages = []

    for message in raw_messages:
        # Include user messages.
        if isinstance(message, HumanMessage):
            role = "user"

        # Include completed assistant responses.
        elif isinstance(message, AIMessage):
            if message.tool_calls:
                continue

            role = "assistant"

        # Exclude tool messages and unsupported message types.
        else:
            continue

        # Convert text and supported content blocks into plain text.
        content = message.content

        if isinstance(content, str):
            text_content = content.strip()

        elif isinstance(content, list):
            text_parts = []

            for block in content:
                if isinstance(block, str):
                    text_parts.append(block)

                elif isinstance(block, dict):
                    if (
                        block.get("type") == "text"
                        and isinstance(block.get("text"), str)
                    ):
                        text_parts.append(block["text"])

            text_content = "\n".join(text_parts).strip()

        else:
            continue

        if not text_content:
            continue

        messages.append(
            ConversationMessageResponse(
                id=message.id or str(len(messages) + 1),
                role=role,
                content=text_content,
            )
        )

    return ConversationMessagesResponse(
        conversation_id=conversation.id,
        messages=messages,
        total=len(messages),
    )
