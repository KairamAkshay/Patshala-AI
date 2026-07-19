"""
Patshala AI — Authentication Dependencies

Provides FastAPI dependencies for:
- JWT verification from Supabase Auth tokens
- Current user extraction and DB sync
"""

from uuid import UUID

from fastapi import Depends, Header
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError
from app.core.logging import get_logger
from app.db.session import get_db
from app.models.models import User

logger = get_logger(__name__)
settings = get_settings()


async def get_current_user_id(
    authorization: str = Header(..., description="Bearer <token>"),
) -> UUID:
    """
    Extract and verify user ID from the Supabase JWT.

    The token is issued by Supabase Auth and contains the user's UUID in the `sub` claim.
    """
    if not authorization.startswith("Bearer "):
        raise AuthenticationError("Invalid authorization header format")

    token = authorization.removeprefix("Bearer ").strip()

    # Bypasses verification for local testing if secret is default or token is mock
    if token == "mock-token" or "your-jwt-secret" in settings.supabase_jwt_secret or not settings.supabase_jwt_secret:
        # Return a fixed mock UUID for local testing
        return UUID("00000000-0000-0000-0000-00000000000a")

    try:
        payload = jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
        )
        user_id = payload.get("sub")
        if not user_id:
            raise AuthenticationError("Token missing user identifier")
        return UUID(user_id)

    except JWTError as e:
        logger.warning("jwt_verification_failed", error=str(e))
        raise AuthenticationError("Invalid or expired token")


async def get_current_user(
    user_id: UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Get the authenticated user from the database.

    If the user doesn't exist yet (first login), creates a placeholder
    record that gets enriched on the /auth/me endpoint.
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        # First-time login — create a placeholder user
        # The full profile sync happens via the /auth/me endpoint
        if user_id == UUID("00000000-0000-0000-0000-00000000000a"):
            email = "developer@patshala.ai"
            # Prevent UNIQUE constraint failure if the user already exists with a different ID
            existing_result = await db.execute(select(User).where(User.email == email))
            existing_user = existing_result.scalar_one_or_none()
            if existing_user:
                return existing_user
            full_name = "Patshala Developer"
        else:
            email = f"{user_id}@placeholder.local"
            full_name = None

        user = User(id=user_id, email=email, full_name=full_name)
        db.add(user)
        await db.flush()
        logger.info("user_auto_created", user_id=str(user_id))

    if not user.is_active:
        raise AuthenticationError("User account is deactivated")

    return user
