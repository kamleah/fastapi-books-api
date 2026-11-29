
"""The Books MCP server.

MCP (Model Context Protocol) is an open standard that lets AI apps use your
software through three kinds of building blocks:
  * TOOLS     - actions the AI can call        (@mcp.tool)      e.g. search_books
  * RESOURCES - read-only data it can load     (@mcp.resource)  e.g. books://catalog
  * PROMPTS   - reusable prompt templates      (@mcp.prompt)    e.g. book_recommendation

Mounted inside FastAPI at /mcp/ (see app/main.py) and protected by JWT. The
Book Agent (app/agents) talks to it, and so can any MCP client or the MCP Inspector.

The second half of the file (progress, notifications, roots, sampling,
elicitation) contains small demos of advanced MCP features for learning.
"""
import sys
from pathlib import Path
from typing import Literal
import json
from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel
from mcp.server.mcpserver.server import FunctionResource
from mcp.server.lowlevel.server import NotificationOptions
from mcp.server.stdio import stdio_server
from mcp import types

# Ensure the project root (/app) is available for imports.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.database import SessionLocal, engine
from app.services import book as book_service
from app.services import author as author_service
from app.schemas.author import AuthorUpdate
from mcp.types import ToolAnnotations
from mcp.server.mcpserver.context import Context
from app.schemas.book import BookUpdate
import logging
import anyio

logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("books-mcp")


class BooksMCPServer(MCPServer):
    """Books MCP server with legacy resource-list-change notifications enabled."""

    async def run_stdio_async(self) -> None:
        """Run the STDIO server with resource change notifications advertised."""
        async with stdio_server() as (read_stream, write_stream):
            await self._lowlevel_server.run(
                read_stream,
                write_stream,
                self._lowlevel_server.create_initialization_options(
                    notification_options=NotificationOptions(
                        resources_changed=True
                    )
                ),
            )

class AuthorOutput(BaseModel):
    id: int
    name: str
    email: str | None


class GetAuthorOutput(BaseModel):
    success: bool
    message: str
    author: AuthorOutput | None = None


# The single server instance. Every `@mcp.tool()` below registers a function on it.
mcp = BooksMCPServer(
    "books-catalog",
    instructions=(
        "You are connected to a Books and Authors catalog. "
        "Use available tools to retrieve catalog information."
    ),
)


@mcp.tool()
def ping() -> str:
    """Check whether the Books MCP server is running."""
    return "Books MCP server is running successfully!"


@mcp.tool()
async def get_authenticated_user(ctx: Context) -> dict:
    """Return the identity authenticated by the MCP HTTP middleware."""

    request = ctx.request_context.request

    if request is None:
        raise RuntimeError(
            "HTTP request context is unavailable"
        )

    user = getattr(request.state, "user", None)

    if user is None:
        raise PermissionError(
            "Authenticated user identity is unavailable"
        )

    return {
        "authenticated": True,
        "user_id": str(user["id"]),
        "email": user["email"],
    }


@mcp.tool()
def database_config_check() -> dict:
    """Show the database connection target used by this MCP server."""
    url = engine.url

    return {
        "database_host": url.host,
        "database_port": url.port,
        "database_name": url.database,
    }


@mcp.tool()
def database_ping() -> dict:
    """Verify that this MCP server can reach its configured PostgreSQL database."""
    from sqlalchemy import text

    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1")).scalar_one()

    return {
        "status": "connected",
        "database_host": engine.url.host,
        "database_name": engine.url.database,
        "result": result,
    }


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    )
)
def search_books(
    search: str | None = None,
    author_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    page: int = 1,
    page_size: int = 10,
    sort_by: Literal["id", "title", "price"] = "id",
    order: Literal["asc", "desc"] = "asc",
) -> dict:
    """
    Search and filter books from the catalog.

    Supports title or ISBN search, author filtering,
    price filtering, pagination, and sorting.
    """

    # Validate pagination.
    if page < 1:
        raise ValueError("Page must be greater than or equal to 1")

    if not 1 <= page_size <= 100:
        raise ValueError("Page size must be between 1 and 100")

    # Validate author and price filters.
    if author_id is not None and author_id <= 0:
        raise ValueError("Author ID must be greater than zero")

    if min_price is not None and min_price < 0:
        raise ValueError("Minimum price cannot be negative")

    if max_price is not None and max_price < 0:
        raise ValueError("Maximum price cannot be negative")

    if (
        min_price is not None
        and max_price is not None
        and min_price > max_price
    ):
        raise ValueError("Minimum price cannot exceed maximum price")

    # Create a database session.
    db = SessionLocal()

    try:
        logger.info(
            "Searching books: search=%s, author_id=%s, page=%s",
            search,
            author_id,
            page,
        )
        # Reuse the existing application service.
        result = book_service.get_books(
            db=db,
            page=page,
            page_size=page_size,
            search=search,
            author_id=author_id,
            min_price=min_price,
            max_price=max_price,
            sort_by=sort_by,
            order=order,
        )

        # Convert SQLAlchemy models into JSON-compatible dictionaries.
        books = [
            {
                "id": book.id,
                "title": book.title,
                "isbn": book.isbn,
                "price": str(book.price),
                "author_id": book.author_id,
                "description": book.description,
            }
            for book in result["items"]
        ]

        logger.info(
            "Book search completed: total=%s, returned=%s",
            result["total"],
            len(result["items"]),
        )

        return {
            "items": books,
            "total": result["total"],
            "page": result["page"],
            "page_size": result["page_size"],
            "total_pages": result["total_pages"],
        }
    except Exception:
        logger.exception("Failed to search books")
        raise
    finally:
        # Always close the database session.
        db.close()



# @mcp.tool()
@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    )
)
def get_book(book_id: int) -> dict:
    """
    Retrieve a single book using its unique database ID.

    Args:
        book_id: The ID of the book to retrieve.
    """
    # Step 1: Validate the input.
    if book_id <= 0:
        raise ValueError("Book ID must be greater than zero")

    # Step 2: Create a database session.
    db = SessionLocal()

    try:
        # Step 3: Reuse the existing FastAPI service.
        book = book_service.get_book(
            db=db,
            book_id=book_id,
        )

        # Step 4: Handle a book that does not exist.
        if book is None:
            return {
                "found": False,
                "message": f"Book with ID {book_id} was not found",
            }

        # Step 5: Return JSON-compatible data.
        return {
            "found": True,
            "book": {
                "id": book.id,
                "title": book.title,
                "isbn": book.isbn,
                "price": str(book.price),
                "author_id": book.author_id,
                "description": book.description,
            },
        }

    finally:
        # Step 6: Always close the database session.
        db.close()


# @mcp.tool()
@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    )
)
def list_authors(
    page: int = 1,
    page_size: int = 10,
) -> dict:
    """
    List authors from the catalog with pagination.

    Args:
        page: Page number, starting from 1.
        page_size: Number of authors per page. Maximum 100.
    """

    if page < 1:
        raise ValueError("Page must be greater than or equal to 1")

    if page_size < 1 or page_size > 100:
        raise ValueError("Page size must be between 1 and 100")

    db = SessionLocal()

    try:
        result = author_service.get_authors(
            db=db,
            page=page,
            page_size=page_size,
        )

        authors = [
            {
                "id": author.id,
                "name": author.name,
                "email": author.email,
            }
            for author in result["items"]
        ]

        return {
            "authors": authors,
            "total": result["total"],
            "page": result["page"],
            "page_size": result["page_size"],
            "total_pages": result["total_pages"],
        }

    finally:
        db.close()


# @mcp.tool()
@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False,
        destructive_hint=False,
        idempotent_hint=False,
        open_world_hint=False,
    )
)
def create_author(name: str, email: str | None = None) -> dict:
    """Create a new author in the catalog.

    Args:
        name: Author's full name.
        email: Author's email address (optional).
    """
    db = SessionLocal()

    try:
        logger.info("Creating author: name=%s", name)

        author = author_service.create_author(
            db=db,
            name=name,
            email=email,
        )

        logger.info(
            "Author created successfully: author_id=%s",
            author.id,
        )

        return {
            "success": True,
            "message": "Author created successfully",
            "author": {
                "id": author.id,
                "name": author.name,
                "email": author.email,
            },
        }

    except ValueError as exc:
        db.rollback()

        message = str(exc)

        if "email already exists" in message.lower():
            error_code = "DUPLICATE_EMAIL"
        else:
            error_code = "VALIDATION_ERROR"

        return {
            "success": False,
            "error": error_code,
            "message": message,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# @mcp.tool()
@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    )
)
def update_author(
    author_id: int,
    name: str | None = None,
    email: str | None = None,
    clear_email: bool = False,
) -> dict:
    """
    Update an author's name or email.

    Set clear_email=True to remove the author's email.
    """

    if email is not None and clear_email:
        raise ValueError("Provide an email or clear_email=True, not both")

    updates = {}

    if name is not None:
        updates["name"] = name

    if email is not None:
        updates["email"] = email

    if clear_email:
        updates["email"] = None

    if not updates:
        raise ValueError("Provide at least one field to update")

    data = AuthorUpdate(**updates)

    db = SessionLocal()

    try:
        author = author_service.update_author(
            db=db,
            author_id=author_id,
            data=data,
        )

        if author is None:
            return {
                "success": False,
                "message": f"Author with ID {author_id} was not found",
            }

        return {
            "success": True,
            "message": "Author updated successfully",
            "author": {
                "id": author.id,
                "name": author.name,
                "email": author.email,
            },
        }

    finally:
        db.close()


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False,
        destructive_hint=True,
        idempotent_hint=True,
        open_world_hint=False,
    )
)
def delete_author(author_id: int) -> dict:
    """
    Delete an author only if the author has no associated books.
    """

    if author_id <= 0:
        return {
            "success": False,
            "error": "INVALID_AUTHOR_ID",
            "message": "Author ID must be greater than zero",
        }

    db = SessionLocal()

    try:
        try:
            deleted = author_service.delete_author(
                db=db,
                author_id=author_id,
            )

            if not deleted:
                return {
                    "success": False,
                    "error": "AUTHOR_NOT_FOUND",
                    "message": f"Author with ID {author_id} was not found",
                }

            return {
                "success": True,
                "message": f"Author with ID {author_id} deleted successfully",
            }

        except ValueError as exc:
            return {
                "success": False,
                "error": "AUTHOR_HAS_BOOKS",
                "message": str(exc),
            }

    finally:
        db.close()


@mcp.resource(
    "books://catalog",
    name="Books Catalog",
    description="Read the paginated catalog of books.",
    mime_type="application/json",
)
def books_catalog() -> str:
    """
    Return the first page of the book catalog as JSON.
    """

    db = SessionLocal()

    try:
        result = book_service.get_books(
            db=db,
            page=1,
            page_size=100,
        )

        books = []

        for book in result["items"]:
            books.append({
                "id": book.id,
                "title": book.title,
                "isbn": book.isbn,
                "price": str(book.price),
                "author_id": book.author_id,
                "description": book.description,
            })

        response = {
            "books": books,
            "pagination": {
                "total": result["total"],
                "page": result["page"],
                "page_size": result["page_size"],
                "total_pages": result["total_pages"],
            },
        }

        return json.dumps(response, indent=2)

    finally:
        db.close()


@mcp.resource(
    "books://catalog/{book_id}",
    name="Book Details",
    description="Read details of a specific book using its ID.",
    mime_type="application/json",
)
def book_details(book_id: int) -> str:
    """
    Return details of a specific book.
    """

    db = SessionLocal()

    try:
        book = book_service.get_book(
            db=db,
            book_id=book_id,
        )

        if book is None:
            return json.dumps({
                "found": False,
                "message": f"Book with ID {book_id} was not found",
            }, indent=2)

        response = {
            "found": True,
            "book": {
                "id": book.id,
                "title": book.title,
                "isbn": book.isbn,
                "price": str(book.price),
                "author_id": book.author_id,
                "description": book.description,
            },
        }

        return json.dumps(response, indent=2)

    finally:
        db.close()

@mcp.resource(
    "authors://list",
    name="Authors List",
    description="Read the paginated list of authors.",
    mime_type="application/json",
)
def authors_list() -> str:
    """Return the first 100 authors as JSON."""

    db = SessionLocal()

    try:
        result = author_service.get_authors(
            db=db,
            page=1,
            page_size=100,
        )

        authors = []

        for author in result["items"]:
            authors.append({
                "id": author.id,
                "name": author.name,
                "email": author.email,
            })

        response = {
            "authors": authors,
            "pagination": {
                "total": result["total"],
                "page": result["page"],
                "page_size": result["page_size"],
                "total_pages": result["total_pages"],
            },
        }

        return json.dumps(response, indent=2)

    finally:
        db.close()


@mcp.resource(
    "authors://{author_id}",
    name="Author Details",
    description="Read details of a specific author using their ID.",
    mime_type="application/json",
)
def author_details(author_id: int) -> str:
    """Return details of a specific author."""

    db = SessionLocal()

    try:
        author = author_service.get_author(
            db=db,
            author_id=author_id,
        )

        if author is None:
            return json.dumps({
                "found": False,
                "message": f"Author with ID {author_id} was not found",
            }, indent=2)

        response = {
            "found": True,
            "author": {
                "id": author.id,
                "name": author.name,
                "email": author.email,
            },
        }

        return json.dumps(response, indent=2)

    finally:
        db.close()

@mcp.prompt(
    name="book_recommendation",
    title="Book Recommendation Assistant",
    description="Recommend books based on reader interests and budget.",
)
def book_recommendation(
    user_interest: str,
    budget: float,
    preferred_author: str = "Any",
) -> str:
    """
    Generate reusable instructions for recommending books.
    """

    return f"""
        You are a helpful book recommendation assistant.

        The reader has provided these preferences:

        - Interests: {user_interest}
        - Maximum budget: {budget}
        - Preferred author: {preferred_author}

        Your task:

        1. Read the available books using the books://catalog resource.
        2. Review the book titles, descriptions, authors and prices.
        3. Recommend books that match the reader's interests.
        4. Only recommend books within the specified budget.
        5. If a preferred author is specified, prioritize books by that author.
        6. Explain why each recommended book is relevant.
        7. If no books match, clearly explain that no suitable books were found.
        8. Never invent books, prices, authors or descriptions.

        Present your recommendations in a clear, easy-to-read format.
        """


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    )
)
def get_author(author_id: int) -> GetAuthorOutput:
    db = SessionLocal()

    try:
        author = author_service.get_author(
            db=db,
            author_id=author_id,
        )

        if not author:
            return GetAuthorOutput(
                success=False,
                message=f"Author with ID {author_id} was not found",
                author=None,
            )

        return GetAuthorOutput(
            success=True,
            message="Author retrieved successfully",
            author=AuthorOutput(
                id=author.id,
                name=author.name,
                email=author.email,
            ),
        )

    finally:
        db.close()



@mcp.resource(
    "books://catalog/paginated{?page,page_size,search,author_id,min_price,max_price}",
    name="Paginated Books Catalog",
    description="Read books from the catalog using page and page-size parameters.",
    mime_type="application/json",
)
def paginated_books_catalog(
    page: int = 1,
    page_size: int = 10,
    search: str = "",
    author_id: int = 0,
    min_price: float = -1,
    max_price: float = -1,
) -> str:
    """Return a specific page of books as JSON."""

    if page < 1:
        return json.dumps({
            "success": False,
            "error": "INVALID_PAGE",
            "message": "Page must be greater than or equal to 1.",
        }, indent=2)

    if page_size < 1 or page_size > 100:
        return json.dumps({
            "success": False,
            "error": "INVALID_PAGE_SIZE",
            "message": "Page size must be between 1 and 100.",
        }, indent=2)

    if author_id < 0:
        return json.dumps({
            "success": False,
            "error": "INVALID_AUTHOR_ID",
            "message": "Author ID cannot be negative.",
        }, indent=2)

    if min_price < -1 or max_price < -1:
        return json.dumps({
            "success": False,
            "error": "INVALID_PRICE",
            "message": "Price filters cannot be negative.",
        }, indent=2)

    if (
        min_price >= 0
        and max_price >= 0
        and min_price > max_price
    ):
        return json.dumps({
            "success": False,
            "error": "INVALID_PRICE_RANGE",
            "message": "Minimum price cannot exceed maximum price.",
        }, indent=2)

    db = SessionLocal()

    try:
        result = book_service.get_books(
            db=db,
            page=page,
            page_size=page_size,
            search=search.strip() or None,
            author_id=author_id if author_id > 0 else None,
            min_price=min_price if min_price >= 0 else None,
            max_price=max_price if max_price >= 0 else None,
        )

        books = [
            {
                "id": book.id,
                "title": book.title,
                "isbn": book.isbn,
                "price": str(book.price),
                "author_id": book.author_id,
                "description": book.description,
            }
            for book in result["items"]
        ]

        response = {
            "success": True,
            "books": books,
            "pagination": {
                "total": result["total"],
                "page": result["page"],
                "page_size": result["page_size"],
                "total_pages": result["total_pages"],
            },
        }

        return json.dumps(response, indent=2)

    finally:
        db.close()



@mcp.tool(
    name="process_books_with_progress",
    description=(
        "Process books in batches, report progress, and support cancellation "
        "from the MCP client."
    ),
    annotations=ToolAnnotations(
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    ),
)
async def process_books_with_progress(
    ctx: Context,
    batch_size: int = 20,
) -> dict:
    """
    Demonstrate batch processing with MCP progress notifications.

    The operation currently counts books; replace the placeholder with
    real business logic when the processing requirement is defined.
    """
    if not 1 <= batch_size <= 100:
        raise ValueError("batch_size must be between 1 and 100")

    db = SessionLocal()

    try:
        # Fetch the first page once; it also provides the pagination totals.
        first_batch = book_service.get_books(
            db=db,
            page=1,
            page_size=batch_size,
        )

        total = first_batch["total"]
        total_pages = first_batch["total_pages"]
        processed = 0

        logger.info(
            "Starting book processing: total=%s, batch_size=%s, pages=%s",
            total,
            batch_size,
            total_pages,
        )

        if total == 0:
            return {
                "success": True,
                "message": "No books available to process",
                "processed": 0,
                "total": 0,
                "batches": 0,
            }

        await ctx.report_progress(
            progress=0,
            total=total,
            message="Starting book processing",
        )

        for page in range(1, total_pages + 1):
            # A cooperative cancellation checkpoint before each batch.
            await anyio.lowlevel.checkpoint()

            if page == 1:
                batch = first_batch
            else:
                batch = book_service.get_books(
                    db=db,
                    page=page,
                    page_size=batch_size,
                )

            for book in batch["items"]:
                # Demo operation: count each book.
                # Replace this with the real per-book processing operation.
                processed += 1

            logger.info(
                "Processed batch %s/%s (%s/%s books)",
                page,
                total_pages,
                processed,
                total,
            )

            await ctx.report_progress(
                progress=processed,
                total=total,
                message=f"Processed {processed} of {total} books",
            )

            # TEMPORARY TEST DELAY:
            # This deliberately keeps the tool running so a 2-second client
            # cancellation timeout can interrupt it. Remove after the test.
            # await anyio.sleep(3)

        return {
            "success": True,
            "message": "Book processing completed",
            "processed": processed,
            "total": total,
            "batches": total_pages,
        }

    except anyio.get_cancelled_exc_class():
        logger.warning("Book processing was cancelled by the MCP client")
        raise

    except Exception:
        logger.exception("Unexpected error while processing books")
        raise

    finally:
        db.close()
        logger.info("Database session closed after book processing")



@mcp.tool(
    name="update_book",
    description="Update a book and emit a catalog change notification.",
    annotations=ToolAnnotations(
        read_only_hint=False,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    ),
)
async def update_book(
    ctx: Context,
    book_id: int,
    title: str,
) -> dict:
    if book_id <= 0:
        raise ValueError("Book ID must be greater than zero")

    if not title or not title.strip():
        raise ValueError("Book title cannot be empty")

    db = SessionLocal()

    try:
        book = book_service.update_book(
            db=db,
            book_id=book_id,
            data=BookUpdate(title=title.strip()),
        )

        if book is None:
            return {
                "success": False,
                "message": f"Book {book_id} not found",
            }

        response = {
            "success": True,
            "message": "Book updated successfully",
            "book": {
                "id": book.id,
                "title": book.title,
                "isbn": book.isbn,
                "price": str(book.price),
                "author_id": book.author_id,
            },
        }

    except Exception:
        logger.exception("Failed to update book: book_id=%s", book_id)
        raise

    finally:
        db.close()

    # This SDK server does not handle resources/subscribe.
    # Attempt an advisory notification without requiring a subscription.
    # Delivery is transport/SDK dependent and is not guaranteed.
    try:
        await ctx.session.send_resource_updated("books://catalog")
        logger.info("Catalog change notification attempted: book_id=%s", book_id)
    except Exception:
        logger.exception("Catalog notification failed after book commit: book_id=%s", book_id)

    return response

# --------------------------------------------------
# DYNAMIC RESOURCE REGISTRATION
# --------------------------------------------------

FEATURED_RESOURCE_URI = "books://featured"

featured_resource_registered = False


async def get_featured_books() -> str:
    """Return the five featured books."""

    db = SessionLocal()

    try:
        response = book_service.get_books(
            db=db,
            page=1,
            page_size=5
        )

        # Extract the actual book records from the paginated response
        if isinstance(response, dict):
            books = response.get("items", [])

        elif hasattr(response, "model_dump"):
            books = response.model_dump().get("items", [])

        else:
            books = getattr(response, "items", [])

        # Convert book objects into JSON-serializable dictionaries
        serialized_books = []

        for book in books:
            if isinstance(book, dict):
                serialized_books.append(book)

            elif hasattr(book, "model_dump"):
                serialized_books.append(book.model_dump(mode="json"))

            elif hasattr(book, "__dict__"):
                serialized_books.append({
                    key: value
                    for key, value in book.__dict__.items()
                    if not key.startswith("_")
                })

            else:
                serialized_books.append(str(book))

        return json.dumps(
            {
                "title": "Featured Books",
                "count": len(serialized_books),
                "books": serialized_books
            },
            indent=2,
            default=str
        )

    finally:
        db.close()

@mcp.tool()
async def register_featured_resource(ctx: Context) -> dict:
    """Register the featured books resource dynamically."""

    featured_uri = "books://featured"

    existing = await mcp.list_resources()

    if any(str(resource.uri) == featured_uri for resource in existing):
        return {
            "success": True,
            "message": "Featured resource already registered",
            "resource": featured_uri
        }

    resource = FunctionResource.from_function(
        fn=get_featured_books,
        uri=featured_uri,
        name="featured",
        description="Returns five featured books",
        mime_type="application/json"
    )

    mcp.add_resource(resource)

    await ctx.session.send_resource_list_changed()

    return {
        "success": True,
        "message": "Featured resource registered",
        "resource": featured_uri
    }


@mcp.tool()
async def get_client_roots(ctx: Context) -> dict:
    """Request and return filesystem roots configured by the MCP client."""

    logger.info("Requesting filesystem roots from MCP client")

    try:
        result = await ctx.session.list_roots()

        roots = [
            {
                "uri": str(root.uri),
                "name": root.name,
            }
            for root in result.roots
        ]

        logger.info("Received %s filesystem roots", len(roots))

        return {
            "success": True,
            "count": len(roots),
            "roots": roots,
        }

    except Exception as exc:
        logger.exception("Failed to retrieve client roots")
        return {
            "success": False,
            "error": str(exc),
        }


@mcp.tool()
async def recommend_books_with_sampling(ctx: Context) -> dict:
    """Generate book recommendations using MCP Sampling."""

    logger.info("Requesting book recommendations through MCP Sampling")

    try:
        result = await ctx.session.create_message(
            messages=[
                types.SamplingMessage(
                    role="user",
                    content=types.TextContent(
                        type="text",
                        text=(
                            "Recommend three books for a software developer. "
                            "Include a short explanation for each recommendation."
                        ),
                    ),
                )
            ],
            max_tokens=300,
            system_prompt=(
                "You are a knowledgeable book recommendation assistant."
            ),
            temperature=0.7,
        )

        if isinstance(result.content, types.TextContent):
            recommendation = result.content.text
        else:
            recommendation = str(result.content)

        logger.info("MCP Sampling completed using model=%s", result.model)
        return {
            "success": True,
            "model": result.model,
            "recommendations": recommendation,
            "stop_reason": result.stop_reason,
        }

    except Exception as exc:
        logger.exception("MCP Sampling request failed")
        return {
            "success": False,
            "error_type": type(exc).__name__,
            "error": str(exc),
        }



class BookPreferences(BaseModel):
    genre: str
    budget: float


@mcp.tool()
async def collect_book_preferences(ctx: Context) -> dict:
    """Ask the user for their preferred book genre and maximum budget."""

    logger.info("Requesting book preferences through MCP Elicitation")

    try:
        result = await ctx.elicit(
            message="Please provide your preferred book genre and maximum budget.",
            schema=BookPreferences,
        )

        if result.action != "accept":
            return {
                "success": False,
                "action": result.action,
                "message": "Book preference collection was not accepted.",
            }

        preferences = result.data

        return {
            "success": True,
            "action": result.action,
            "preferences": {
                "genre": preferences.genre,
                "budget": preferences.budget,
            },
            "message": "Book preferences collected successfully.",
        }

    except Exception as exc:
        logger.exception("MCP Elicitation failed")
        return {
            "success": False,
            "error_type": type(exc).__name__,
            "error": str(exc),
        }

if __name__ == "__main__":
    mcp.run(transport="stdio")
