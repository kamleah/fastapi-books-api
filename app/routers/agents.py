
"""Book Agent chat endpoints  ->  /api/v1/agents/book/*

  POST /api/v1/agents/book/chat          full answer as JSON
  POST /api/v1/agents/book/chat/stream   answer streamed with Server-Sent Events (SSE)

Both require a JWT (`Authorization: Bearer <token>`) obtained from
POST /api/users/login. Each request belongs to a saved Conversation row; the
AI's actual memory of the chat lives in the LangGraph checkpointer.

SSE events sent by the stream endpoint:
  conversation -> {"conversation_id": ...}   first, so the UI knows the id
  token        -> {"content": "..."}         many times, one per text chunk
  done         -> {"success": true, ...}     when finished
  error        -> {"success": false, ...}    if something failed
"""
from uuid import uuid4

import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from sqlalchemy.orm import Session

from app.agents.book.agent import run_book_agent
from app.core.database import get_db
from app.schemas.agent import (
    BookAgentChatRequest,
    BookAgentChatResponse,
)
from app.services import conversation as conversation_service
from app.services.conversation import ConversationNotFoundError
from app.user_sharding.auth import (
    get_current_user,
    oauth2_scheme,
)
import json
from fastapi.responses import StreamingResponse

from app.agents.book.agent import (
    run_book_agent,
    stream_book_agent,
)

import asyncio

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/agents",
    tags=["AI Agents"],
)


@router.post(
    "/book/chat",
    response_model=BookAgentChatResponse,
)
async def book_agent_chat(
    payload: BookAgentChatRequest,
    request: Request,
    db: Session = Depends(get_db),
    # Authentication: decodes the JWT and gives us the user's id and email, or returns 401.
    current_user: dict = Depends(get_current_user),
    access_token: str = Depends(oauth2_scheme),
):
    """
    Chat with the read-only Book Agent.

    Each authenticated user has isolated conversations.
    Conversation metadata is stored in PostgreSQL.
    LangGraph checkpoints store conversation execution history.
    The original JWT is forwarded to the MCP client.
    """

    user_id = current_user["id"]

    # Check LangGraph checkpointer availability first.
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
        # Create a metadata record for a new conversation.
        if payload.conversation_id is None:
            title = payload.message.strip()[:255] or "New conversation"

            conversation = conversation_service.create_conversation(
                db,
                user_id=user_id,
                title=title,
                agent_type="book",
            )

        else:
            # Validate ownership of an existing conversation.
            conversation = conversation_service.get_conversation(
                db,
                conversation_id=payload.conversation_id,
                user_id=user_id,
            )

            # Archived conversations cannot receive new messages.
            if conversation.is_archived:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This conversation is archived.",
                )

            # Update last activity timestamp.
            conversation = conversation_service.touch_conversation(
                db,
                conversation_id=conversation.id,
                user_id=user_id,
            )

        conversation_id = conversation.id

        # Never trust a client-provided thread ID.
        thread_id = (
            f"user:{user_id}:"
            f"conversation:{conversation_id}"
        )

        answer = await run_book_agent(
            message=payload.message,
            access_token=access_token,
            checkpointer=checkpointer,
            thread_id=thread_id,
        )

        return BookAgentChatResponse(
            conversation_id=conversation_id,
            message=payload.message,
            response=answer,
            success=True,
        )

    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except HTTPException:
        raise

    except Exception as exc:
        logger.exception("Book Agent request failed")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The Book Agent could not process your request.",
        ) from exc


@router.post("/book/chat/stream")
async def book_agent_chat_stream(
    payload: BookAgentChatRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    access_token: str = Depends(oauth2_scheme),
):
    """
    Stream Book Agent responses using Server-Sent Events.

    Uses the same authentication, conversation ownership,
    thread ID, and PostgreSQL checkpointer as normal chat.
    """

    user_id = current_user["id"]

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
        if payload.conversation_id is None:
            title = payload.message.strip()[:255] or "New conversation"

            conversation = conversation_service.create_conversation(
                db,
                user_id=user_id,
                title=title,
                agent_type="book",
            )

        else:
            conversation = conversation_service.get_conversation(
                db,
                conversation_id=payload.conversation_id,
                user_id=user_id,
            )

            if conversation.is_archived:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This conversation is archived.",
                )

            conversation = conversation_service.touch_conversation(
                db,
                conversation_id=conversation.id,
                user_id=user_id,
            )

        conversation_id = conversation.id

        thread_id = (
            f"user:{user_id}:"
            f"conversation:{conversation_id}"
        )

    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    # A generator that produces the SSE text. StreamingResponse sends each `yield` to
    # the browser immediately.
    async def event_generator():
        # SSE wire format: an `event:` line, a `data:` line, then a blank line.
        def format_event(event: str, data: dict) -> str:
            return (
                f"event: {event}\n"
                f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
            )

        agent_stream = None

        try:
            yield format_event(
                "conversation",
                {"conversation_id": str(conversation_id)},
            )

            agent_stream = stream_book_agent(
                message=payload.message,
                access_token=access_token,
                checkpointer=checkpointer,
                thread_id=thread_id,
            )

            async for text in agent_stream:
                yield format_event(
                    "token",
                    {"content": text},
                )

            yield format_event(
                "done",
                {
                    "success": True,
                    "conversation_id": str(conversation_id),
                },
            )

        except asyncio.CancelledError:
            logger.info(
                "SSE client disconnected: conversation_id=%s",
                conversation_id,
            )
            raise

        except Exception:
            logger.exception(
                "Book Agent streaming request failed: conversation_id=%s",
                conversation_id,
            )

            yield format_event(
                "error",
                {
                    "success": False,
                    "message": (
                        "The Book Agent could not process your request."
                    ),
                },
            )

        finally:
            if agent_stream is not None:
                await agent_stream.aclose()

            logger.debug(
                "SSE generator closed: conversation_id=%s",
                conversation_id,
            )
    # Without returning the StreamingResponse nothing would be sent to the client.
    # This return is essential!
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )