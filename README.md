# Books AI Platform

A full-stack book and author management platform built with **FastAPI, PostgreSQL, MCP, LangGraph, Gemini, and Next.js**. The project combines a REST API, an MCP server for structured book-catalog operations, and a conversational Book Agent with persistent conversation state and Server-Sent Events (SSE) streaming.

> **Project status:** This repository brings together a working Books & Authors API, an authenticated MCP integration, and a LangGraph-based Book Agent. Some infrastructure modules (such as event brokers, report workers, search, and sharding examples) are learning/extension components and should be validated independently before production use.

## Suggested GitHub repository name

**`books-ai-platform`**

Suggested repository description:

> Full-stack Books & Authors platform with FastAPI, PostgreSQL, MCP tools, a LangGraph + Gemini AI Book Agent, SSE chat streaming, and a Next.js frontend.

Suggested GitHub topics:

`fastapi` `python` `postgresql` `langgraph` `langchain` `model-context-protocol` `mcp` `gemini` `nextjs` `react` `docker-compose` `ai-agent` `sse`

---

## Contents

- [Highlights](#highlights)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Repository structure](#repository-structure)
- [Prerequisites](#prerequisites)
- [Configuration](#configuration)
- [Run with Docker Compose](#run-with-docker-compose)
- [Run the backend locally](#run-the-backend-locally)
- [Run the frontend locally](#run-the-frontend-locally)
- [API overview](#api-overview)
- [Book Agent and conversation memory](#book-agent-and-conversation-memory)
- [MCP integration](#mcp-integration)
- [Database migrations](#database-migrations)
- [Useful Docker commands](#useful-docker-commands)
- [Troubleshooting](#troubleshooting)
- [Security notes](#security-notes)
- [Roadmap](#roadmap)

## Highlights

### Books & Authors REST API
- FastAPI application with modular routers, schemas, services, repositories, and SQLAlchemy models.
- Book and author operations with request validation and pagination.
- PostgreSQL persistence and Alembic database migrations.
- JWT-based authentication components are included in the project.

### MCP server
- Exposes book-catalog capabilities as Model Context Protocol tools.
- Provides tools for catalog search, retrieving books, listing authors, and author operations.
- Includes operational tools such as MCP ping and database connectivity checks.
- Includes examples for progress reporting, cancellation, notifications, resources, client roots, and MCP sampling.

### AI Book Agent
- LangGraph ReAct agent powered by a Gemini chat model.
- Uses MCP tools to retrieve book-catalog information.
- Authenticated requests use the caller's access token when accessing protected backend capabilities.
- PostgreSQL-backed LangGraph checkpoints preserve conversation context across requests.
- Conversation ownership and archived-conversation checks are enforced by the conversation API flow.
- Supports regular JSON chat and progressive SSE token streaming.

### Next.js frontend
- Existing Next.js App Router application for the Books AI experience.
- Login and session routes are included.
- Book Agent chat UI supports streaming responses through a Next.js API route.
- Frontend server-side API proxy communicates with the FastAPI service.

### Additional backend learning modules
The codebase also contains modules for Elasticsearch search, Gemini-powered generation and retrieval, Redis, Kafka notification scaffolding, RabbitMQ report processing, transactional outbox processing, and shared/user-sharding examples. Treat these as independently testable modules rather than assuming every optional integration is enabled in every deployment.

## Architecture

```mermaid
flowchart TD
    U[User / Browser] --> FE[Next.js Frontend]
    FE -->|Login / API proxy / SSE| API[FastAPI REST API]
    API --> AUTH[JWT Authentication]
    API --> DB[(PostgreSQL)]
    API --> CONV[Conversation Service]
    CONV --> CP[(PostgreSQL LangGraph Checkpoints)]
    API --> AGENT[LangGraph Book Agent]
    AGENT --> GEMINI[Gemini Model]
    AGENT --> MCP[MCP Client]
    MCP --> MCPS[MCP Server]
    MCPS --> BOOKS[Book & Author Services]
    BOOKS --> DB
```

### Chat request flow

1. The user signs in through the frontend.
2. The frontend sends an authenticated chat request to the FastAPI streaming endpoint.
3. FastAPI validates the user and conversation access.
4. The LangGraph Book Agent receives the message and uses the Gemini model.
5. When catalog information is needed, the agent invokes the available MCP tools.
6. Conversation state is stored through the PostgreSQL checkpointer.
7. The API streams text chunks to the frontend using Server-Sent Events.

## Technology stack

| Area | Technologies |
|---|---|
| Backend API | Python, FastAPI, Uvicorn |
| ORM / database | SQLAlchemy, PostgreSQL, Psycopg |
| Migrations | Alembic |
| Authentication | JWT components, Argon2 password hashing |
| AI model | Google Gemini |
| Agent orchestration | LangChain, LangGraph |
| Tool integration | Model Context Protocol (MCP) |
| Agent persistence | LangGraph PostgreSQL checkpointer |
| Frontend | Next.js App Router, React |
| Streaming | Server-Sent Events (SSE) |
| Infrastructure | Docker, Docker Compose |
| Optional modules | Elasticsearch, Redis, Kafka, RabbitMQ |

The exact package versions are defined in the backend dependency files and frontend `package.json`.

## Repository structure

The main folders are organized around backend responsibilities and the frontend application. The exact contents may evolve as the project develops.

```text
.
├── app/
│   ├── agents/
│   │   ├── book/              # Book Agent, prompt, and MCP-backed tools
│   │   └── llm/               # Gemini model configuration
│   ├── core/                  # Settings, database, and shared infrastructure
│   ├── mcp_client/            # MCP client integration and test client
│   ├── mcp_server/            # MCP server and authentication middleware
│   ├── models/                # SQLAlchemy models
│   ├── repositories/          # Database access layer
│   ├── routers/               # FastAPI route modules
│   ├── schemas/               # Pydantic request/response schemas
│   ├── services/              # Business logic and conversation services
│   └── main.py                # FastAPI application entry point
├── alembic/                   # Database migration scripts
├── frontend/                  # Next.js frontend
├── scripts/                   # Project scripts
├── worker/                    # Background worker modules, if present
├── reports/                   # Generated report output, if configured
├── docker-compose.yml         # Main Docker Compose configuration
├── Dockerfile                 # Backend image
├── requirements.txt           # Python dependencies (if used by this checkout)
└── README.md
```

> The tree is representative of the current application layout. Keep it synchronized with the actual files when adding or moving modules.

## Prerequisites

For the Docker-based setup:

- Docker Desktop with Docker Compose v2.
- A Google Gemini API key for AI chat.
- Environment values for the database, JWT signing, and any enabled optional services.

For local development:

- Python version compatible with the backend dependencies (the current development environment has used Python 3.13).
- Node.js version compatible with the frontend package.
- PostgreSQL, unless using the Compose database service.

## Configuration

Create a local environment file from the example if one exists:

```bash
cp .env.example .env
```

If your checkout does not contain `.env.example`, create `.env` and configure the variables expected by `app/core/config.py` and `docker-compose.yml`.

At minimum, review these settings:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Main PostgreSQL connection string |
| `JWT_SECRET_KEY` | Secret used to sign/verify JWTs |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | JWT access-token lifetime |
| `GEMINI_API_KEY` | Google Gemini API key |
| `GEMINI_MODEL` | Gemini model name |
| `ADMIN_API_KEY` | Admin API key required by the Compose configuration |
| `RABBITMQ_PASSWORD` | RabbitMQ password if the report-worker services are enabled |
| `FASTAPI_BASE_URL` | Backend URL used by the Next.js server |

Example values for a local Docker Compose environment (replace secrets before use):

```dotenv
ADMIN_API_KEY=replace-with-a-long-random-value
JWT_SECRET_KEY=replace-with-a-long-random-signing-secret
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30

GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-3.5-flash-lite

RABBITMQ_PASSWORD=replace-this-password
FASTAPI_BASE_URL=http://api:8000
```

Do not commit `.env`, API keys, database passwords, access tokens, or other secrets. The example above is illustrative; use the variable names and defaults required by your checked-out configuration.

## Run with Docker Compose

Run these commands from the repository root (the directory containing `docker-compose.yml`).

### 1. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and provide the required values. In particular, the Compose configuration requires `ADMIN_API_KEY`; set `JWT_SECRET_KEY` and `GEMINI_API_KEY` as appropriate for authentication and AI features.

### 2. Build and start the complete application with one command

Make sure the root `docker-compose.yml` defines both the backend service (`api`) and the frontend service (`books-chat-ui`). The frontend should use `./frontend` as its build context and `Dockerfile.prod` as its Dockerfile, and both services must share the same Compose network.

From the repository root, run:

```bash
docker compose up --build -d
```

This single command builds the images for all services in the Compose file that have a `build` configuration (including the FastAPI backend and Next.js frontend) and starts the services in the background. Services that use prebuilt images are pulled as needed; they are not built locally.

Useful alternatives:

```bash
# Build all services without starting them
docker compose build

# Build all services without using the build cache
docker compose build --no-cache

# Start the already-built services
docker compose up -d
```

The main Compose stack may also include supporting infrastructure such as PostgreSQL, Redis, Kafka, Elasticsearch, RabbitMQ, and worker services. This can consume substantial memory and CPU.

### 3. Check service status and logs

```bash
docker compose ps
docker compose logs -f api
```

### 4. Open the API

- API root: `http://localhost:8000/`
- Health check: `http://localhost:8000/health`
- Database health: `http://localhost:8000/db-health`
- Swagger UI: `http://localhost:8000/docs`
- OpenAPI schema: `http://localhost:8000/openapi.json`

### 5. Start the frontend

The root Compose file should define the frontend service if you want to run the full stack together. The frontend service should use the production Dockerfile:

```yaml
services:
  books-chat-ui:
    build:
      context: ./frontend
      dockerfile: Dockerfile.prod
    container_name: books-chat-ui
    ports:
      - "3000:3000"
    environment:
      NODE_ENV: production
      NEXT_TELEMETRY_DISABLED: "1"
      FASTAPI_BASE_URL: http://api:8000
      FASTAPI_LOGIN_PATH: /api/users/login
    depends_on:
      api:
        condition: service_started
    restart: unless-stopped
```

Ensure the frontend and API are in the same Compose project/network. Do not mount the frontend source directory as a volume in the production service; bind mounts are for development. When both services are defined in the root Compose file, use the single full-stack command above (`docker compose up --build -d`) to build and start the backend and frontend together.

Frontend: `http://localhost:3000`

If the frontend is managed in a separate Compose project, it will not automatically resolve `api` by service name. Attach both projects to a shared Docker network or configure a reachable backend URL.

## Run the backend locally

These commands assume PostgreSQL is available and `DATABASE_URL` is configured.

```bash
python -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Apply migrations:

```bash
alembic upgrade head
```

Start the API:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Then open `http://localhost:8000/docs`.

> If the project has multiple requirements files or a dedicated dependency group for the LangGraph agent, install the dependency set used by your current checkout. Do not assume an older `requirements.txt` includes every recently added agent dependency.

## Run the frontend locally

```bash
cd frontend
npm install
```

Create `frontend/.env.local`:

```dotenv
FASTAPI_BASE_URL=http://localhost:8000
FASTAPI_LOGIN_PATH=/api/users/login
```

Start the development server:

```bash
npm run dev
```

Open `http://localhost:3000`.

For a production build outside Docker:

```bash
npm run build
npm run start
```

The production Dockerfile uses Next.js standalone output. Confirm `output: "standalone"` is configured in `next.config.mjs`.

## API overview

The API includes health checks, book and author routes, AI-related routes, and MCP integration routes. Use the live OpenAPI document at `/docs` or `/openapi.json` as the source of truth for the exact route list and request schemas.

### Book Agent endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/v1/agents/book/chat` | Send a message and receive a regular JSON response |
| `POST` | `/api/v1/agents/book/chat/stream` | Receive the Book Agent response as SSE events |

The streaming endpoint emits events with these event names:

- `conversation` — conversation metadata.
- `token` — incremental text content.
- `done` — completion event.
- `error` — generic stream error event.

Both Book Agent endpoints require authentication. The stream endpoint uses the same conversation context and persistence flow as the regular chat endpoint.

### Health endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | API process health |
| `GET` | `/db-health` | Database connectivity check |

### Authentication

Use the authentication endpoint configured by your application (the frontend integration currently expects `/api/users/login`). Obtain a valid access token before calling protected API or agent endpoints.

Example request shape for the streaming endpoint:

```bash
curl -N -X POST "http://localhost:8000/api/v1/agents/book/chat/stream" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  -d '{
    "message": "Find books under 200",
    "conversation_id": "YOUR_CONVERSATION_ID"
  }'
```

Use the request schema shown in `/docs` for the exact required fields and formats. Do not commit or share a real bearer token.

## Book Agent and conversation memory

The Book Agent is implemented with LangGraph's ReAct agent pattern and a Gemini chat model. The agent receives read-only catalog tools through the MCP integration in its configured tool set.

Conversation continuity is backed by a PostgreSQL LangGraph checkpointer. A thread identifier associates messages with the appropriate conversation and user context. The conversation service checks ownership and archived status before processing a chat request.

The current implementation supports:
- Multi-turn conversation context.
- PostgreSQL-backed checkpoint persistence.
- Regular request/response chat.
- Incremental text streaming over SSE.
- Cancellation handling when an SSE client disconnects.

The current implementation should not be described as having autonomous long-term memory, a vector memory store, or multi-agent supervisor orchestration unless those capabilities are added separately.

## MCP integration

The Model Context Protocol server exposes structured tools and resources for working with the book catalog. The tool inventory captured during development includes:

- `ping`
- `database_config_check`
- `database_ping`
- `search_books`
- `get_book`
- `list_authors`
- `create_author`
- `update_author`
- `delete_author`
- `get_author`
- `process_books_with_progress`
- `update_book`
- `register_featured_resource`
- `get_client_roots`
- `recommend_books_with_sampling`
- `collect_book_preferences`

The exact tools available to the AI Book Agent may be a narrower, read-only subset. Do not assume every MCP server tool is exposed to the agent. The MCP server also exposes catalog resources such as `books://catalog` and `authors://list` in the inspected development configuration.

MCP operations and authorization depend on the server configuration and the authenticated user context.

## Database migrations

Alembic migration files are stored under `alembic/`.

Check the current database revision:

```bash
alembic current
```

View migration history:

```bash
alembic history
```

Apply migrations:

```bash
alembic upgrade head
```

Before applying schema changes to a database with valuable data, take a backup. Do not modify migrations that have already been applied in shared environments; create a new migration instead.

## Useful Docker commands

```bash
# Build all services
docker compose build

# Start services in the background
docker compose up -d

# List services
docker compose ps

# Follow API logs
docker compose logs -f api

# Follow frontend logs
docker compose logs -f books-chat-ui

# Restart one service
docker compose restart api

# Stop services without deleting named volumes
docker compose down
```

`docker compose down` preserves named volumes. Avoid `docker compose down -v` unless you intentionally want to delete persisted database and service data.

## Troubleshooting

### Frontend cannot connect to FastAPI

- When both services are in the same Compose project, use `FASTAPI_BASE_URL=http://api:8000`.
- From a browser or host machine, use `http://localhost:8000` for a host-published API.
- A container's `localhost` refers to that same container, not another service.
- Confirm both services share a Docker network and that the API service is named `api`.

### Agent endpoint returns `401 Unauthorized`

- Sign in and obtain a fresh access token.
- Send it as `Authorization: Bearer <access-token>`.
- Confirm the frontend session/API proxy forwards the access token to FastAPI.
- Never paste tokens into public issue reports.

### Agent endpoint returns `409 Conflict`

The conversation may be archived. Use the application's unarchive flow or create a new conversation, then retry.

### Gemini request fails

- Confirm `GEMINI_API_KEY` is present in the API container environment.
- Verify the configured model is available to your Google AI account.
- Check provider quotas and rate limits.
- Review API logs for the upstream error.

### Database connection fails

- Confirm PostgreSQL is healthy and `DATABASE_URL` uses the correct service hostname and port.
- Inside Docker Compose, use the database service name and container port (normally `postgres:5432`), not `localhost`.
- Check migrations and database logs.

### Production frontend build fails

- Confirm `frontend/next.config.mjs` includes `output: "standalone"`.
- Confirm `frontend/Dockerfile.prod` copies `.next/standalone` and `.next/static`.
- Inspect the first actual Next.js build error in the build output.

## Security notes

- Never commit `.env` files, API keys, JWT secrets, passwords, private keys, or access tokens.
- Replace all development credentials before deploying.
- Use HTTPS/TLS in production.
- Restrict CORS origins to trusted frontend domains.
- Review authorization for every protected route and MCP operation.
- Avoid logging credentials or personal data.
- Use managed secrets or Docker secrets in deployed environments.
- Back up PostgreSQL data and test migrations before production rollout.
- Review broker authentication, network exposure, and worker retry behavior before enabling optional infrastructure services.

## Roadmap

Potential next improvements:

- Add automated unit, integration, and end-to-end tests for the REST API, MCP tools, agent, and frontend.
- Add CI workflows for linting, tests, and Docker image builds.
- Add structured tracing and metrics for agent runs and tool calls.
- Improve stream reconnection and interrupted-run recovery.
- Add rate limiting and request quotas for AI endpoints.
- Document and validate each optional worker and infrastructure integration independently.
- Add deployment guidance for a production hosting environment.

---

## Contributing

1. Fork the repository.
2. Create a feature branch.
3. Keep changes focused and include tests where practical.
4. Run relevant checks locally.
5. Open a pull request describing the change and how it was tested.

## License

Choose and add a license before publishing this repository. Until a license is added, do not assume others have permission to reuse, distribute, or modify the code.
