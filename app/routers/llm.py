"""Plain Gemini chat endpoints used by the simple chat page  ->  /llm/*

  POST /llm/chat          one complete answer (JSON)
  POST /llm/chat/stream   answer streamed as NDJSON (one JSON object per line)
"""
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import json

from fastapi.responses import StreamingResponse
from app.services.gemini import stream_text

from app.services.gemini import generate_text

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/llm", tags=["LLM"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10000)


class ChatResponse(BaseModel):
    response: str
    model: str


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Return one complete Gemini answer."""
    try:
        answer, model = await generate_text(
            request.message,
            system_instruction=(
                "You are a helpful AI assistant in a book management "
                "learning application. Give clear, accurate answers."
            ),
            max_output_tokens=500,
        )

        return ChatResponse(response=answer, model=model)

    except RuntimeError as exc:
        if "API key is not configured" in str(exc):
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        logger.exception("Gemini returned an unexpected result")
        raise HTTPException(
            status_code=502,
            detail="The AI provider returned an invalid response.",
        ) from exc

    except TimeoutError:
        logger.warning("Gemini request timed out")
        raise HTTPException(
            status_code=504,
            detail="Gemini took too long to respond. Please try again.",
        )

    except Exception as exc:
        from google.genai import errors

        if isinstance(exc, errors.ServerError) and exc.code in (503, 504):
            raise HTTPException(
                status_code=503,
                detail="Gemini is temporarily unavailable. Please try again shortly.",
            ) from exc

        logger.exception("Gemini request failed")
        raise HTTPException(
            status_code=502,
            detail="The AI provider request failed. Check server logs.",
        ) from exc


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    # An async generator: every `yield` is sent to the browser immediately instead of
    # waiting for the full answer.
    """Stream the answer. Each line is {"text": "..."}; the stream ends with {"done": true} (or
    {"error": ...}).
    """
    async def generate():
        try:
            async for text_chunk in stream_text(
                request.message,
                system_instruction=(
                    "You are a helpful AI assistant in a book "
                    "management learning application. "
                    "Give clear, accurate answers."
                ),
                max_output_tokens=500,
            ):
                # JSON Lines: one JSON object per text chunk.
                yield json.dumps(
                    {"text": text_chunk},
                    ensure_ascii=False,
                ) + "\n"

            yield json.dumps({"done": True}) + "\n"

        except Exception:
            logger.exception("Gemini streaming request failed")
            yield json.dumps(
                {"error": "The AI provider request failed."}
            ) + "\n"

    return StreamingResponse(
        generate(),
        # NDJSON = newline-delimited JSON. Easy for the frontend to parse line by line
        # (see frontend/app/hooks/useChatStream.js).
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache"},
    )
