
import asyncio
import json
import os

from google import genai
from google.genai import types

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
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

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
                    response_mime_type="application/json",
                    response_schema=BookMetadataAnalysis,
                    max_output_tokens=500,
                    temperature=0,
                ),
            ),
            timeout=25,
        )

        if not result.text:
            raise RuntimeError("Gemini returned an empty structured response.")

        analysis = BookMetadataAnalysis.model_validate_json(result.text)
        return analysis, model

    finally:
        await client.aio.aclose()
