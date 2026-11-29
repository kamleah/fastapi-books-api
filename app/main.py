
"""Application entry point: builds the FastAPI app and wires everything together.

Start here when you are learning the project. Reading order for this file:
  1. Imports + configuration (CORS origins, MCP app)
  2. `lifespan`  - code that runs once on startup/shutdown
  3. `app = FastAPI(...)` and its middleware
  4. Router registration - every URL the API serves comes from a router
  5. Health endpoints and the custom OpenAPI (Swagger) documentation

How a normal request flows through the code (the "layered" pattern):
  HTTP request -> router (app/routers) -> service (app/services)
               -> repository (app/repositories) -> SQLAlchemy model -> PostgreSQL

Run it:   uvicorn app.main:app --reload      (Docker does this for you)
Explore:  http://localhost:8000/docs         (interactive Swagger UI)
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from sqlalchemy import text
from sqlalchemy.orm import Session

# Importing config loads the .env file. It must happen before anything else reads os.environ.
# Load environment/configuration early, before importing routers.
from app.core.config import DATABASE_URL  # noqa: F401
# `engine` is the shared SQLAlchemy connection pool (see app/core/database.py).
from app.core.database import engine

# MCP authentication middleware.
# MCP = Model Context Protocol. It lets AI agents call our book/author functions as
# 'tools'. The middleware below protects it with JWT login.
from app.mcp_server.auth_middleware import MCPJWTAuthMiddleware

# Import models so SQLAlchemy knows about them.
# Importing the models registers their tables with SQLAlchemy's metadata (needed by
# Alembic migrations).
from app.models import Author, Book

# MCP server instance.
from app.mcp_server.server import mcp

# MCP Explorer router.
from app.routers.mcp_explorer import router as mcp_explorer_router

# LangGraph 'checkpointer': saves AI chat memory in PostgreSQL so a conversation can
# continue later.
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.core.checkpointer import create_checkpoint_pool

# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

# CORS: browsers block pages from one origin (e.g. localhost:3000) calling an API on
# another (localhost:8000) unless the API allows it. These are the frontend origins we
# trust. Add your production domain here.
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

# --------------------------------------------------
# MCP HTTP APPLICATION
# --------------------------------------------------

# Create the MCP server as an ASGI app that speaks 'Streamable HTTP'. We mount it at
# /mcp further down.
mcp_http_app = mcp.streamable_http_app(
    streamable_http_path="/",
    json_response=False,
)

# Retrieve the session manager created by streamable_http_app().
# The MCP session manager must be started and stopped with the app, which is why it is
# used inside `lifespan`.
mcp_session_manager = mcp.session_manager


# --------------------------------------------------
# APPLICATION LIFESPAN
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage MCP and LangGraph PostgreSQL lifecycles."""

    # 1) Start MCP. Everything inside this block runs while the app is serving requests.
    async with mcp_session_manager.run():
        # 2) Create a Postgres connection pool for LangGraph's chat memory.
        pool = create_checkpoint_pool()
        checkpoint_connection = None

        try:
            await pool.open(wait=True)

            # Keep this connection checked out for the saver lifetime.
            checkpoint_connection = await pool.getconn()

            # 3) `setup()` creates the checkpoint tables if they do not exist yet.
            checkpointer = AsyncPostgresSaver(checkpoint_connection)
            await checkpointer.setup()

            # Store on `app.state` so any request handler can reach it via `request.app.state`.
            app.state.langgraph_checkpointer = checkpointer
            app.state.checkpoint_pool = pool

            # `yield` marks the boundary: code above = startup, code below (finally) = shutdown.
            yield

        finally:
            if checkpoint_connection is not None:
                await pool.putconn(checkpoint_connection)

            await pool.close()


# --------------------------------------------------
# MAIN FASTAPI APPLICATION
# --------------------------------------------------

# The FastAPI application object. `uvicorn app.main:app` looks for exactly this name.
app = FastAPI(
    title="Books & Authors API",
    lifespan=lifespan,
)


# --------------------------------------------------
# MAIN APPLICATION CORS MIDDLEWARE
# --------------------------------------------------

# Middleware wraps every request/response. CORSMiddleware adds the headers browsers
# need for cross-origin calls.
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

# Wrap the MCP app so every call must carry a valid JWT (Authorization: Bearer <token>).
authenticated_mcp_app = MCPJWTAuthMiddleware(mcp_http_app)

# `mount` attaches a whole sub-application under a URL prefix: everything at /mcp/* is handled by the MCP app.
app.mount(
    "/mcp",
    authenticated_mcp_app,
)


# --------------------------------------------------
# IMPORT API ROUTERS
# --------------------------------------------------

# Each file in app/routers defines an APIRouter (a group of endpoints). We import them
# all here and register them below.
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



# Configure Python logging (format + level from the LOG_LEVEL env var).
setup_logging()


# --------------------------------------------------
# ROOT & HEALTH ENDPOINTS
# --------------------------------------------------

@app.get("/", tags=["Root"])
def root():
    """Smoke test: returns a friendly message if the API process is up."""
    return {
        "message": "Books & Author API is running!"
    }


@app.get("/health", tags=["Health Check"])
def health_check():
    """Liveness probe. Docker/Kubernetes can call this to see if the process is alive."""
    return {
        "status": "healthy"
    }


@app.get("/db-health", tags=["Health Check"])
def db_health_check():
    """Readiness probe: opens a database session and runs `SELECT 1` to prove PostgreSQL is reachable."""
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

# Register routers. Until a router is included here, its endpoints do not exist.
app.include_router(authors_router)
# Core CRUD for books  -> /api/v1/books
app.include_router(books_router)
# Elasticsearch keyword search -> /api/v1/search
app.include_router(search_router)
# Learning/extension modules below: notifications, reports, outbox admin, sharding examples.
app.include_router(notifications_router)
app.include_router(reports_router)
app.include_router(outbox_router)

app.include_router(sharding_router)
app.include_router(shared_db_router)
app.include_router(user_sharding_router)

# Gemini endpoints: plain chat + streaming (/llm) and RAG/semantic search/summaries (/genai).
app.include_router(llm_router)
app.include_router(genai_router)

# LangGraph Book Agent chat (/api/v1/agents) and saved conversations (/api/v1/conversations).
app.include_router(agents_router)
app.include_router(conversations_router)
app.include_router(mcp_explorer_router)


# --------------------------------------------------
# CUSTOM OPENAPI DOCUMENTATION
# --------------------------------------------------

def custom_openapi():
    """Build the OpenAPI schema (the JSON behind /docs) and add the MCP endpoint to it.

    FastAPI generates docs for normal routes automatically. The MCP server is
    mounted as a separate ASGI app, so FastAPI cannot see it. We add the `/mcp/`
    documentation by hand here so it shows up in Swagger. The result is cached
    in `app.openapi_schema` so it is only built once.
    """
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


# Tell FastAPI to use our function instead of its default schema generator.
app.openapi = custom_openapi
