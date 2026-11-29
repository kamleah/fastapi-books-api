"""Small helpers that call Gemini with a task-specific 'system instruction' (the standing
rules for the model).
"""
from app.services.gemini import generate_text


async def chat(message: str) -> tuple[str, str]:
    """Generate a conversational response using the existing Gemini client."""
    return await generate_text(
        message,
        system_instruction=(
            "You are a helpful AI assistant in a book management "
            "learning application. Give clear, accurate answers."
        ),
        max_output_tokens=500,
    )


async def summarize(text: str) -> tuple[str, str]:
    """Summarize the supplied text using the existing Gemini client."""
    return await generate_text(
        text,
        system_instruction=(
            "You are an expert summarization assistant. "
            "Summarize the supplied text accurately and concisely. "
            "Preserve the key facts and important conclusions. "
            "Do not invent information that is not in the text."
        ),
        max_output_tokens=500,
    )
