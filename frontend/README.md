# Books AI Assistant — Next.js frontend

A responsive Next.js App Router frontend for the companion FastAPI backend. The UI keeps API secrets on the server, proxies backend requests through Next.js, and renders assistant output as Markdown.

## Features and routes

- `/` — authenticated Book Agent chat with persistent conversations, saved history, rename, archive, delete, and Markdown/GFM rendering.
- `/books` — searchable, sortable, paginated Books CRUD.
- `/authors` — searchable, sortable, paginated Authors CRUD, including edit.
- `/search` — Elasticsearch keyword search.
- `/ai-tools` — GenAI text summarization, RAG questions, semantic search, embedding indexing, book metadata summary, and structured analysis.
- `/operations` — Kafka and RabbitMQ configuration health, transactional outbox dead-letter listing, and manual retry using the admin API key.
- `/login` — FastAPI account sign-in; the JWT is stored in a server-set HTTP-only cookie.
- `/mcp` — authenticated MCP Streamable HTTP console for initialization, tool discovery, and tool execution.
- `/docs` — FastAPI Swagger UI (usually `http://localhost:8000/docs`).

## Start with Docker

```bash
cp .env.example .env
docker compose up --build
```

Open `http://localhost:3000`. The default Compose configuration uses `http://host.docker.internal:8000` to reach FastAPI running on the host. If your backend runs as a Compose service on the same Docker network, set `FASTAPI_BASE_URL` to its service URL, for example `http://api:8000`.

If dependency versions change, rebuild the frontend image. Avoid `docker compose down -v` unless you intentionally want to remove anonymous volumes.

## Run locally without Docker

```bash
cp .env.example .env
npm install
npm run dev
```

Set `FASTAPI_BASE_URL=http://127.0.0.1:8000` in `.env.local` for local development. Start the backend separately.

## GenAI integration

The frontend calls these backend routes through `/api/backend`:

| Feature | Backend route |
|---|---|
| Book Agent chat | `POST /api/v1/agents/book/chat` |
| Conversation list | `GET /api/v1/conversations` |
| Conversation history | `GET /api/v1/conversations/{conversation_id}/messages` |
| Rename / archive | `PATCH /api/v1/conversations/{conversation_id}` |
| Delete conversation | `DELETE /api/v1/conversations/{conversation_id}` |
| Text summary | `POST /genai/summarize` |
| RAG question | `POST /genai/rag` |
| Semantic search | `GET /genai/semantic-search?q=...` |
| Index embeddings | `POST /genai/books/index-embeddings` |
| Book metadata summary | `GET /genai/books/{book_id}/summary` |
| Structured metadata analysis | `GET /genai/books/{book_id}/structured-analysis` |
| Keyword search | `GET /api/v1/search?q=...` |
| Report broker health | `GET /api/v1/reports/health` |
| Notification broker health | `GET /api/v1/notifications/health` |
| Outbox dead letters | `GET /api/v1/admin/outbox/dead-letters` |
| Retry dead letter | `POST /api/v1/admin/outbox/{event_id}/retry` |

## JWT login and MCP console

The frontend login route proxies credentials to `FASTAPI_LOGIN_PATH` (default `/api/users/login`) using the standard OAuth2 password form fields `username` and `password`. It expects a successful response containing `access_token` and optionally `token_type` / `expires_in`. The JWT is stored in an HTTP-only, SameSite=Lax cookie; browser JavaScript never receives the token. The Next.js backend proxy adds the Bearer token to FastAPI requests, and `/api/mcp` forwards it to the mounted MCP endpoint at `/mcp/`.

If your FastAPI login route accepts JSON instead of OAuth2 form data, or returns a different token shape, adjust `app/api/auth/login/route.js` to match that router contract. The login path can be configured with `FASTAPI_LOGIN_PATH`. The `/mcp` console currently supports MCP initialization, `tools/list`, and `tools/call`; it does not replace backend authorization. Continue enforcing permissions inside the MCP server and backend for every protected operation.

The frontend never calls Gemini directly. Configure `GEMINI_API_KEY` (or the provider-specific setting expected by your backend) only in the backend environment. The Operations page sends `ADMIN_API_KEY` as `X-Admin-API-Key` for protected outbox actions; do not expose this key in public client-side environment variables.

## Rendering and errors

- Assistant responses support headings, lists, links, tables, blockquotes, and fenced code via `react-markdown` and `remark-gfm`.
- AI tool results are shown in readable, expandable-height formatted output blocks so response fields remain inspectable while backend response shapes evolve.
- API errors are shown inline; a `502` usually means the backend is unreachable, while `503` may mean a dependency or provider is unavailable.
- Semantic search requires Elasticsearch and the semantic index to be configured. Click **Index book embeddings** after adding books or when the index needs rebuilding.
- Broker health endpoints report configuration status, not proof that consumers are running or messages have been processed.

## Project structure

```text
app/
  page.jsx                     Persistent Book Agent chat
  books/ authors/               CRUD routes
  search/                       Keyword search UI
  ai-tools/                     GenAI feature workspace
  operations/                   Broker status and outbox retry UI
  api/backend/[...path]/        Backend proxy
  api/chat/stream/              Legacy streaming proxy for other AI workflows
  components/                   Layout, chat, resources, and UI
  hooks/                        Chat and resource state
  lib/                          API helpers, route config, navigation
```

## Quality checks

```bash
npm run lint
npm run build
```

Keep `.env`, API keys, database URLs, and admin credentials out of Git. `.env.example` contains only non-secret defaults.

### Fix: `page.jsx doesn't have a root layout` in Docker

The App Router root layout is `app/layout.jsx` and is included in this project. If Next.js shows a root-layout error after replacing or updating frontend files, it is often using stale route manifests from `.next`. From the directory containing `compose.yaml`, run:

```bash
docker compose down
docker compose up --build --force-recreate
```

The development Compose command removes `.next` before starting Next.js so stale manifests are not reused. Confirm that `app/layout.jsx` and `app/page.jsx` are both inside the same `frontend/app/` directory and that you run Compose from the directory containing this `compose.yaml`. If you start Next.js outside Docker, stop the dev server, run `rm -rf .next`, then `npm run dev`.

## Books and Authors pagination

The Books and Authors list requests now include the API pagination query parameters:

- `GET /api/v1/books?page=1&page_size=10`
- `GET /api/v1/authors?page=1&page_size=10`

The frontend routes these through the same-origin Next.js proxy, for example `/api/backend/api/v1/books?page=1&page_size=10`. Changing the page or page size triggers a fresh request. The list parser supports both a paginated response envelope (`items`/`results`/`data` plus `total`) and the legacy plain-array response. When the backend returns a plain array, the frontend falls back to client-side pagination for backward compatibility.

## AI tools pages

AI tools are split into individual routes with a desktop dropdown and expandable mobile submenu:

- `/ai-tools/chat`
- `/ai-tools/summarize`
- `/ai-tools/rag`
- `/ai-tools/semantic-search`
- `/ai-tools/embeddings`
- `/ai-tools/book-summary`
- `/ai-tools/book-analysis`

Each page has its own form, loading/error feedback, and Markdown-friendly result renderer. Confirm that these endpoints match the running FastAPI service's OpenAPI documentation; provider API keys should only be configured on the backend.


## Production Docker deployment

See [DOCKER-PRODUCTION.md](./DOCKER-PRODUCTION.md) for the optimized standalone
image build and production Compose commands.


## Book Agent streaming

The home-page Book Agent chat streams responses through the FastAPI endpoint
`POST /api/v1/agents/book/chat/stream`. Browser requests use the same-origin
Next.js route `/api/agents/book/chat/stream`; the route reads the JWT from the
HTTP-only `books_mcp_access_token` cookie and forwards it server-side. The token
is never exposed to browser JavaScript. See `BOOK-AGENT-FRONTEND-INTEGRATION.md`.
