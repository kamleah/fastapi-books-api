
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from sqlalchemy import text
from sqlalchemy.orm import Session

# Load environment/configuration early, before importing routers.
from app.core.config import DATABASE_URL  # noqa: F401
from app.core.database import engine

# MCP authentication middleware.
from app.mcp_server.auth_middleware import MCPJWTAuthMiddleware

# Import models so SQLAlchemy knows about them.
from app.models import Author, Book

# MCP server instance.
from app.mcp_server.server import mcp

# MCP Explorer router.
from app.routers.mcp_explorer import router as mcp_explorer_router

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.core.checkpointer import create_checkpoint_pool

# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

# --------------------------------------------------
# MCP HTTP APPLICATION
# --------------------------------------------------

mcp_http_app = mcp.streamable_http_app(
    streamable_http_path="/",
    json_response=False,
)

# Retrieve the session manager created by streamable_http_app().
mcp_session_manager = mcp.session_manager


# --------------------------------------------------
# APPLICATION LIFESPAN
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage MCP and LangGraph PostgreSQL lifecycles."""

    async with mcp_session_manager.run():
        pool = create_checkpoint_pool()
        checkpoint_connection = None

        try:
            await pool.open(wait=True)

            # Keep this connection checked out for the saver lifetime.
            checkpoint_connection = await pool.getconn()

            checkpointer = AsyncPostgresSaver(checkpoint_connection)
            await checkpointer.setup()

            app.state.langgraph_checkpointer = checkpointer
            app.state.checkpoint_pool = pool

            yield

        finally:
            if checkpoint_connection is not None:
                await pool.putconn(checkpoint_connection)

            await pool.close()


# --------------------------------------------------
# MAIN FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="Books & Authors API",
    lifespan=lifespan,
)


# --------------------------------------------------
# MAIN APPLICATION CORS MIDDLEWARE
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept",
        "Origin",
        "MCP-Session-Id",
        "MCP-Protocol-Version",
        "Last-Event-ID",
    ],
    expose_headers=[
        "MCP-Session-Id",
        "MCP-Protocol-Version",
    ],
    max_age=600,
)


# --------------------------------------------------
# MOUNT AUTHENTICATED MCP APPLICATION
# --------------------------------------------------

authenticated_mcp_app = MCPJWTAuthMiddleware(mcp_http_app)

app.mount(
    "/mcp",
    authenticated_mcp_app,
)


# --------------------------------------------------
# IMPORT API ROUTERS
# --------------------------------------------------

from app.routers.author import router as authors_router
from app.routers.books import router as books_router
from app.routers.search import router as search_router
from app.routers.notifications import router as notifications_router
from app.routers.reports import router as reports_router
from app.routers.outbox import router as outbox_router

from app.sharding.router import router as sharding_router
from app.shared_db.router import router as shared_db_router
from app.user_sharding.router import router as user_sharding_router

from app.routers.llm import router as llm_router
from app.routers.genai import router as genai_router

from app.routers.agents import router as agents_router
from app.routers.conversations import router as conversations_router
from app.core.logging_config import setup_logging



setup_logging()


# --------------------------------------------------
# ROOT & HEALTH ENDPOINTS
# --------------------------------------------------

@app.get("/", tags=["Root"])
def root():
    return {
        "message": "Books & Author API is running!"
    }


@app.get("/health", tags=["Health Check"])
def health_check():
    return {
        "status": "healthy"
    }


@app.get("/db-health", tags=["Health Check"])
def db_health_check():
    with Session(engine) as db:
        result = db.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
            "result": result.scalar(),
        }


# --------------------------------------------------
# REGISTER API ROUTERS
# --------------------------------------------------

app.include_router(authors_router)
app.include_router(books_router)
app.include_router(search_router)
app.include_router(notifications_router)
app.include_router(reports_router)
app.include_router(outbox_router)

app.include_router(sharding_router)
app.include_router(shared_db_router)
app.include_router(user_sharding_router)

app.include_router(llm_router)
app.include_router(genai_router)

app.include_router(agents_router)
app.include_router(conversations_router)
app.include_router(mcp_explorer_router)


# --------------------------------------------------
# CUSTOM OPENAPI DOCUMENTATION
# --------------------------------------------------

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version="1.0.0",
        description=(
            "Books and Authors API with MCP Streamable HTTP support."
        ),
        routes=app.routes,
    )

    # --------------------------------------------------
    # MCP STREAMABLE HTTP DOCUMENTATION
    # --------------------------------------------------

    openapi_schema["paths"]["/mcp/"] = {
        "post": {
            "tags": ["MCP Protocol"],
            "summary": "Send an MCP JSON-RPC request",
            "description": (
                "Send JSON-RPC requests to the actual MCP Streamable HTTP "
                "endpoint. Initialize the session first. Use the returned "
                "MCP-Session-Id header for subsequent requests."
            ),
            "parameters": [
                {
                    "name": "MCP-Session-Id",
                    "in": "header",
                    "required": False,
                    "description": "Session ID returned by initialize.",
                    "schema": {
                        "type": "string"
                    },
                },
                {
                    "name": "MCP-Protocol-Version",
                    "in": "header",
                    "required": False,
                    "description": "Negotiated MCP protocol version.",
                    "schema": {
                        "type": "string",
                        "default": "2025-11-25",
                    },
                },
            ],
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "required": [
                                "jsonrpc",
                                "method",
                            ],
                            "properties": {
                                "jsonrpc": {
                                    "type": "string",
                                    "enum": ["2.0"],
                                },
                                "id": {
                                    "oneOf": [
                                        {"type": "string"},
                                        {"type": "integer"},
                                    ]
                                },
                                "method": {
                                    "type": "string",
                                },
                                "params": {
                                    "type": "object",
                                    "additionalProperties": True,
                                },
                            },
                        },
                        "examples": {
                            "initialize": {
                                "summary": "Initialize MCP session",
                                "value": {
                                    "jsonrpc": "2.0",
                                    "id": 1,
                                    "method": "initialize",
                                    "params": {
                                        "protocolVersion": "2025-11-25",
                                        "capabilities": {},
                                        "clientInfo": {
                                            "name": "books-swagger-client",
                                            "version": "1.0.0",
                                        },
                                    },
                                },
                            },
                            "initialized": {
                                "summary": "Complete initialization",
                                "value": {
                                    "jsonrpc": "2.0",
                                    "method": "notifications/initialized",
                                },
                            },
                            "list_tools": {
                                "summary": "Discover MCP tools",
                                "value": {
                                    "jsonrpc": "2.0",
                                    "id": 2,
                                    "method": "tools/list",
                                    "params": {},
                                },
                            },
                            "call_tool": {
                                "summary": "Execute search_books",
                                "value": {
                                    "jsonrpc": "2.0",
                                    "id": 3,
                                    "method": "tools/call",
                                    "params": {
                                        "name": "search_books",
                                        "arguments": {
                                            "page": 1,
                                            "page_size": 10,
                                        },
                                    },
                                },
                            },
                            "list_resources": {
                                "summary": "Discover resources",
                                "value": {
                                    "jsonrpc": "2.0",
                                    "id": 4,
                                    "method": "resources/list",
                                    "params": {},
                                },
                            },
                            "read_resource": {
                                "summary": "Read books catalog",
                                "value": {
                                    "jsonrpc": "2.0",
                                    "id": 5,
                                    "method": "resources/read",
                                    "params": {
                                        "uri": "books://catalog",
                                    },
                                },
                            },
                            "list_prompts": {
                                "summary": "Discover prompts",
                                "value": {
                                    "jsonrpc": "2.0",
                                    "id": 6,
                                    "method": "prompts/list",
                                    "params": {},
                                },
                            },
                            "get_prompt": {
                                "summary": "Get book recommendation prompt",
                                "value": {
                                    "jsonrpc": "2.0",
                                    "id": 7,
                                    "method": "prompts/get",
                                    "params": {
                                        "name": "book_recommendation",
                                        "arguments": {
                                            "user_interest": "Python programming",
                                            "budget": "500",
                                            "preferred_author": "Any",
                                        },
                                    },
                                },
                            },
                        },
                    }
                },
            },
            "responses": {
                "200": {
                    "description": (
                        "MCP response. Depending on server configuration, "
                        "the response is delivered as Server-Sent Events."
                    ),
                    "content": {
                        "text/event-stream": {
                            "schema": {
                                "type": "string",
                            },
                            "example": (
                                'event: message\\ndata: {"jsonrpc":"2.0",'
                                '"id":2,"result":{"tools":[]}}\\n\\n'
                            ),
                        },
                        "application/json": {
                            "schema": {
                                "type": "object",
                            },
                        },
                    },
                },
                "202": {
                    "description": "Notification accepted.",
                },
                "400": {
                    "description": "Invalid MCP request.",
                },
                "404": {
                    "description": "MCP session not found.",
                },
            },
        }
    }

    app.openapi_schema = openapi_schema

    return app.openapi_schema


app.openapi = custom_openapi
