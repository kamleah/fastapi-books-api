
import asyncio
import logging
import os
import time

from google import genai
from google.genai import types
from google.genai import errors
from fastapi import HTTPException

logger = logging.getLogger(__name__)


async def generate_text(
    prompt: str,
    *,
    system_instruction: str,
    max_output_tokens: int = 500,
    timeout_seconds: int = 20,
) -> tuple[str, str]:
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    if not api_key:
        raise RuntimeError("Gemini API key is not configured.")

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
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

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

        async for chunk in stream:
            if chunk.text:
                yield chunk.text

    finally:
        await client.aio.aclose()
