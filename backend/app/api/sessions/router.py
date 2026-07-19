"""
Patshala AI — Study Sessions API Router

Tracks study time with a heartbeat pattern:
  1. Start session when the course viewer opens
  2. Send heartbeats every ~60s to update `ended_at`
  3. End session when the user navigates away

Total study time is computed from all completed sessions.
"""

import uuid
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.db.session import get_db
from app.models.models import User, Course, StudySession
from app.schemas.schemas import (
    StartSessionRequest,
    SessionResponse,
    StudyStatsResponse,
    MessageResponse,
)

logger = get_logger(__name__)
router = APIRouter()


@router.post("/start", response_model=SessionResponse)
async def start_session(
    body: StartSessionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StudySession:
    """Start a new study session for a course."""
    # Verify course ownership
    course_result = await db.execute(
        select(Course).where(
            Course.id == body.course_id,
            Course.user_id == current_user.id,
        )
    )
    if not course_result.scalar_one_or_none():
        raise NotFoundError("Course", str(body.course_id))

    session = StudySession(
        id=uuid.uuid4(),
        user_id=current_user.id,
        course_id=body.course_id,
        started_at=datetime.utcnow(),
    )
    db.add(session)
    await db.flush()

    logger.info(
        "study_session_started",
        session_id=str(session.id),
        user_id=str(current_user.id),
        course_id=str(body.course_id),
    )
    return session


@router.post("/{session_id}/heartbeat", response_model=MessageResponse)
async def heartbeat(
    session_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """
    Update session's ended_at timestamp (keepalive).
    Called every ~60 seconds from the frontend.
    """
    result = await db.execute(
        select(StudySession).where(
            StudySession.id == session_id,
            StudySession.user_id == current_user.id,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise NotFoundError("StudySession", str(session_id))

    session.ended_at = datetime.utcnow()
    # Compute running duration
    delta = session.ended_at - session.started_at
    session.duration_minutes = max(1, int(delta.total_seconds() / 60))

    await db.flush()
    return MessageResponse(message="Heartbeat received")


@router.post("/{session_id}/end", response_model=SessionResponse)
async def end_session(
    session_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StudySession:
    """End a study session and compute final duration."""
    result = await db.execute(
        select(StudySession).where(
            StudySession.id == session_id,
            StudySession.user_id == current_user.id,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise NotFoundError("StudySession", str(session_id))

    session.ended_at = datetime.utcnow()
    delta = session.ended_at - session.started_at
    session.duration_minutes = max(1, int(delta.total_seconds() / 60))

    await db.flush()

    logger.info(
        "study_session_ended",
        session_id=str(session.id),
        duration_minutes=session.duration_minutes,
    )
    return session


@router.get("/{course_id}/stats", response_model=StudyStatsResponse)
async def get_study_stats(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StudyStatsResponse:
    """Get total study time and session count for a course."""
    # Verify course ownership
    course_result = await db.execute(
        select(Course).where(
            Course.id == course_id,
            Course.user_id == current_user.id,
        )
    )
    if not course_result.scalar_one_or_none():
        raise NotFoundError("Course", str(course_id))

    result = await db.execute(
        select(
            func.coalesce(func.sum(StudySession.duration_minutes), 0).label(
                "total"
            ),
            func.count(StudySession.id).label("count"),
        ).where(
            StudySession.user_id == current_user.id,
            StudySession.course_id == course_id,
            StudySession.duration_minutes.isnot(None),
        )
    )
    row = result.one()

    return StudyStatsResponse(
        total_minutes=int(row.total),
        session_count=int(row.count),
    )
