
"""Book overview prompt. The model only receives metadata, so the rules forbid inventing a plot.
"""
from app.services.gemini import generate_text

BOOK_SUMMARY_SYSTEM_INSTRUCTION = """
You are an assistant in a book management application.

You will receive metadata about a book, not the book's full text.

Rules:
- Use only the metadata supplied.
- Do not invent a plot, characters, themes, or facts about the book.
- If only a title, ISBN, price, and author name are provided,
  explain that the available metadata is insufficient for a reliable
  content summary.
- You may provide a short overview of the available metadata.
- Clearly distinguish known information from missing information.
- Keep the response concise and useful.
"""


async def summarize_book(metadata: dict) -> tuple[str, str]:
    """Ask Gemini for a short overview of one book using only the metadata dict. Returns
    `(text, model_name)`.
    """
    prompt = (
        "Provide a concise overview of this book using only the "
        "metadata below. Do not infer the book's contents from its title.\n\n"
        f"Book metadata: {metadata}"
    )

    response, model = await generate_text(
        prompt=prompt,
        system_instruction=BOOK_SUMMARY_SYSTEM_INSTRUCTION,
        max_output_tokens=300,
    )

    return response, model
