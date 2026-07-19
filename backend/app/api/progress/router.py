"""
Patshala AI — Progress API Router

Handles lesson completion tracking, course progress summaries,
and resume-position persistence. All data is stored in the
Progress table (one row per completed lesson).
"""

import uuid
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.db.session import get_db
from app.models.models import User, Course, Progress, Chapter, Lesson
from app.schemas.schemas import (
    ProgressEntry,
    ProgressSummary,
    SavePositionRequest,
    MessageResponse,
)

logger = get_logger(__name__)
router = APIRouter()


@router.get("/{course_id}", response_model=list[ProgressEntry])
async def get_course_progress(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Progress]:
    """Get all progress entries (completed lessons) for a course."""
    # Verify course ownership
    course = await _get_user_course(db, course_id, current_user.id)

    result = await db.execute(
        select(Progress).where(
            Progress.user_id == current_user.id,
            Progress.course_id == course.id,
            Progress.status == "completed",
        )
    )
    return list(result.scalars().all())


@router.post(
    "/{course_id}/lessons/{lesson_id}/complete",
    response_model=ProgressEntry,
)
async def mark_lesson_complete(
    course_id: UUID,
    lesson_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Progress:
    """Mark a lesson as completed. Idempotent — calling twice is safe."""
    course = await _get_user_course(db, course_id, current_user.id)

    # Find the lesson to get its chapter_id
    lesson_result = await db.execute(
        select(Lesson)
        .join(Chapter, Lesson.chapter_id == Chapter.id)
        .where(
            Lesson.id == lesson_id,
            Chapter.course_id == course.id,
        )
    )
    lesson = lesson_result.scalar_one_or_none()
    if not lesson:
        raise NotFoundError("Lesson", str(lesson_id))

    # Check if already completed
    existing = await db.execute(
        select(Progress).where(
            Progress.user_id == current_user.id,
            Progress.course_id == course.id,
            Progress.lesson_id == lesson_id,
            Progress.status == "completed",
        )
    )
    progress = existing.scalar_one_or_none()

    if progress:
        # Already completed — return as-is (idempotent)
        return progress

    # Create new completion record
    progress = Progress(
        id=uuid.uuid4(),
        user_id=current_user.id,
        course_id=course.id,
        chapter_id=lesson.chapter_id,
        lesson_id=lesson_id,
        status="completed",
        completed_at=datetime.utcnow(),
    )
    db.add(progress)
    await db.flush()

    logger.info(
        "lesson_completed",
        user_id=str(current_user.id),
        course_id=str(course_id),
        lesson_id=str(lesson_id),
    )
    return progress


@router.delete(
    "/{course_id}/lessons/{lesson_id}/complete",
    response_model=MessageResponse,
)
async def unmark_lesson_complete(
    course_id: UUID,
    lesson_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Remove lesson completion (toggle back to not started)."""
    course = await _get_user_course(db, course_id, current_user.id)

    await db.execute(
        delete(Progress).where(
            Progress.user_id == current_user.id,
            Progress.course_id == course.id,
            Progress.lesson_id == lesson_id,
            Progress.status == "completed",
        )
    )

    logger.info(
        "lesson_unmarked",
        user_id=str(current_user.id),
        course_id=str(course_id),
        lesson_id=str(lesson_id),
    )
    return MessageResponse(message="Lesson completion removed")


@router.get("/{course_id}/summary", response_model=ProgressSummary)
async def get_progress_summary(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProgressSummary:
    """
    Get aggregated progress summary for a course.
    Computes completion % from total lessons vs. completed lessons.
    Returns last-viewed position if saved.
    """
    course = await _get_user_course(db, course_id, current_user.id)

    # Count total lessons across all chapters
    total_result = await db.execute(
        select(func.count(Lesson.id))
        .join(Chapter, Lesson.chapter_id == Chapter.id)
        .where(Chapter.course_id == course.id)
    )
    total_lessons = total_result.scalar() or 0

    # Count completed lessons
    completed_result = await db.execute(
        select(func.count(Progress.id)).where(
            Progress.user_id == current_user.id,
            Progress.course_id == course.id,
            Progress.lesson_id.isnot(None),
            Progress.status == "completed",
        )
    )
    completed_lessons = completed_result.scalar() or 0

    completion_percent = (
        round((completed_lessons / total_lessons) * 100, 1)
        if total_lessons > 0
        else 0.0
    )

    # Get saved position (stored as a special progress entry with status="position")
    position_result = await db.execute(
        select(Progress).where(
            Progress.user_id == current_user.id,
            Progress.course_id == course.id,
            Progress.status == "position",
        )
    )
    position = position_result.scalar_one_or_none()

    last_chapter_index = None
    last_lesson_index = None

    if position and position.chapter_id:
        # Resolve chapter index from UUID
        chapters_result = await db.execute(
            select(Chapter)
            .where(Chapter.course_id == course.id)
            .order_by(Chapter.order)
        )
        chapters = list(chapters_result.scalars().all())
        for idx, ch in enumerate(chapters):
            if ch.id == position.chapter_id:
                last_chapter_index = idx
                break

        # Resolve lesson index from UUID
        if position.lesson_id and last_chapter_index is not None:
            lessons_result = await db.execute(
                select(Lesson)
                .where(Lesson.chapter_id == position.chapter_id)
                .order_by(Lesson.order)
            )
            lessons = list(lessons_result.scalars().all())
            for idx, ls in enumerate(lessons):
                if ls.id == position.lesson_id:
                    last_lesson_index = idx
                    break

    return ProgressSummary(
        course_id=course.id,
        total_lessons=total_lessons,
        completed_lessons=completed_lessons,
        completion_percent=completion_percent,
        last_chapter_index=last_chapter_index,
        last_lesson_index=last_lesson_index,
    )


@router.post("/{course_id}/position", response_model=MessageResponse)
async def save_position(
    course_id: UUID,
    body: SavePositionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """
    Save the user's last-viewed chapter/lesson position for resume learning.
    Uses a special Progress entry with status='position'.
    Stores chapter_index and lesson_index by looking up the actual
    chapter/lesson UUIDs from their order in the course.
    """
    course = await _get_user_course(db, course_id, current_user.id)

    # Resolve chapter UUID from index (order)
    chapter_result = await db.execute(
        select(Chapter)
        .where(Chapter.course_id == course.id)
        .order_by(Chapter.order)
    )
    chapters = list(chapter_result.scalars().all())

    chapter_id = None
    lesson_id = None

    if body.chapter_index < len(chapters):
        chapter = chapters[body.chapter_index]
        chapter_id = chapter.id

        # Resolve lesson UUID from index
        lesson_result = await db.execute(
            select(Lesson)
            .where(Lesson.chapter_id == chapter.id)
            .order_by(Lesson.order)
        )
        lessons = list(lesson_result.scalars().all())

        if body.lesson_index < len(lessons):
            lesson_id = lessons[body.lesson_index].id

    # Upsert the position entry
    existing = await db.execute(
        select(Progress).where(
            Progress.user_id == current_user.id,
            Progress.course_id == course.id,
            Progress.status == "position",
        )
    )
    position = existing.scalar_one_or_none()

    if position:
        position.chapter_id = chapter_id
        position.lesson_id = lesson_id
        position.updated_at = datetime.utcnow()
    else:
        position = Progress(
            id=uuid.uuid4(),
            user_id=current_user.id,
            course_id=course.id,
            chapter_id=chapter_id,
            lesson_id=lesson_id,
            status="position",
        )
        db.add(position)

    await db.flush()

    logger.info(
        "position_saved",
        user_id=str(current_user.id),
        course_id=str(course_id),
        chapter_index=body.chapter_index,
        lesson_index=body.lesson_index,
    )
    return MessageResponse(message="Position saved")


# ---- Helpers ----

async def _get_user_course(
    db: AsyncSession, course_id: UUID, user_id: UUID
) -> Course:
    """Verify the course exists and belongs to the user."""
    result = await db.execute(
        select(Course).where(
            Course.id == course_id,
            Course.user_id == user_id,
        )
    )
    course = result.scalar_one_or_none()
    if not course:
        raise NotFoundError("Course", str(course_id))
    return course
