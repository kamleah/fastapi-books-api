
"""Structured output: make Gemini answer with JSON that matches a Pydantic schema.

Instead of free text we pass `response_schema=BookMetadataAnalysis`, so the
reply is guaranteed to have the fields our code expects.
"""
import asyncio
import json
import os

from google import genai
from google.genai import types

from app.core.config import get_gemini_model_name
from app.schemas.genai_structured import BookMetadataAnalysis


SYSTEM_INSTRUCTION = """
Analyze only the supplied book metadata.

Never invent plot details, characters, themes, or facts about a book.
The actual book text is not provided.
Set content_available to false.
Set can_summarize_content to false.
Explain what information is missing for a reliable content summary.
Return data matching the required JSON schema.
"""


async def analyze_book_metadata(
    metadata: dict,
) -> tuple[BookMetadataAnalysis, str]:
    """Return `(BookMetadataAnalysis, model_name)` for one book's metadata."""
    api_key = os.getenv("GEMINI_API_KEY")
    model = get_gemini_model_name()

    if not api_key:
        raise RuntimeError("Gemini API key is not configured.")

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=20_000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )

    try:
        result = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=model,
                contents=json.dumps(metadata),
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    # Ask for JSON instead of prose.
                    response_mime_type="application/json",
                    response_schema=BookMetadataAnalysis,
                    max_output_tokens=500,
                    # Temperature 0 = the most deterministic, least 'creative' output
                    # (good for structured data).
                    temperature=0,
                ),
            ),
            timeout=25,
        )

        if not result.text:
            raise RuntimeError("Gemini returned an empty structured response.")

        # Parse and validate the JSON. If the model broke the schema this raises.
        analysis = BookMetadataAnalysis.model_validate_json(result.text)
        return analysis, model

    finally:
        await client.aio.aclose()
