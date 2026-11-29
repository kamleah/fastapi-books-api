from app.agents.book.agent import run_book_agent
import asyncio
import os

from app.agents.book.tools import (
    create_book_tools,
    mcp_connection,
)


async def main():
    access_token = os.getenv("MCP_TEST_ACCESS_TOKEN")

    if not access_token:
        raise RuntimeError(
            "MCP_TEST_ACCESS_TOKEN is not configured."
        )

    print("Connecting to MCP...")

    async with mcp_connection(access_token) as session:
        print("MCP connection initialized successfully.")

        tools = await session.list_tools()

        print("\nAvailable MCP tools:")

        for item in tools.tools:
            print("-", item.name)

    print("\nTesting LangChain Book tools...")

    book_tools = create_book_tools(access_token)

    print("Registered Book tools:")

    for item in book_tools:
        print("-", item.name)

    print("\nTesting read-only book search...")

    search_tool = next(
        item for item in book_tools
        if item.name == "search_books"
    )

    result = await search_tool.ainvoke({
        "page": 1,
        "page_size": 5,
        "sort_by": "id",
        "order": "asc",
    })

    print("\nSearch result:")
    print(result)

    print("\nBook search completed successfully.")

    print("\nTesting Gemini + LangGraph Book Agent...")

    answer = await run_book_agent(
        message="Find the first 3 books in the catalog. Show their titles, prices, and ISBNs.",
        access_token=access_token,
    )

    print("\nBook Agent response:")
    print(answer)

    print("\nGemini + LangGraph integration completed.")

    print("\nMCP adapter test completed.")


if __name__ == "__main__":
    asyncio.run(main())
