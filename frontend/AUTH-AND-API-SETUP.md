# Books AI frontend: authentication and API proxy

## What was fixed

- The login form now calls the same-origin `POST /api/auth/login` route.
- The login route forwards JSON `{ email, password }` to FastAPI `FASTAPI_LOGIN_PATH`.
- The returned `access_token` is stored in an HTTP-only `books_mcp_access_token` cookie.
- The login page refreshes the session and performs a full redirect to the validated `next` path (or `/mcp`).
- The browser-side API helper sends REST requests through `/api/backend/*`; it does not call FastAPI directly.
- MCP requests continue through `/api/mcp`, which forwards the cookie JWT as a Bearer token.
- Cookie `Secure` is enabled for HTTPS requests, but not for local HTTP development.

## Environment

`frontend/.env.local` is for running Next.js directly on your host:

```env
FASTAPI_BASE_URL=http://localhost:8000
FASTAPI_LOGIN_PATH=/api/users/login
```

When the frontend runs inside Docker Compose, set `FASTAPI_BASE_URL=http://api:8000` in the frontend service environment. `api` must be the actual FastAPI Compose service name.

Do not prefix these variables with `NEXT_PUBLIC_`; they are read only by server-side Next.js route handlers.

## Expected FastAPI login contract

This implementation matches the supplied request:

```http
POST /api/users/login
Content-Type: application/json

{"email":"user@example.com","password":"..."}
```

The successful response must contain:

```json
{"access_token":"<JWT>", "token_type":"bearer", "expires_in":1800}
```

`token_type` and `expires_in` are optional. `access_token` is required. If your FastAPI endpoint returns a different token field or response shape, adjust the login route to match that actual response.

## Docker development note

The frontend Dockerfile runs `npm run dev`. If using the bind mount for live source updates, set `NODE_ENV: development` in the active `docker-compose.frontend.yml` service. Do not set `NODE_ENV: production` while running `next dev`; that can cause confusing development/HMR behavior.

After changing environment variables or Docker Compose configuration, recreate only the frontend service:

```bash
docker compose -f docker-compose.yml -f docker-compose.frontend.yml up -d --build --force-recreate books-chat-ui
```

Do not use `docker compose down -v`.

## Verify

1. Open `/login`.
2. Submit credentials.
3. In browser DevTools > Network, confirm `POST /api/auth/login` returns 200 and has a `Set-Cookie` response header for `books_mcp_access_token` (HttpOnly).
4. Confirm `GET /api/auth/session` returns `{"authenticated":true,...}`.
5. Confirm browser navigates to `/mcp`.
6. Initialize MCP. The `/api/mcp` request should reach FastAPI with the Bearer token added server-side.

Never log or expose the JWT or password in browser JavaScript.
