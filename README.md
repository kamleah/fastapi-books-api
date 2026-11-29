<div align="center">

# Books AI Platform

**A full-stack Books & Authors catalogue with keyword search, semantic search, RAG and an AI Book Agent.**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Elasticsearch](https://img.shields.io/badge/Elasticsearch-8.17-005571?logo=elasticsearch&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/tests-28%20passing-brightgreen)

[Quick start](#quick-start) · [Architecture](#architecture) · [Commands](#docker-commands) · [API](#api-reference) · [Testing](#testing) · [Troubleshooting](#troubleshooting)

</div>

---

## Overview

Books AI Platform is a production-style reference project that shows how modern backend and AI pieces fit together. It is heavily commented, so it doubles as a **learning resource**.

| Capability | Technology |
|---|---|
| REST API with validation, pagination, filtering, sorting | FastAPI, Pydantic, SQLAlchemy 2, Alembic |
| Reliable search sync (transactional outbox, retries, dead letters) | PostgreSQL + background worker |
| Keyword search (typo tolerant) and vector search | Elasticsearch 8 |
| Chat, summaries, structured output, RAG, embeddings | Google Gemini |
| Conversational **Book Agent** with persistent memory and streaming | LangGraph, MCP, Server-Sent Events |
| JWT authentication (Argon2 password hashing) | python-jose, argon2-cffi |
| Modern UI: chat, CRUD tables, AI tools, dark mode | Next.js App Router, React 19, Tailwind CSS 4 |
| Async jobs and events | RabbitMQ (CSV reports), Kafka (notifications) |
| Learning modules | Database sharding, shared database, user sharding |

## Architecture

```mermaid
flowchart TB
    user([Browser])

    subgraph FE["books-chat-ui - Next.js :3000"]
        pages["Pages and components"]
        proxy["Server routes: API proxy,<br/>login cookie, SSE proxy"]
    end

    subgraph BE["api - FastAPI :8000"]
        rest["REST: books, authors,<br/>search, reports, users"]
        genai["GenAI: chat, RAG,<br/>semantic search"]
        agent["Book Agent<br/>LangGraph"]
        mcp["MCP server /mcp"]
    end

    pg[("PostgreSQL")]
    es[("Elasticsearch")]
    gemini(["Gemini API"])
    rmq{{"RabbitMQ"}}
    kafka{{"Kafka"}}

    subgraph W["Workers"]
        ow["outbox-worker"]
        rw["report-worker"]
        ew["email-worker"]
    end

    user --> pages --> proxy
    proxy -->|"Bearer JWT from HTTP-only cookie"| rest
    proxy --> genai
    proxy -->|"SSE stream"| agent
    rest --> pg
    rest --> es
    genai --> es
    genai --> gemini
    agent --> gemini
    agent -->|"tool calls"| mcp --> pg
    pg -. "outbox_events" .-> ow --> es
    rest --> rmq --> rw --> pg
    rest --> kafka --> ew
```

**Backend layering** - every feature follows the same path:

```mermaid
flowchart LR
    A([HTTP]) --> B["Router<br/>validate + HTTP errors"] --> C["Service<br/>business rules + transactions"] --> D["Repository<br/>SQL only"] --> E["Model"] --> F[("PostgreSQL")]
```

**Create-a-book flow** (transactional outbox keeps search consistent even if Elasticsearch is down):

```mermaid
sequenceDiagram
    actor C as Client
    participant API as FastAPI
    participant DB as PostgreSQL
    participant W as outbox-worker
    participant ES as Elasticsearch
    C->>API: POST /api/v1/books
    rect rgb(235, 245, 255)
    API->>DB: INSERT book + INSERT outbox_event (one transaction)
    end
    API-->>C: 201 Created
    loop every 5 s
        W->>DB: read pending events
        W->>ES: update keyword + vector index
        W->>DB: mark processed (or retry with back-off)
    end
```

The complete set of diagrams (data model, login and proxy, RAG, Book Agent with MCP and SSE, report jobs, Kafka notifications, container start-up order, design decisions) is in **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

## Quick start

**Requirements:** Docker Desktop with Compose v2 (give it **6 GB RAM or more**; the stack runs ~18 containers) and a free [Gemini API key](https://aistudio.google.com/apikey).

```bash
# 1. Configure
cp .env.example .env
#    edit .env -> set JWT_SECRET_KEY, ADMIN_API_KEY, GEMINI_API_KEY
#    (generate secrets with:  openssl rand -hex 32)

# 2. Build backend + frontend + workers and start everything
docker compose up --build -d

# 3. Wait until it is healthy (the one-time db-init job must show "Exited (0)")
docker compose ps
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| API docs (Swagger UI) | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |
| RabbitMQ management | http://localhost:15672 (user `appuser`) |
| Elasticsearch | http://localhost:9200 |

The `db-init` service creates every table automatically (Alembic migrations plus shard and user tables), so no manual migration is needed.

### First run

```bash
# Create a user (needed for login and the Book Agent)
curl -X POST http://localhost:8000/api/users/register \
  -H "Content-Type: application/json" \
  -d '{"email":"me@example.com","password":"StrongPass123","full_name":"Me Learner"}'

# Load 100 sample authors and books (run once)
docker compose exec -T api python - < seed_100.py

# Build the keyword index and the semantic (vector) index
docker compose exec api python -m scripts.reindex_books
curl -X POST http://localhost:8000/genai/books/index-embeddings
```

Open http://localhost:3000/login, sign in, then try **Books**, **Search**, **AI Tools -> Ask Your Library (RAG)** and the chat on the home page.

> Books you create later through the API or UI are indexed automatically by the outbox worker. The commands above are only needed for data inserted directly into the database, such as the seed script.

A `Makefile` wraps the common commands: run `make help`.

## Docker commands

All commands run from the repository root.

| Goal | Command |
|---|---|
| Build **everything** (backend, frontend, workers) | `docker compose build` |
| Build **only the backend** | `docker compose build api` |
| Build **only the frontend** | `docker compose build books-chat-ui` |
| Build and start everything | `docker compose up --build -d` |
| Rebuild without cache | `docker compose build --no-cache` |
| Frontend with hot reload | `docker compose -f docker-compose.yml -f docker-compose.frontend.yml up --build -d` |
| Show status | `docker compose ps` |
| Follow logs | `docker compose logs -f api` / `books-chat-ui` / `outbox-worker` |
| Shell in the backend | `docker compose exec api bash` |
| Stop (keep data) | `docker compose down` |
| Stop and **delete all data** | `docker compose down -v` |

Without Compose:

```bash
docker build -t books-api -f Dockerfile .
docker build -t books-ui  -f frontend/Dockerfile.prod ./frontend
```

Database migrations after changing a model:

```bash
docker compose exec api alembic revision --autogenerate -m "describe the change"
docker compose exec api alembic upgrade head
```

## Configuration

Copy `.env.example` to `.env`. Never commit `.env`.

| Variable | Required | Purpose |
|---|---|---|
| `JWT_SECRET_KEY` | **yes** | Signs login tokens. The API refuses to start without it. |
| `ADMIN_API_KEY` | **yes** | Protects admin endpoints (`/api/v1/admin/outbox`). Compose refuses to start without it. |
| `GEMINI_API_KEY` | for AI features | Google Gemini access (chat, RAG, embeddings, agent). |
| `GEMINI_MODEL` | no | Chat model for the whole app. Default `gemini-2.5-flash`. |
| `GEMINI_EMBEDDING_MODEL` | no | Embedding model. Default `gemini-embedding-001` (3072 dimensions). |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | no | Token lifetime. Default 30. |
| `RABBITMQ_PASSWORD` | no | Shared by RabbitMQ, the API and the report worker. Default `devpassword`. |
| `LOG_LEVEL` | no | `DEBUG`, `INFO`, `WARNING`, `ERROR`. |

Frontend variables (set by Compose; for local runs copy `frontend/.env.example` to `frontend/.env.local`):

| Variable | Purpose |
|---|---|
| `FASTAPI_BASE_URL` | Where the Next.js **server** reaches the API. Inside Compose it is `http://api:8000`. Never use `localhost` inside a container. |
| `FASTAPI_LOGIN_PATH` | Login endpoint, default `/api/users/login`. |

## API reference

Interactive documentation: http://localhost:8000/docs

| Area | Method and path | Auth |
|---|---|---|
| Books | `GET, POST /api/v1/books` - `GET, PATCH, DELETE /api/v1/books/{id}` | public |
| Authors | `GET, POST /api/v1/authors` - `GET, PATCH, DELETE /api/v1/authors/{id}` | public |
| Keyword search | `GET /api/v1/search?q=` | public |
| Semantic search | `GET /genai/semantic-search?q=` | public |
| RAG | `POST /genai/rag` `{"question": "..."}` | public |
| Summaries | `POST /genai/summarize`, `GET /genai/books/{id}/summary`, `GET /genai/books/{id}/structured-analysis` | public |
| Index embeddings | `POST /genai/books/index-embeddings` | public |
| Reports | `POST /api/v1/reports/books` -> `GET /api/v1/reports/{job}` -> `GET /api/v1/reports/{job}/download` | public |
| Users | `POST /api/users/register`, `POST /api/users/login`, `GET, PATCH, DELETE /api/users/me` | JWT for `/me` |
| Book Agent | `POST /api/v1/agents/book/chat`, `POST /api/v1/agents/book/chat/stream` (SSE) | **JWT** |
| Conversations | `GET, POST /api/v1/conversations`, `/{id}`, `/{id}/messages` | **JWT** |
| MCP | `POST /mcp/` | **JWT** |
| Outbox admin | `GET /api/v1/admin/outbox/dead-letters`, `POST /api/v1/admin/outbox/{id}/retry` | `X-Admin-API-Key` |
| Health | `GET /health`, `GET /db-health` | public |

Example: log in, then talk to the agent.

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/users/login \
  -H "Content-Type: application/json" \
  -d '{"email":"me@example.com","password":"StrongPass123"}' \
  | python -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl -N -X POST http://localhost:8000/api/v1/agents/book/chat/stream \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"message":"Find books under 150"}'
```

Example: export a CSV report in the background.

```bash
JOB=$(curl -s -X POST http://localhost:8000/api/v1/reports/books | python -c "import sys,json; print(json.load(sys.stdin)['id'])")
curl -s http://localhost:8000/api/v1/reports/$JOB                          # queued -> processing -> completed
curl -o books.csv http://localhost:8000/api/v1/reports/$JOB/download
```

## Testing

The backend tests use an in-memory SQLite database, so they need **no Docker, no API keys and no network**.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest
```

They cover the book and author APIs (validation, pagination, filters, sorting, outbox events, description persistence), report jobs (queueing, failure handling, path-traversal protection), Kafka notifications, the retry back-off and model configuration. GitHub Actions (`.github/workflows/ci.yml`) also builds the frontend and validates the Compose files.

## Project structure

```text
.
├── app/                         FastAPI backend
│   ├── main.py                  START HERE - app, middleware, routers, lifespan
│   ├── core/                    config, DB session, Elasticsearch client, events, logging
│   ├── models/                  SQLAlchemy tables
│   ├── schemas/                 Pydantic request / response shapes
│   ├── repositories/            SQL only
│   ├── services/                business rules, search, Gemini, reports, notifications
│   │   └── genai/               embeddings, semantic search, RAG, structured output
│   ├── routers/                 HTTP endpoints
│   ├── workers/outbox_worker.py DB -> Elasticsearch sync with retries
│   ├── agents/                  LangGraph Book Agent (prompts, tools, model)
│   ├── mcp_server/              MCP tools, resources, prompts + JWT middleware
│   └── sharding/ shared_db/ user_sharding/   learning modules (user_sharding also owns login)
├── alembic/                     database migrations
├── worker/                      RabbitMQ report worker, Kafka email worker
├── scripts/                     maintenance scripts (reindex)
├── tests/                       pytest suite
├── frontend/                    Next.js app (layout.jsx is the entry point)
│   └── app/{lib,hooks,components,api}/
├── docs/ARCHITECTURE.md         all diagrams and design decisions
├── k8s/                         sample Kubernetes manifests (API + Postgres only)
├── docker-compose.yml           full stack
├── docker-compose.frontend.yml  frontend hot-reload override
├── Dockerfile                   backend image
├── Makefile                     shortcuts (make help)
└── .env.example                 configuration template
```

### Suggested reading order

1. `app/main.py`, then `app/models/book.py` and `app/schemas/book.py`.
2. One feature through every layer: `repositories/book.py` -> `services/book.py` -> `routers/books.py`.
3. `models/outbox_event.py` and `workers/outbox_worker.py` (reliable background work).
4. `services/search.py`, then `services/genai/` (embeddings -> semantic search -> RAG).
5. `user_sharding/auth.py` (JWT), `mcp_server/server.py` and `agents/` (MCP + LangGraph).
6. Frontend: `layout.jsx` -> `lib/api.js` -> `api/backend/[...path]/route.js` -> `hooks/useResource.js` -> `components/resources/ResourceManager.jsx`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `JWT_SECRET_KEY environment variable is not configured` | Set it in `.env`, then `docker compose up -d`. |
| `Set ADMIN_API_KEY in .env` | Set `ADMIN_API_KEY` in `.env`. |
| `api` waits forever / `db-init` failed | `docker compose logs db-init`. Fix the error and run `docker compose up -d` again (it is safe to repeat). |
| Login fails with "relation users does not exist" | `db-init` did not finish. Run `docker compose run --rm db-init`. |
| Containers restart or Docker is slow | Raise Docker Desktop memory to 6 GB or more. Elasticsearch needs about 1 GB alone. |
| Frontend: "Could not connect to the FastAPI backend" | Check `docker compose ps`. Inside Compose the host is `api`, never `localhost`. |
| Semantic search / RAG returns nothing | Run the two index commands in [First run](#first-run) and check `GEMINI_API_KEY`. |
| Dead-lettered outbox events | Open **Operations** in the UI (or `GET /api/v1/admin/outbox/dead-letters`), fix the cause (often a missing Gemini key), then retry. |
| Port already in use | Stop the other program or change the left side of the `ports:` mapping. |
| Start from scratch | `docker compose down -v && docker compose up --build -d` (deletes data). |

## Security notes

- Only the agent, conversations, MCP and `/api/users/me` endpoints require a JWT. The catalogue, search and `/genai` endpoints are **public** by design for this learning project; add `Depends(get_current_user)` before exposing them.
- The JWT lives in an HTTP-only cookie and is attached by the Next.js server, so browser JavaScript never sees it.
- Passwords are hashed with Argon2. Database passwords in `docker-compose.yml` are **development defaults**: replace them, and enable Elasticsearch security, before any real deployment.
- Restrict `origins` in `app/main.py` to your real frontend domain.
- The API image runs without `--reload`; `docker-compose.yml` adds it for local development only.

## Roadmap

- Require authentication on write endpoints and add roles.
- Add pagination and filters to the conversation list in the UI.
- Replace the fake e-mail worker with a real provider.
- Add end-to-end tests (Playwright) and frontend unit tests.
- Add a production Compose profile (managed Postgres and Elasticsearch, secrets management).

## License

No license has been chosen yet. Add a `LICENSE` file before publishing; until then all rights are reserved by the author.
