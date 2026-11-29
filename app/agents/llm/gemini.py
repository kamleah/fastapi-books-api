
"""Gemini chat model for LangChain / LangGraph.

`get_cached_gemini_model()` is what the Book Agent uses. It is cached so the
model object is built once per process instead of once per request.
"""
import os
from functools import lru_cache

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import get_gemini_model_name


def get_gemini_model() -> ChatGoogleGenerativeAI:
    """
    Return a reusable LangChain Gemini chat model.

    Uses the existing GEMINI_API_KEY and GEMINI_MODEL
    environment variables from the FastAPI application.
    """

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    model_name = get_gemini_model_name()

    return ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=api_key,
        # Low temperature = focused, consistent answers (0 = fully deterministic,
        # higher = more creative).
        temperature=0.2,
        max_output_tokens=500,
    )


# `lru_cache` remembers the return value, so the model is created only once.
@lru_cache(maxsize=1)
def get_cached_gemini_model() -> ChatGoogleGenerativeAI:
    """
    Cache the model instance to reuse it across agent requests.
    """
    return get_gemini_model()


async def generate_response(
    prompt: str,
    *,
    system_instruction: str = (
        "You are a helpful AI assistant "
        "for a book management application."
    ),
) -> str:
    """
    Generate a response asynchronously using LangChain and Gemini.
    Supports both string and structured content-block responses.
    """

    if not prompt or not prompt.strip():
        raise ValueError("Prompt cannot be empty.")

    model = get_cached_gemini_model()

    messages = [
        SystemMessage(content=system_instruction),
        HumanMessage(content=prompt),
    ]

    response = await model.ainvoke(messages)

    content = response.content

    # Handle a normal string response.
    if isinstance(content, str):
        answer = content.strip()

    # Handle LangChain structured content blocks.
    elif isinstance(content, list):
        answer = "\n".join(
            block["text"]
            for block in content
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        ).strip()

    else:
        answer = ""

    if not answer:
        raise RuntimeError(
            "Gemini returned an empty or unsupported response."
        )

    return answer
