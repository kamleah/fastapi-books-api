
"""Tools the Book Agent is allowed to call.

An 'agent' is an LLM that can decide to call functions ('tools'). Here the
tools are thin wrappers that call our MCP server over HTTP using the logged-in
user's JWT, so the agent can only do what that user may do.

Only READ tools are exposed (search_books, get_book), which is why the agent
is read-only.
"""
import json
import os
from contextlib import asynccontextmanager
from typing import Any, Literal

import httpx
from langchain_core.tools import tool
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


# Where the MCP server lives. Inside the API container that is the API itself (/mcp/
# is mounted in main.py).
MCP_SERVER_URL = os.getenv(
    "MCP_SERVER_URL",
    "http://127.0.0.1:8000/mcp/",
)


@asynccontextmanager
async def mcp_connection(access_token: str):
    """
    Open an authenticated MCP connection.

    The caller supplies the JWT token from the authenticated
    application context. No token is stored globally.
    """

    if not access_token or not access_token.strip():
        raise ValueError("A valid MCP access token is required.")

    async with httpx.AsyncClient(
        headers={
            "Authorization": f"Bearer {access_token.strip()}"
        },
        timeout=30.0,
    ) as http_client:

        async with streamable_http_client(
            MCP_SERVER_URL,
            http_client=http_client,
            terminate_on_close=True,
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream,
                write_stream,
            ) as session:

                await session.initialize()
                yield session


async def _call_mcp_tool(
    access_token: str,
    tool_name: str,
    arguments: dict[str, Any],
) -> dict:
    """Execute an existing MCP tool and normalize its result."""

    async with mcp_connection(access_token) as session:

        result = await session.call_tool(
            tool_name,
            arguments=arguments,
        )

        if result.is_error:
            raise RuntimeError(
                f"MCP tool '{tool_name}' returned an error."
            )

        structured = getattr(
            result,
            "structured_content",
            None,
        )

        if structured is not None:
            return structured

        for item in result.content or []:
            text_value = getattr(item, "text", None)

            if text_value:
                try:
                    parsed = json.loads(text_value)

                    if isinstance(parsed, dict):
                        return parsed

                    return {"result": parsed}

                except json.JSONDecodeError:
                    return {"result": text_value}

        return {}


def create_book_tools(access_token: str):
    """
    Create read-only LangChain tools for the authenticated user.

    The access token is captured by these tool closures and is
    never included in the model-visible tool arguments.
    """

    # `@tool` turns a function into a LangChain tool. Its type hints and docstring are sent to the LLM so it knows when and how to call it.
    @tool
    async def search_books(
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
        Search and filter books in the existing catalog.

        Search supports book title and ISBN.
        Optional filters include author and price range.
        Results support pagination and sorting.
        """

        if page < 1:
            raise ValueError("Page must be at least 1.")

        if not 1 <= page_size <= 100:
            raise ValueError("Page size must be between 1 and 100.")

        if author_id is not None and author_id <= 0:
            raise ValueError("Author ID must be positive.")

        if min_price is not None and min_price < 0:
            raise ValueError("Minimum price cannot be negative.")

        if max_price is not None and max_price < 0:
            raise ValueError("Maximum price cannot be negative.")

        if (
            min_price is not None
            and max_price is not None
            and min_price > max_price
        ):
            raise ValueError("Minimum price exceeds maximum price.")

        return await _call_mcp_tool(
            access_token,
            "search_books",
            {
                "search": search,
                "author_id": author_id,
                "min_price": min_price,
                "max_price": max_price,
                "page": page,
                "page_size": page_size,
                "sort_by": sort_by,
                "order": order,
            },
        )

    @tool
    async def get_book(book_id: int) -> dict:
        """
        Retrieve a single book using its unique database ID.
        """

        if book_id <= 0:
            raise ValueError("Book ID must be positive.")

        return await _call_mcp_tool(
            access_token,
            "get_book",
            {"book_id": book_id},
        )

    # This list is what the agent receives; a tool that is not listed here can never be called.
    return [search_books, get_book]
