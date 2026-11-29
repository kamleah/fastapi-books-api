
"""Turn text into an 'embedding' using Gemini.

An embedding is a long list of numbers (here 3072) that represents the MEANING
of a text. Texts with similar meaning get vectors that point in similar
directions, which is what makes semantic search possible.
"""
import os

from google import genai


EMBEDDING_MODEL = os.getenv(
    "GEMINI_EMBEDDING_MODEL",
    "gemini-embedding-001",
)

# Must match `VECTOR_DIMENSIONS` in semantic_search.py and the Elasticsearch mapping.
EMBEDDING_DIMENSIONS = 3072


async def generate_embedding(text: str) -> list[float]:
    """Return the embedding vector for `text`. Raises if the API key is missing or the vector
    has an unexpected size.
    """
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("Gemini API key is not configured.")

    client = genai.Client(api_key=api_key)

    try:
        result = await client.aio.models.embed_content(
            model=EMBEDDING_MODEL,
            contents=text,
            config={
                # Ask Gemini for exactly this vector size.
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
