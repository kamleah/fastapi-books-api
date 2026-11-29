
"""Example MCP client (for learning): connects to /mcp/ over HTTP with a JWT (MCP_ACCESS_TOKEN),
calls a tool that updates a book and waits for the server's change notification.
Run it by hand; it is not part of the running application.
"""
import asyncio
import os

import httpx

from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client


# JWT authentication token
JWT_TOKEN = os.getenv("MCP_ACCESS_TOKEN")

# MCP HTTP endpoint
MCP_SERVER_URL = os.getenv(
    "MCP_SERVER_URL",
    "http://127.0.0.1:8000/mcp/",
)

BOOK_ID = 1
UPDATED_TITLE = "Harry Potter - Updated Through MCP HTTP Notification"

notification_received = asyncio.Event()


async def handle_message(message):
    """Receive typed MCP notifications."""

    if isinstance(message, types.ResourceUpdatedNotification):
        print("\n[NOTIFICATION RECEIVED]")
        print("Resource URI:", message.params.uri)

        if message.params.uri == "books://catalog":
            notification_received.set()


async def main():

    # Validate JWT configuration
    if not JWT_TOKEN:
        raise RuntimeError(
            "MCP_ACCESS_TOKEN environment variable is not configured"
        )

    # Configure authenticated HTTP client
    async with httpx.AsyncClient(
        headers={
            "Authorization": f"Bearer {JWT_TOKEN}"
        },
        timeout=30.0,
    ) as http_client:

        # Connect to MCP Streamable HTTP
        async with streamable_http_client(
            MCP_SERVER_URL,
            http_client=http_client,
            terminate_on_close=True,
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream,
                write_stream,
                message_handler=handle_message,
            ) as session:

                # 1. Initialize MCP session
                init_result = await session.initialize()

                print("\n[MCP CONNECTED]")
                print("Server:", init_result.server_info.name)
                print("Protocol:", init_result.protocol_version)
                print("Authentication: JWT Bearer")

                # 2. Update book
                print("\n[STEP 1] Updating book...")

                update_result = await session.call_tool(
                    "update_book",
                    arguments={
                        "book_id": BOOK_ID,
                        "title": UPDATED_TITLE,
                    },
                )

                print(update_result)

                if update_result.is_error:
                    print("[ERROR] Book update failed.")
                    return

                # 3. Wait for resource notification
                print("\n[STEP 2] Waiting for notification...")

                try:
                    await asyncio.wait_for(
                        notification_received.wait(),
                        timeout=10,
                    )
                except asyncio.TimeoutError:
                    print("[TIMEOUT] Resource notification not received.")
                    return

                # 4. Read updated resource
                print("\n[STEP 3] Reading updated catalog...")

                resource_result = await session.read_resource(
                    "books://catalog"
                )

                for content in resource_result.contents:
                    if hasattr(content, "text"):
                        print(content.text)


if __name__ == "__main__":
    asyncio.run(main())
