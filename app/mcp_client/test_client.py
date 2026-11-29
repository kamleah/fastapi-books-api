import asyncio
import json
from typing import Any
import anyio
from mcp import ClientSession, types
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.types import ResourceListChangedNotification, ResourceUpdatedNotification
import os
from google import genai

CATALOG_URI = "books://catalog"
FEATURED_URI = "books://featured"


async def list_roots_callback(context: Any) -> types.ListRootsResult:
    """Return the project workspace roots exposed by this MCP client."""
    print("\n[ROOTS] Server requested the client's filesystem roots")
    return types.ListRootsResult(
        roots=[
            types.Root(
                uri="file:///app",
                name="Books API Project",
            )
        ]
    )


class NotificationState:
    """Events and notification history shared with the MCP callback."""

    def __init__(self) -> None:
        self.catalog_updated = anyio.Event()
        self.resource_list_changed = anyio.Event()
        self.updated_uris: list[str] = []
        self.list_change_count = 0


async def on_progress(
    progress: float,
    total: float | None,
    message: str | None,
) -> None:
    if total is not None and total > 0:
        print(f"\n[PROGRESS] {progress / total * 100:.1f}% ({progress}/{total}) - {message or ''}")
    else:
        print(f"\n[PROGRESS] {progress}/{total} - {message or ''}")


async def print_resource(session: ClientSession, uri: str) -> None:
    print(f"\n========== RESOURCE: {uri} ==========")
    try:
        result = await session.read_resource(uri)
    except Exception as exc:
        print(f"[ERROR] Could not read {uri}: {exc}")
        return
    for item in result.contents:
        print(item.text if hasattr(item, "text") else item)


async def print_tool_result(result) -> None:
    print("\nTool result:")
    structured = getattr(result, "structured_content", None)
    if structured is not None:
        print(json.dumps(structured, indent=2, default=str))
    else:
        for item in getattr(result, "content", []) or []:
            if hasattr(item, "text"):
                try:
                    print(json.dumps(json.loads(item.text), indent=2, default=str))
                except (json.JSONDecodeError, TypeError):
                    print(item.text)
            else:
                print(item)
    if getattr(result, "is_error", False):
        print("[ERROR] MCP tool returned is_error=True")


def extract_books(payload: Any) -> list[dict]:
    if isinstance(payload, list):
        return [value for value in payload if isinstance(value, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("books", "items", "results"):
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    nested = payload.get("data")
    if isinstance(nested, (dict, list)):
        found = extract_books(nested)
        if found:
            return found
    for value in payload.values():
        if isinstance(value, (dict, list)):
            found = extract_books(value)
            if found:
                return found
    return []


def parse_resource_json(result) -> Any | None:
    for item in result.contents:
        text_value = getattr(item, "text", None)
        if text_value:
            try:
                return json.loads(text_value)
            except (json.JSONDecodeError, TypeError):
                pass
    return None


async def get_existing_book(session: ClientSession) -> dict:
    catalog_result = await session.read_resource(CATALOG_URI)
    books = extract_books(parse_resource_json(catalog_result))
    if not books:
        search_result = await session.call_tool(
            "search_books", arguments={"page": 1, "page_size": 50}
        )
        if getattr(search_result, "is_error", False):
            await print_tool_result(search_result)
            raise RuntimeError("search_books failed while finding a test book")
        books = extract_books(getattr(search_result, "structured_content", None))
        if not books:
            for item in getattr(search_result, "content", []) or []:
                text_value = getattr(item, "text", None)
                if text_value:
                    try:
                        books = extract_books(json.loads(text_value))
                    except (json.JSONDecodeError, TypeError):
                        continue
                    if books:
                        break
    for book in books:
        if book.get("id") is not None:
            selected = dict(book)
            selected["id"] = int(selected["id"])
            print(f"[INFO] Selected existing book ID: {selected['id']}")
            return selected
    raise RuntimeError("No books found in catalog or search_books response")


async def test_cancellation(session: ClientSession, timeout_seconds: float = 2.0) -> None:
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be greater than zero")
    print("\n========== MCP CANCELLATION TEST ==========")
    with anyio.move_on_after(timeout_seconds) as scope:
        result = await session.call_tool(
            "process_books_with_progress",
            arguments={"batch_size": 20},
            progress_callback=on_progress,
        )
        print("[COMPLETED] Tool returned before timeout")
        await print_tool_result(result)
    if scope.cancel_called:
        print("[CANCELLED] Client timeout cancelled the in-flight call")
        print("[INFO] Check server logs for cancellation and DB cleanup")
    else:
        print("[INFO] Processing completed without cancellation")


async def test_resource_update_notification(
    session: ClientSession, state: NotificationState
) -> None:
    """Test resource-updated delivery; this is not formal resources/subscribe."""
    print("\n========== RESOURCE UPDATED NOTIFICATION TEST ==========")
    book = await get_existing_book(session)
    book_id = book["id"]

    get_result = await session.call_tool("get_book", arguments={"book_id": book_id})
    if getattr(get_result, "is_error", False):
        await print_tool_result(get_result)
        raise RuntimeError(f"get_book failed for book {book_id}")
    print(f"[INFO] Retrieved book {book_id}")

    current_title = str(book.get("title") or f"Book {book_id}")
    suffix = " - MCP Notification Test"
    new_title = current_title if current_title.endswith(suffix) else current_title + suffix

    if state.catalog_updated.is_set():
        raise RuntimeError("Catalog update event was already set; create a fresh state")

    update_result = await session.call_tool(
        "update_book", arguments={"book_id": book_id, "title": new_title}
    )
    if getattr(update_result, "is_error", False):
        await print_tool_result(update_result)
        raise RuntimeError(f"update_book failed for book {book_id}")
    print(f"[SUCCESS] Book {book_id} updated")

    with anyio.move_on_after(10) as scope:
        await state.catalog_updated.wait()
    if scope.cancel_called:
        print("[WARNING] No books://catalog resource-updated notification received")
    elif CATALOG_URI in state.updated_uris:
        print(f"[SUCCESS] Received resource update notification: {CATALOG_URI}")

    refreshed = await session.read_resource(CATALOG_URI)
    refreshed_books = extract_books(parse_resource_json(refreshed))
    updated_book = next(
        (item for item in refreshed_books if item.get("id") is not None and int(item["id"]) == book_id),
        None,
    )
    if updated_book and updated_book.get("title") == new_title:
        print("[SUCCESS] Updated title verified after catalog re-read")
    elif updated_book:
        print(f"[WARNING] Refreshed title differs: {updated_book.get('title')}")
    else:
        print("[WARNING] Updated book was not found in refreshed catalog")


async def test_resource_list_changed(
    session: ClientSession, state: NotificationState
) -> None:
    """Register books://featured and verify list-changed notification and read."""
    print("\n========== RESOURCE LIST CHANGED TEST ==========")
    before = await session.list_resources()
    before_uris = {str(resource.uri) for resource in before.resources}

    if FEATURED_URI in before_uris:
        print(f"[INFO] {FEATURED_URI} already exists; checking it is readable")
    else:
        if state.resource_list_changed.is_set():
            raise RuntimeError("Resource-list event was already set; use fresh state")
        result = await session.call_tool("register_featured_resource", arguments={})
        if getattr(result, "is_error", False):
            await print_tool_result(result)
            raise RuntimeError("register_featured_resource tool failed")
        await print_tool_result(result)

        # The notification may arrive before call_tool returns; the Event retains it.
        with anyio.move_on_after(10) as scope:
            await state.resource_list_changed.wait()
        if scope.cancel_called:
            raise TimeoutError("No notifications/resources/list_changed received within 10 seconds")
        print("[SUCCESS] Received resource-list-changed notification")

    after = await session.list_resources()
    after_uris = {str(resource.uri) for resource in after.resources}
    if FEATURED_URI not in after_uris:
        raise AssertionError(f"{FEATURED_URI} is missing from list_resources()")
    print(f"[SUCCESS] Discovered {FEATURED_URI}")

    featured = await session.read_resource(FEATURED_URI)
    if not featured.contents:
        raise AssertionError(f"{FEATURED_URI} returned no content")
    print(f"[SUCCESS] Read {FEATURED_URI}")
    for item in featured.contents:
        print(item.text if hasattr(item, "text") else item)


async def main() -> None:
    server_params = StdioServerParameters(
        command="/usr/local/bin/mcp",
        args=["run", "app/mcp_server/server.py"],
    )
    print("\nConnecting to Books MCP server...")

    async with stdio_client(server_params) as (read_stream, write_stream):
        state = NotificationState()

        async def handle_message(message) -> None:
            if isinstance(message, ResourceUpdatedNotification):
                uri = str(message.params.uri)
                print(f"\n[NOTIFICATION] Resource updated: {uri}")
                state.updated_uris.append(uri)

                if uri == CATALOG_URI:
                    state.catalog_updated.set()

            elif isinstance(message, ResourceListChangedNotification):
                state.list_change_count += 1
                print("\n[NOTIFICATION] Resource list changed")
                state.resource_list_changed.set()

        async with ClientSession(
            read_stream,
            write_stream,
            sampling_callback=sampling_callback,
            sampling_capabilities=types.SamplingCapability(),
            elicitation_callback=elicitation_callback,
            list_roots_callback=list_roots_callback,
            message_handler=handle_message,
        ) as session:
            init_result = await session.initialize()

            # Diagnostic: verify the client actually advertised Sampling.
            client_capabilities = session._build_capabilities(session.protocol_version)
            print("\n========== CLIENT CAPABILITY CHECK ==========")
            print("Client sampling capability:", client_capabilities.sampling)

            print("\n========== MCP ROOTS TEST ==========")

            roots_result = await session.call_tool("get_client_roots", arguments={})

            await print_tool_result(roots_result)

            print("\n========== SERVER CAPABILITIES ==========")
            print(init_result.capabilities)

            print("Server capabilities:", init_result.capabilities)

            resources_capability = getattr(
                init_result.capabilities, "resources", None
            )
            list_changed_supported = (
                getattr(resources_capability, "listChanged", False)
                if resources_capability is not None
                else False
            )
            print("resources.listChanged:", list_changed_supported)

            print("\n========== MCP PROTOCOL VERSION ==========")
            print("Negotiated protocol:", session.protocol_version)

            print("\n========== AVAILABLE MCP TOOLS ==========")
            tools = await session.list_tools()
            for tool in tools.tools:
                print(f"- {tool.name}: {tool.description}")

            print("\n========== AVAILABLE MCP RESOURCES ==========")
            resources = await session.list_resources()
            for resource in resources.resources:
                print(f"- {resource.name}: {resource.uri}")

            await print_resource(session, CATALOG_URI)
            await print_resource(session, "authors://list")

            book = await get_existing_book(session)
            book_id = book["id"]
            await print_resource(session, f"books://catalog/{book_id}")

            print("\n========== SEARCH BOOKS TOOL ==========")
            await print_tool_result(await session.call_tool(
                "search_books", arguments={"page": 1, "page_size": 10}
            ))

            print("\n========== GET BOOK TOOL ==========")
            await print_tool_result(await session.call_tool(
                "get_book", arguments={"book_id": book_id}
            ))

            print("\n========== LIST AUTHORS TOOL ==========")
            await print_tool_result(await session.call_tool(
                "list_authors", arguments={"page": 1, "page_size": 10}
            ))

            print("\n========== GET AUTHOR TOOL ==========")
            await print_tool_result(await session.call_tool(
                "get_author", arguments={"author_id": 1}
            ))

            print("\n========== PAGINATION AND FILTER TESTS ==========")
            for uri in (
                "books://catalog/paginated?page=1&page_size=5",
                "books://catalog/paginated?page=2&page_size=5",
                "books://catalog/paginated?search=Python&page=1&page_size=5",
                "books://catalog/paginated?author_id=1&page=1&page_size=5",
                "books://catalog/paginated?min_price=100&max_price=200&page=1&page_size=5",
            ):
                await print_resource(session, uri)

            await test_cancellation(session, timeout_seconds=2.0)
            await test_resource_update_notification(session, state)
            await test_resource_list_changed(session, state)

            print("\n========== TEST SUMMARY ==========")
            print("Resource update notifications:", len(state.updated_uris))
            print("Resource-list notifications:", state.list_change_count)
            print("Negotiated protocol:", session.protocol_version)

            print("\n========== MCP ROOTS TEST ==========")

            roots_result = await session.call_tool("get_client_roots", arguments={})

            await print_tool_result(roots_result)

            print("\n========== MCP SAMPLING TEST ==========")

            sampling_result = await session.call_tool(
                "recommend_books_with_sampling",
                arguments={},
            )

            print("\nSampling tool result:")
            if getattr(sampling_result, "is_error", False):
                print("[ERROR] MCP tool returned is_error=True")
            structured = getattr(sampling_result, "structured_content", None)
            if structured is not None:
                print(json.dumps(structured, indent=2, default=str))
            else:
                for content in getattr(sampling_result, "content", []) or []:
                    if isinstance(content, types.TextContent):
                        print(content.text)
                    else:
                        print(content)

            print("\n========== MCP ELICITATION TEST ==========")

            elicitation_result = await session.call_tool(
                "collect_book_preferences",
                arguments={},
            )

            print("\nElicitation tool result:")
            await print_tool_result(elicitation_result)
            print(
                "Client elicitation capability:",
                client_capabilities.elicitation,
            )

    print("\nDisconnected from Books MCP server.")


async def sampling_callback(context, params):
    """Handle MCP Sampling requests using Google Gemini."""

    print("\n[SAMPLING] Server requested an AI completion")

    try:
        # Extract conversation messages from the MCP request.
        conversation = []

        for message in params.messages:
            print(f"[SAMPLING] Role: {message.role}")

            if isinstance(message.content, types.TextContent):
                print(f"[SAMPLING] Prompt: {message.content.text}")
                conversation.append(
                    f"{message.role}: {message.content.text}"
                )
            elif isinstance(message.content, list):
                for content in message.content:
                    if isinstance(content, types.TextContent):
                        conversation.append(
                            f"{message.role}: {content.text}"
                        )

        if not conversation:
            raise ValueError("No supported text messages in Sampling request")

        # Initialize Gemini using the existing environment configuration.
        api_key = os.getenv("GEMINI_API_KEY")
        model_name = os.getenv("GEMINI_MODEL")

        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured")

        if not model_name:
            raise RuntimeError("GEMINI_MODEL is not configured")

        prompt = "\n".join(conversation)

        system_prompt = params.system_prompt or (
            "You are a helpful book recommendation assistant."
        )

        client = genai.Client(api_key=api_key)

        try:
            response = await client.aio.models.generate_content(
                model=model_name,
                contents=prompt,
                config=genai.types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=params.temperature,
                    max_output_tokens=params.max_tokens,
                ),
            )
        finally:
            await client.aio.aclose()

        generated_text = response.text

        if not generated_text:
            raise RuntimeError("Gemini returned an empty response")

        print(f"[SAMPLING] Gemini model: {model_name}")
        print("[SAMPLING] Gemini response received successfully")

        return types.CreateMessageResult(
            role="assistant",
            content=types.TextContent(
                type="text",
                text=generated_text,
            ),
            model=model_name,
            stopReason="endTurn",
        )

    except Exception as exc:
        print(f"[SAMPLING ERROR] {type(exc).__name__}: {exc}")
        raise



async def elicitation_callback(context, params):
    """Handle MCP Form Elicitation requests from the server."""

    print("\n========== MCP ELICITATION REQUEST ==========")
    print(f"[ELICITATION] Server message: {params.message}")

    if params.mode != "form":
        print(f"[ELICITATION] Unsupported mode: {params.mode}")
        return types.ErrorData(
            code=types.INVALID_REQUEST,
            message="This client currently supports Form Elicitation only.",
        )

    try:
        genre = await anyio.to_thread.run_sync(
            input, "Enter your preferred book genre: "
        )

        budget_text = await anyio.to_thread.run_sync(
            input, "Enter your maximum budget: "
        )

        budget = float(budget_text)

        if not genre.strip():
            raise ValueError("Genre cannot be empty")

        if budget <= 0:
            raise ValueError("Budget must be greater than zero")

        print("[ELICITATION] Preferences submitted successfully")

        return types.ElicitResult(
            action="accept",
            content={
                "genre": genre.strip(),
                "budget": budget,
            },
        )

    except (ValueError, TypeError) as exc:
        print(f"[ELICITATION] Invalid input: {exc}")

        return types.ElicitResult(action="decline")

    
if __name__ == "__main__":
    asyncio.run(main())
