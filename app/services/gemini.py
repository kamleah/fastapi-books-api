
"""Thin wrapper around the Google Gemini SDK (`google-genai`).

Two functions:
  * generate_text -> one complete answer
  * stream_text   -> an async generator that yields the answer in small pieces

Both read GEMINI_API_KEY from the environment and use the model returned by
`get_gemini_model_name()` (GEMINI_MODEL, or the project-wide default).
"""
import asyncio
import logging
import os
import time

from google import genai
from google.genai import types
from google.genai import errors
from fastapi import HTTPException

from app.core.config import get_gemini_model_name

logger = logging.getLogger(__name__)


async def generate_text(
    prompt: str,
    *,
    system_instruction: str,
    max_output_tokens: int = 500,
    timeout_seconds: int = 20,
) -> tuple[str, str]:
    """Send a prompt to Gemini and return `(answer, model_name)`. Times out and raises instead
    of hanging forever.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    model = get_gemini_model_name()

    if not api_key:
        raise RuntimeError("Gemini API key is not configured.")

    # We send exactly one attempt so failures show up immediately while learning.
    # Disable SDK retries for this diagnostic test.
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=1),
            timeout=timeout_seconds * 1000,
        ),
    )

    started = time.monotonic()

    try:
        logger.info("Starting Gemini request using model %s", model)

        # `wait_for` adds our own hard timeout on top of the HTTP timeout.
        result = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    max_output_tokens=max_output_tokens,
                ),
            ),
            timeout=timeout_seconds + 5,
        )

        answer = result.text
        if not answer:
            raise RuntimeError("Gemini returned an empty response.")

        logger.info(
            "Gemini request completed in %.2f seconds",
            time.monotonic() - started,
        )
        return answer, model

    except TimeoutError:
        logger.warning(
            "Gemini request timed out after %.2f seconds",
            time.monotonic() - started,
        )
        raise

    except errors.ServerError as exc:
        logger.error(
            "Gemini server error: code=%s message=%s",
            exc.code,
            str(exc),
        )
        raise

    finally:
        await client.aio.aclose()



async def stream_text(
    prompt: str,
    *,
    system_instruction: str,
    max_output_tokens: int = 500,
    timeout_seconds: int = 60,
):
    """Send a prompt to Gemini and `yield` each chunk of text as it arrives (used for the
    typing effect in chat).
    """
    api_key = os.getenv("GEMINI_API_KEY")
    model = get_gemini_model_name()

    if not api_key:
        raise RuntimeError("Gemini API key is not configured.")

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=1),
            timeout=timeout_seconds * 1000,
        ),
    )

    try:
        stream = await client.aio.models.generate_content_stream(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                max_output_tokens=max_output_tokens,
            ),
        )

        # Each `chunk` holds a few words; `yield` hands it to the caller right away.
        async for chunk in stream:
            if chunk.text:
                yield chunk.text

    finally:
        await client.aio.aclose()
