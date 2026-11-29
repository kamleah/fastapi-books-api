import logging

from fastapi import APIRouter, HTTPException, status

from app.schemas.genai import (
    GenAIChatRequest,
    GenAIChatResponse,
    GenAISummarizeRequest,
    GenAISummarizeResponse,
)
from app.services.genai.chat import chat, summarize
from google.genai import errors
from fastapi import HTTPException, status

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.book import Book
from app.services.genai.book_summary import summarize_book
from app.services.genai.structured import analyze_book_metadata
from app.schemas.genai_structured import StructuredBookAnalysisResponse
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from fastapi import APIRouter, HTTPException, Query, status
from app.schemas.genai import GenAIRAGRequest
from app.services.genai.rag import answer_book_question

from app.models.book import Book
from app.services.genai.semantic_search import (
    index_book_semantically,
    semantic_search_books,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/genai",
    tags=["GenAI"],
)


@router.post(
    "/chat",
    response_model=GenAIChatResponse,
)
async def genai_chat(
    request: GenAIChatRequest,
) -> GenAIChatResponse:
    try:
        response, model = await chat(request.message)

        return GenAIChatResponse(
            response=response,
            model=model,
        )

    except TimeoutError as exc:
        logger.warning("GenAI request timed out")
        raise HTTPException(
            status_code=504,
            detail="The AI request timed out. Please try again.",
        ) from exc

    except errors.ServerError as exc:
        if exc.code == 504:
            raise HTTPException(
                status_code=504,
                detail="Gemini exceeded its processing deadline. Please try again.",
            ) from exc

        if exc.code == 503:
            raise HTTPException(
                status_code=503,
                detail="Gemini is temporarily unavailable. Please try again shortly.",
            ) from exc

        logger.exception("GenAI provider server error")
        raise HTTPException(
            status_code=502,
            detail="The AI provider returned a server error.",
        ) from exc

    except Exception as exc:
        logger.exception("GenAI request failed")
        raise HTTPException(
            status_code=502,
            detail="The AI provider request failed.",
        ) from exc


@router.post(
    "/summarize",
    response_model=GenAISummarizeResponse,
)
async def genai_summarize(
    request: GenAISummarizeRequest,
) -> GenAISummarizeResponse:
    try:
        summary, model = await summarize(request.text)

        return GenAISummarizeResponse(
            summary=summary,
            model=model,
        )

    except TimeoutError as exc:
        logger.warning("GenAI request timed out")
        raise HTTPException(
            status_code=504,
            detail="The AI request timed out. Please try again.",
        ) from exc

    except errors.ServerError as exc:
        if exc.code == 504:
            raise HTTPException(
                status_code=504,
                detail="Gemini exceeded its processing deadline. Please try again.",
            ) from exc

        if exc.code == 503:
            raise HTTPException(
                status_code=503,
                detail="Gemini is temporarily unavailable. Please try again shortly.",
            ) from exc

        logger.exception("GenAI provider server error")
        raise HTTPException(
            status_code=502,
            detail="The AI provider returned a server error.",
        ) from exc

    except Exception as exc:
        logger.exception("GenAI request failed")
        raise HTTPException(
            status_code=502,
            detail="The AI provider request failed.",
        ) from exc


@router.get("/books/{book_id}/summary")
async def genai_book_summary(
    book_id: int,
    db: Session = Depends(get_db),
):
    book = db.query(Book).filter(Book.id == book_id).first()

    if book is None:
        raise HTTPException(
            status_code=404,
            detail="Book not found",
        )

    metadata = {
        "id": book.id,
        "title": book.title,
        "isbn": book.isbn,
        "price": str(book.price),
        "author": book.author.name if book.author else None,
        "content_available": False,
    }

    try:
        summary, model = await summarize_book(metadata)

        return {
            "book_id": book.id,
            "title": book.title,
            "author": metadata["author"],
            "summary": summary,
            "model": model,
        }

    except Exception as exc:
        logger.exception("AI book summary failed for book_id=%s", book_id)
        raise HTTPException(
            status_code=502,
            detail="The AI service could not generate the book summary.",
        ) from exc



@router.get(
    "/books/{book_id}/structured-analysis",
    response_model=StructuredBookAnalysisResponse,
)
async def structured_book_analysis(
    book_id: int,
    db: Session = Depends(get_db),
):
    book = db.query(Book).filter(Book.id == book_id).first()

    if book is None:
        raise HTTPException(
            status_code=404,
            detail="Book not found",
        )

    metadata = {
        "id": book.id,
        "title": book.title,
        "isbn": book.isbn,
        "price": str(book.price),
        "author": book.author.name if book.author else None,
        "content_available": False,
    }

    try:
        analysis, model = await analyze_book_metadata(metadata)

        return StructuredBookAnalysisResponse(
            book_id=book.id,
            title=book.title,
            author=metadata["author"],
            analysis=analysis,
            model=model,
        )

    except RuntimeError as exc:
        if "API key is not configured" in str(exc):
            raise HTTPException(
                status_code=503,
                detail="The AI service is not configured.",
            ) from exc
        logger.exception("Structured analysis failed for book_id=%s", book_id)
        raise HTTPException(
            status_code=502,
            detail="The AI service could not analyze the book.",
        ) from exc

    except Exception as exc:
        logger.exception("Structured analysis failed for book_id=%s", book_id)
        raise HTTPException(
            status_code=502,
            detail="The AI service could not analyze the book.",
        ) from exc


@router.post("/books/index-embeddings")
async def index_book_embeddings(
    db: Session = Depends(get_db),
):
    books = db.scalars(
        select(Book)
        .options(joinedload(Book.author))
        .order_by(Book.id)
    ).unique().all()

    indexed = 0

    for book in books:
        await index_book_semantically(book)
        indexed += 1

    return {
        "indexed": indexed,
        "index": "books_semantic",
        "message": "Book metadata embeddings indexed successfully.",
    }


@router.get("/semantic-search")
async def genai_semantic_search(
    q: str = Query(min_length=1, max_length=500),
    size: int = Query(default=10, ge=1, le=50),
):
    try:
        return await semantic_search_books(query=q, size=size)
    except Exception as exc:
        logger.exception("Semantic book search failed")
        raise HTTPException(
            status_code=502,
            detail="Semantic search could not be completed.",
        ) from exc


@router.post("/rag")
async def genai_rag(request: GenAIRAGRequest):
    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=422,
            detail="Question cannot be empty.",
        )

    try:
        return await answer_book_question(question)
    except Exception as exc:
        logger.exception("RAG request failed")
        raise HTTPException(
            status_code=502,
            detail="The RAG request could not be completed.",
        ) from exc
