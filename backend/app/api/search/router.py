"""
Patshala AI — Search API Router

Provides search endpoints to query course lessons and chapters.
"""

from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.core.exceptions import NotFoundError, ValidationError
from app.db.session import get_db
from app.models.models import User, Course
from app.schemas.schemas import SearchResponse
from app.services.ai.search_service import SearchService

router = APIRouter()

@router.get("/courses/{course_id}/search", response_model=SearchResponse)
async def search_course(
    course_id: UUID,
    q: str = Query(..., min_length=2, description="Search query string"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Execute hybrid semantic search on course materials."""
    # Verify course ownership
    course_result = await db.execute(
        select(Course).where(Course.id == course_id, Course.user_id == current_user.id)
    )
    if not course_result.scalar_one_or_none():
        raise NotFoundError("Course", str(course_id))

    search_service = SearchService(db)
    hits = await search_service.search_course(course_id=course_id, query=q)
    
    return {
        "query": q,
        "results": hits,
    }
