
"""The Book Agent: a LangGraph 'ReAct' agent powered by Gemini.

ReAct = Reason + Act. The model repeats: think -> maybe call a tool -> read the
tool result -> think again, until it can give a final answer.

Two entry points used by app/routers/agents.py:
  * run_book_agent    -> returns the whole answer at once
  * stream_book_agent -> yields the answer piece by piece (for SSE streaming)

Memory: the `checkpointer` saves the conversation in PostgreSQL under a
`thread_id`, so the next message in the same thread remembers earlier ones.
"""
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.base import BaseCheckpointSaver

from app.agents.book.prompts import BOOK_AGENT_SYSTEM_PROMPT
from app.agents.book.tools import create_book_tools
from app.agents.llm.gemini import get_cached_gemini_model
from collections.abc import AsyncIterator
import asyncio
import logging

logger = logging.getLogger(__name__)

def create_book_agent(
    access_token: str,
    checkpointer: BaseCheckpointSaver,
):
    """
    Create a read-only Book Agent with PostgreSQL-backed memory.
    """

    if not access_token or not access_token.strip():
        raise ValueError("A valid access token is required.")

    model = get_cached_gemini_model()

    tools = create_book_tools(
        access_token=access_token,
    )

    # Build the agent graph from: the model, its tools, its system prompt and the
    # memory checkpointer.
    return create_react_agent(
        model=model,
        tools=tools,
        prompt=BOOK_AGENT_SYSTEM_PROMPT,
        checkpointer=checkpointer,
        name="book_agent",
    )


def _extract_text(content) -> str:
    """Extract readable text from Gemini/LangChain response content."""

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        return "\n".join(
            block["text"]
            for block in content
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        ).strip()

    return ""


async def run_book_agent(
    message: str,
    access_token: str,
    checkpointer: BaseCheckpointSaver,
    thread_id: str,
) -> str:
    """
    Execute the Book Agent with persistent conversation memory.
    """

    if not message or not message.strip():
        raise ValueError("Message cannot be empty.")

    if not thread_id or not thread_id.strip():
        raise ValueError("A valid conversation thread ID is required.")

    agent = create_book_agent(
        access_token=access_token,
        checkpointer=checkpointer,
    )

    result = await agent.ainvoke(
        {
            "messages": [
                HumanMessage(content=message.strip())
            ]
        },
        config={
            "configurable": {
                # Same thread_id = same conversation memory. The router builds it as
                # user:<id>:conversation:<id>.
                "thread_id": thread_id,
            }
        },
    )

    messages = result.get("messages", [])

    # Walk backwards to find the last AI message that is a real answer (not a tool call).
    for response in reversed(messages):
        if isinstance(response, AIMessage):
            answer = _extract_text(response.content)

            if answer and not response.tool_calls:
                return answer

    raise RuntimeError(
        "Book Agent did not return a valid final response."
    )


async def stream_book_agent(
    message: str,
    access_token: str,
    checkpointer: BaseCheckpointSaver,
    thread_id: str,
) -> AsyncIterator[str]:
    """
    Stream the Book Agent response with cancellation support.
    """

    if not message or not message.strip():
        raise ValueError("Message cannot be empty.")

    if not thread_id or not thread_id.strip():
        raise ValueError(
            "A valid conversation thread ID is required."
        )

    agent = create_book_agent(
        access_token=access_token,
        checkpointer=checkpointer,
    )

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    received_text = False

    try:
        async for event in agent.astream_events(
            {
                "messages": [
                    HumanMessage(content=message.strip())
                ]
            },
            config=config,
            version="v2",
        ):
            # LangGraph emits many event types; we only care about chunks of model text.
            if event.get("event") != "on_chat_model_stream":
                continue

            chunk = event.get("data", {}).get("chunk")

            if chunk is None:
                continue

            content = getattr(chunk, "content", "")

            if isinstance(content, str):
                text = content

            elif isinstance(content, list):
                text = "".join(
                    block["text"]
                    for block in content
                    if isinstance(block, dict)
                    and block.get("type") == "text"
                    and isinstance(block.get("text"), str)
                )

            else:
                text = ""

            if text:
                received_text = True
                yield text

        if not received_text:
            raise RuntimeError(
                "Book Agent did not return a valid streaming response."
            )

    # Raised when the browser disconnects mid-stream. Log it and re-raise so cleanup
    # still happens.
    except asyncio.CancelledError:
        logger.info(
            "Book Agent stream cancelled: thread_id=%s",
            thread_id,
        )
        raise

    finally:
        logger.debug(
            "Book Agent streaming generator closed: thread_id=%s",
            thread_id,
        )
