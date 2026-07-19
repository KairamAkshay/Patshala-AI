"""
Patshala AI — Auth Router

Handles user profile sync and retrieval.
Authentication itself is handled by Supabase Auth on the frontend.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.core.logging import get_logger
from app.db.session import get_db
from app.models.models import User
from app.schemas.schemas import UserResponse, UserCreate

logger = get_logger(__name__)
router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def get_profile(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get the authenticated user's profile."""
    return current_user


@router.post("/sync", response_model=UserResponse)
async def sync_profile(
    user_data: UserCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Sync user profile data from Supabase Auth.

    Called by the frontend after login to ensure our DB has the latest
    user info (name, avatar, etc.) from the auth provider.
    """
    current_user.email = user_data.email
    if user_data.full_name:
        current_user.full_name = user_data.full_name
    if user_data.avatar_url:
        current_user.avatar_url = user_data.avatar_url

    await db.flush()
    logger.info("user_profile_synced", user_id=str(current_user.id))
    return current_user
