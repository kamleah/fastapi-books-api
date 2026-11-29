# Book Agent frontend integration

The home page now uses the FastAPI Book Agent and persistent conversation APIs.

## API contract used

All browser REST requests go through the same-origin Next.js proxy at
`/api/backend/*`. The proxy reads the `books_mcp_access_token` HTTP-only cookie
and forwards it as a Bearer token to FastAPI.

| Frontend action | FastAPI endpoint |
|---|---|
| Load recent conversations | `GET /api/v1/conversations?page=1&page_size=50` |
| Load one conversation | `GET /api/v1/conversations/{conversation_id}/messages` |
| Send a Book Agent message (streaming) | `POST /api/v1/agents/book/chat/stream` via the same-origin Next.js route `/api/agents/book/chat/stream` |
| Rename a conversation | `PATCH /api/v1/conversations/{conversation_id}` |
| Archive a conversation | `PATCH /api/v1/conversations/{conversation_id}` with `{"is_archived":true}` |
| Delete a conversation and its checkpoints | `DELETE /api/v1/conversations/{conversation_id}` |

The first message is sent without a `conversation_id`. The FastAPI Book Agent
creates the conversation metadata record and returns its ID. Follow-up messages
include that ID to continue the same LangGraph thread.

The Book Agent request body is:

```json
{
  "message": "Show me the first five books in the catalogue.",
  "conversation_id": "optional-existing-conversation-uuid"
}
```

The streaming endpoint emits four SSE event types:

- `conversation`: supplies the newly created or reused `conversation_id`.
- `token`: supplies the next assistant text fragment in `content`.
- `done`: confirms successful completion and returns the `conversation_id`.
- `error`: reports a safe, user-facing failure message.

Conversation history is read from the `messages` array returned by the history
endpoint. Each message has `id`, `role`, and `content`.

## Features

- Loads the authenticated user's recent conversations.
- Opens the latest conversation on initial load.
- Loads saved user/assistant messages from the history endpoint.
- Starts a new conversation on demand.
- Streams Book Agent responses progressively using Server-Sent Events (SSE).
- Renames, archives, and deletes conversations.
- Keeps the JWT in the existing HTTP-only cookie; it is never read by browser JS.
- Uses the existing visual theme, Markdown renderer, and same-origin API proxy.

## Run

For host-based Next.js development, configure `.env.local`:

```env
FASTAPI_BASE_URL=http://localhost:8000
FASTAPI_LOGIN_PATH=/api/users/login
```

For Docker, use the FastAPI service name or the host gateway according to the
Compose topology. For example, if both services share one Docker network:

```env
FASTAPI_BASE_URL=http://api:8000
FASTAPI_LOGIN_PATH=/api/users/login
```

After replacing frontend source files, rebuild/restart the frontend service using
the Compose file that defines it. Do not delete Docker volumes.

## Notes

- The history list currently requests the latest 50 non-archived conversations.
- The current backend history endpoint returns all messages for a conversation;
  message-level pagination is not implemented.
- The home-page Book Agent chat uses token streaming. Selecting another
  conversation or starting a new conversation aborts the active browser stream.
- The previous `/api/chat/stream` route is retained for any other existing
  frontend workflow; the Book Agent has its own dedicated same-origin route.
- Archiving hides a conversation from the default list but does not delete its
  history. Deleting removes the metadata and LangGraph checkpoints through the
  existing backend delete endpoint.


## Production Docker

For a production build, use `Dockerfile.prod` and `compose.prod.yaml`. See
[DOCKER-PRODUCTION.md](./DOCKER-PRODUCTION.md) for environment setup, build,
run, and verification commands. The original `Dockerfile` and `compose.yaml`
remain the development workflow with hot reload.
