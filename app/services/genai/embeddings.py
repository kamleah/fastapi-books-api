
import os

from google import genai


EMBEDDING_MODEL = os.getenv(
    "GEMINI_EMBEDDING_MODEL",
    "gemini-embedding-001",
)

EMBEDDING_DIMENSIONS = 3072


async def generate_embedding(text: str) -> list[float]:
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("Gemini API key is not configured.")

    client = genai.Client(api_key=api_key)

    try:
        result = await client.aio.models.embed_content(
            model=EMBEDDING_MODEL,
            contents=text,
            config={
                "output_dimensionality": EMBEDDING_DIMENSIONS,
            },
        )

        if not result.embeddings or not result.embeddings[0].values:
            raise RuntimeError("Gemini returned an empty embedding.")

        vector = result.embeddings[0].values

        if len(vector) != EMBEDDING_DIMENSIONS:
            raise RuntimeError(
                f"Expected {EMBEDDING_DIMENSIONS} dimensions, "
                f"received {len(vector)}."
            )

        return list(vector)

    finally:
        await client.aio.aclose()
