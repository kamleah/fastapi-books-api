from app.services.genai.chat import chat
from app.services.genai.semantic_search import semantic_search_books


async def answer_book_question(question: str) -> dict:
    # 1. Retrieve relevant books from Elasticsearch.
    retrieved = await semantic_search_books(
        query=question,
        size=5,
    )

    books = retrieved["results"]
    RELEVANCE_THRESHOLD = 0.80

    books = [
        book
        for book in books
        if book["score"] >= RELEVANCE_THRESHOLD
    ]

    if not books:
        return {
            "question": question,
            "answer": "I couldn't find relevant books in the catalogue.",
            "model": None,
            "sources": [],
        }

    # 2. Build context from the retrieved book metadata.
    context_parts = []

    for book in books:
        context_parts.append(
            f"Book ID: {book['book_id']}\n"
            f"Title: {book['title']}\n"
            f"Author: {book.get('author_name') or 'Unknown author'}\n"
            f"ISBN: {book['isbn']}\n"
            f"Description: "
            f"{book.get('description') or 'No description available'}"
        )

    context = "\n\n".join(context_parts)

    # 3. Ask Gemini to answer using the retrieved context.
    prompt = f"""
You are an assistant for a books catalogue.

Answer the user's question using only the catalogue context below.

Important rules:
- The context contains book metadata and short descriptions,
  not the full text of the books.
- Do not invent book plots, facts, or descriptions.
- Do not treat missing descriptions as evidence about a book.
- If the available information is insufficient, say so.
- Identify books by their actual titles and authors.
- Keep the answer clear and concise.

CATALOGUE CONTEXT:
{context}

USER QUESTION:
{question}

Provide an answer supported by the available catalogue context.
"""

    answer, model = await chat(prompt)

    # 4. Return the answer and source books.
    return {
        "question": question,
        "answer": answer,
        "model": model,
        "sources": [
            {
                "book_id": book["book_id"],
                "title": book["title"],
                "author_name": book.get("author_name"),
                "score": book["score"],
            }
            for book in books
        ],
    }