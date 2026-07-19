"""
Patshala AI — Courses API Router

Handles course listing, retrieval, and management.
"""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.db.session import get_db
from app.models.models import User, Course, Chapter, Lesson
from app.schemas.schemas import CourseResponse, CourseListItem

logger = get_logger(__name__)
router = APIRouter()


@router.get("/", response_model=list[CourseListItem])
async def list_courses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Course]:
    """List all courses for the current user (lightweight, no structure)."""
    result = await db.execute(
        select(Course)
        .where(Course.user_id == current_user.id)
        .order_by(Course.created_at.desc())
    )
    return list(result.scalars().all())


@router.get("/{course_id}", response_model=CourseResponse)
async def get_course(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Get a specific course with its full structure and database lesson IDs."""
    result = await db.execute(
        select(Course).where(
            Course.id == course_id,
            Course.user_id == current_user.id,
        )
    )
    course = result.scalar_one_or_none()
    if not course:
        raise NotFoundError("Course", str(course_id))

    chapters_result = await db.execute(
        select(Chapter)
        .where(Chapter.course_id == course.id)
        .order_by(Chapter.order)
    )
    chapters = list(chapters_result.scalars().all())

    chapter_payloads = []
    for chapter in chapters:
        lessons_result = await db.execute(
            select(Lesson)
            .where(Lesson.chapter_id == chapter.id)
            .order_by(Lesson.order)
        )
        lessons = list(lessons_result.scalars().all())
        chapter_payloads.append(
            {
                "id": str(chapter.id),
                "title": chapter.title,
                "order": chapter.order,
                "summary": chapter.summary or "",
                "lessons": [
                    {
                        "id": str(lesson.id),
                        "title": lesson.title,
                        "order": lesson.order,
                        "content": lesson.content.get("body", "")
                        if isinstance(lesson.content, dict)
                        else lesson.content,
                        "key_concepts": lesson.content.get("key_concepts", [])
                        if isinstance(lesson.content, dict)
                        else [],
                        "examples": lesson.content.get("examples", [])
                        if isinstance(lesson.content, dict)
                        else [],
                        "key_takeaways": lesson.content.get("key_takeaways", [])
                        if isinstance(lesson.content, dict)
                        else [],
                    }
                    for lesson in lessons
                ],
            }
        )

    structure = {
        **(course.structure or {}),
        "chapters": chapter_payloads,
    }

    return {
        "id": course.id,
        "document_id": course.document_id,
        "user_id": course.user_id,
        "title": course.title,
        "description": course.description,
        "difficulty": course.difficulty,
        "estimated_hours": course.estimated_hours,
        "learning_objectives": course.learning_objectives,
        "prerequisites": course.prerequisites,
        "structure": structure,
        "created_at": course.created_at,
        "updated_at": course.updated_at,
    }
