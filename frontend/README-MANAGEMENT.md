# Books and Authors UI

Routes:
- `/` persistent Book Agent chat
- `/books` books management
- `/authors` authors management

Search, column sorting and pagination (5/10/20/50 per page) run client-side because
the FastAPI list routes return plain arrays and take no pagination parameters.

Books endpoints:
- GET/POST `/api/v1/books`
- PATCH/DELETE `/api/v1/books/{id}`

Authors endpoints:
- GET/POST `/api/v1/authors`
- DELETE `/api/v1/authors/{id}`

The books form loads authors to offer a picker; if that request fails it falls back to a numeric author ID field.

Author editing is not exposed because the router has no author PATCH route.

The Next.js proxy forwards requests to `FASTAPI_BASE_URL`, which should be
`http://api:8000` when both containers share the Compose network.


Additional routes: `/search` for Elasticsearch keyword search, `/ai-tools` for GenAI features, and `/operations` for broker health and protected outbox dead-letter retry. See `README.md` for the backend route mapping and environment setup.


## JWT and MCP frontend

- `/login` signs in through the FastAPI OAuth2 password endpoint (default `/api/users/login`).
- The access token is stored in an HTTP-only cookie by the Next.js server; it is not exposed to client JavaScript.
- `/mcp` provides MCP Streamable HTTP initialization, tool discovery, and tool execution.
- The Next.js `/api/mcp` route forwards the cookie token as `Authorization: Bearer ...` to FastAPI `/mcp/`.
- Backend MCP tools must continue enforcing authorization. Hiding buttons or pages in this frontend is not a security boundary.

Configure `FASTAPI_BASE_URL` and optionally `FASTAPI_LOGIN_PATH` in the frontend environment. The login proxy expects an OAuth2 form response containing `access_token`.
