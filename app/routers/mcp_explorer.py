import os
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


router = APIRouter(
    prefix="/mcp-api",
    tags=["MCP Explorer"],
)

MCP_SERVER_URL = os.getenv(
    "MCP_HTTP_URL",
    "http://127.0.0.1:8000/mcp/",
)


# --------------------------------------------------
# REQUEST SCHEMAS
# --------------------------------------------------

class ToolCallRequest(BaseModel):
    arguments: dict[str, Any] = Field(
        default_factory=dict,
        description="Arguments passed to the selected MCP tool.",
        examples=[
            {"page": 1, "page_size": 10},
            {"book_id": 1},
        ],
    )


class ResourceReadRequest(BaseModel):
    uri: str = Field(
        ...,
        description="The URI of the MCP resource to read.",
        examples=[
            "books://catalog",
            "books://catalog/1",
            "authors://list",
        ],
    )


class PromptGetRequest(BaseModel):
    name: str = Field(
        ...,
        description="Name of the MCP prompt.",
        examples=["book_recommendation"],
    )

    arguments: dict[str, str] = Field(
        default_factory=dict,
        description="String arguments required by the prompt.",
        examples=[
            {
                "user_interest": "Python programming",
                "budget": "500",
                "preferred_author": "Any",
            }
        ],
    )


# --------------------------------------------------
# RESPONSE SCHEMAS
# --------------------------------------------------

class MCPToolsResponse(BaseModel):
    success: bool
    count: int
    tools: list[dict[str, Any]]


class MCPResourcesResponse(BaseModel):
    success: bool
    count: int
    resources: list[dict[str, Any]]


class MCPPromptsResponse(BaseModel):
    success: bool
    count: int
    prompts: list[dict[str, Any]]


class MCPResultResponse(BaseModel):
    success: bool
    result: dict[str, Any]


# --------------------------------------------------
# MCP CLIENT CONNECTION
# --------------------------------------------------

async def get_mcp_session():
    """
    Open and initialize a fresh MCP HTTP session.

    The caller must use the returned context managers to
    keep the transport and session alive during the operation.
    """

    raise NotImplementedError(
        "Use mcp_connection() as an async context manager."
    )


from contextlib import asynccontextmanager


@asynccontextmanager
async def mcp_connection():
    """
    Connect to the existing MCP server over Streamable HTTP.
    """

    async with streamable_http_client(
        MCP_SERVER_URL,
        terminate_on_close=True,
    ) as (read_stream, write_stream):

        async with ClientSession(
            read_stream,
            write_stream,
        ) as session:

            await session.initialize()

            yield session


def serialize_result(result: Any) -> dict[str, Any]:
    """
    Convert MCP Pydantic results into JSON-compatible dictionaries.
    """

    if hasattr(result, "model_dump"):
        return result.model_dump(mode="json")

    return {"data": str(result)}


# --------------------------------------------------
# TOOLS
# --------------------------------------------------

@router.get(
    "/tools",
    response_model=MCPToolsResponse,
    summary="List MCP tools",
    description=(
        "Dynamically discover all tools registered on the existing "
        "Books MCP server, including their input schemas."
    ),
)
async def list_mcp_tools():

    try:
        async with mcp_connection() as session:

            result = await session.list_tools()

            tools = [
                tool.model_dump(mode="json")
                for tool in result.tools
            ]

            return {
                "success": True,
                "count": len(tools),
                "tools": tools,
            }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"MCP tool discovery failed: {exc}",
        ) from exc


@router.post(
    "/tools/{name}",
    response_model=MCPResultResponse,
    summary="Execute an MCP tool",
    description=(
        "Execute an existing MCP tool by name. "
        "Supply the tool arguments in the request body."
    ),
)
async def execute_mcp_tool(
    name: str,
    request: ToolCallRequest,
):

    try:
        async with mcp_connection() as session:

            result = await session.call_tool(
                name=name,
                arguments=request.arguments,
            )

            return {
                "success": not result.is_error,
                "result": serialize_result(result),
            }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"MCP tool execution failed: {exc}",
        ) from exc


# --------------------------------------------------
# RESOURCES
# --------------------------------------------------

@router.get(
    "/resources",
    response_model=MCPResourcesResponse,
    summary="List MCP resources",
    description="Discover the resources registered on the MCP server.",
)
async def list_mcp_resources():

    try:
        async with mcp_connection() as session:

            result = await session.list_resources()

            resources = [
                resource.model_dump(mode="json")
                for resource in result.resources
            ]

            return {
                "success": True,
                "count": len(resources),
                "resources": resources,
            }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"MCP resource discovery failed: {exc}",
        ) from exc


@router.post(
    "/resources/read",
    response_model=MCPResultResponse,
    summary="Read an MCP resource",
    description="Read resource contents using its MCP URI.",
)
async def read_mcp_resource(
    request: ResourceReadRequest,
):

    try:
        async with mcp_connection() as session:

            result = await session.read_resource(
                request.uri,
            )

            return {
                "success": True,
                "result": serialize_result(result),
            }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"MCP resource read failed: {exc}",
        ) from exc


# --------------------------------------------------
# PROMPTS
# --------------------------------------------------

@router.get(
    "/prompts",
    response_model=MCPPromptsResponse,
    summary="List MCP prompts",
    description="Discover the prompts registered on the MCP server.",
)
async def list_mcp_prompts():

    try:
        async with mcp_connection() as session:

            result = await session.list_prompts()

            prompts = [
                prompt.model_dump(mode="json")
                for prompt in result.prompts
            ]

            return {
                "success": True,
                "count": len(prompts),
                "prompts": prompts,
            }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"MCP prompt discovery failed: {exc}",
        ) from exc


@router.post(
    "/prompts/get",
    response_model=MCPResultResponse,
    summary="Get an MCP prompt",
    description=(
        "Retrieve a prompt with its configured arguments "
        "from the existing MCP server."
    ),
)
async def get_mcp_prompt(
    request: PromptGetRequest,
):

    try:
        async with mcp_connection() as session:

            result = await session.get_prompt(
                name=request.name,
                arguments=request.arguments,
            )

            return {
                "success": True,
                "result": serialize_result(result),
            }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"MCP prompt retrieval failed: {exc}",
        ) from exc