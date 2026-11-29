"""JWT authentication helpers.

A JWT (JSON Web Token) is a signed string containing the user's id (`sub`),
email and expiry (`exp`). The server signs it with JWT_SECRET_KEY at login; the
client sends it back on every request and the server verifies the signature.

IMPORTANT: this module refuses to import if JWT_SECRET_KEY is not set, so the
API will not start without it (set it in .env).
"""
import os
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt


JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY environment variable is not configured")

JWT_ALGORITHM = "HS256"
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

# Tells FastAPI to read the `Authorization: Bearer ...` header, and adds the
# 'Authorize' button to Swagger.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/users/token")


def create_access_token(user_id: UUID, email: str) -> str:
    """Create a signed JWT access token."""
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "email": email,
        "exp": expires_at,
    }

    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    """Validate the JWT and return the authenticated user's identity."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        # Verifies the signature AND the expiry. A tampered or expired token raises JWTError.
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
        )

        user_id = UUID(payload["sub"])
        email = payload["email"]

        if not isinstance(email, str) or not email.strip():
            raise credentials_exception

        return {
            "id": user_id,
            "email": email,
        }

    except (JWTError, ValueError, KeyError, TypeError) as exc:
        raise credentials_exception from exc