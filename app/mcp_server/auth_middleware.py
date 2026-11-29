
import json

from fastapi import HTTPException

from app.user_sharding.auth import get_current_user


class MCPJWTAuthMiddleware:
    """Authenticate every HTTP request to the MCP endpoint using JWT."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):

        # MCP Streamable HTTP uses HTTP requests.
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Read Authorization header.
        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode(
            "latin-1"
        )

        scheme, separator, token = authorization.partition(" ")

        if (
            not separator
            or scheme.lower() != "bearer"
            or not token.strip()
        ):
            await self._unauthorized(send, "Missing or invalid Bearer token")
            return

        try:
            # Reuse your existing JWT validation.
            current_user = get_current_user(token=token.strip())

        except HTTPException:
            await self._unauthorized(send, "Invalid or expired access token")
            return

        # Make authenticated identity available to downstream ASGI apps.
        scope.setdefault("state", {})
        scope["state"]["user"] = current_user

        await self.app(scope, receive, send)

    @staticmethod
    async def _unauthorized(send, message):

        body = json.dumps({
            "detail": message
        }).encode("utf-8")

        await send({
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json"),
                (b"www-authenticate", b"Bearer"),
                (b"content-length", str(len(body)).encode()),
            ],
        })

        await send({
            "type": "http.response.body",
            "body": body,
        })
