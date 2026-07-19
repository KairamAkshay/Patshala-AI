"""
Patshala AI — Dashboard API Router

Provides general analytics summaries, recent activity feeds,
and resume position indicators.
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.models import (
    User,
    Course,
    StudySession,
    QuizAttempt,
    UploadedDocument,
    Progress,
    Chapter,
    Lesson,
)
from app.schemas.schemas import (
    DashboardSummaryResponse,
    ActivityListItem,
    ContinueLearningInfo,
)

router = APIRouter()

@router.get("/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Get aggregated metrics, continue learning pointer, and recent activity feed."""
    
    # 1. Total Courses
    courses_result = await db.execute(
        select(func.count(Course.id)).where(Course.user_id == current_user.id)
    )
    total_courses = courses_result.scalar() or 0

    # 2. Total Study Time
    study_time_result = await db.execute(
        select(func.coalesce(func.sum(StudySession.duration_minutes), 0)).where(
            StudySession.user_id == current_user.id,
            StudySession.duration_minutes.isnot(None),
        )
    )
    total_study_minutes = study_time_result.scalar() or 0

    # 3. Average Quiz Score
    quiz_score_result = await db.execute(
        select(func.coalesce(func.avg(QuizAttempt.score), 0.0)).where(
            QuizAttempt.user_id == current_user.id
        )
    )
    average_quiz_score = round(float(quiz_score_result.scalar() or 0.0), 1)

    # 4. Recent Activity Feed
    activity_items = []

    # Fetch uploads
    uploads_result = await db.execute(
        select(UploadedDocument)
        .where(UploadedDocument.user_id == current_user.id)
        .order_by(UploadedDocument.created_at.desc())
        .limit(5)
    )
    for doc in uploads_result.scalars().all():
        activity_items.append(
            ActivityListItem(
                id=doc.id,
                type="upload",
                title="Document Uploaded",
                description=f"Uploaded {doc.original_filename}",
                timestamp=doc.created_at,
            )
        )

    # Fetch course creations
    courses_list_result = await db.execute(
        select(Course)
        .where(Course.user_id == current_user.id)
        .order_by(Course.created_at.desc())
        .limit(5)
    )
    for c in courses_list_result.scalars().all():
        activity_items.append(
            ActivityListItem(
                id=c.id,
                type="course_create",
                title="Course Generated",
                description=f"Generated course: {c.title}",
                timestamp=c.created_at,
            )
        )

    # Fetch lesson completions
    lesson_completions = await db.execute(
        select(Progress, Lesson, Course)
        .join(Lesson, Progress.lesson_id == Lesson.id)
        .join(Course, Progress.course_id == Course.id)
        .where(Progress.user_id == current_user.id, Progress.status == "completed")
        .order_by(Progress.completed_at.desc())
        .limit(5)
    )
    for progress, lesson, course in lesson_completions.all():
        activity_items.append(
            ActivityListItem(
                id=progress.id,
                type="lesson_complete",
                title="Lesson Completed",
                description=f"Finished '{lesson.title}' in {course.title}",
                timestamp=progress.completed_at or progress.created_at,
            )
        )

    # Fetch quiz attempts
    attempts = await db.execute(
        select(QuizAttempt, Course)
        .join(Course, QuizAttempt.quiz_id == Course.id, isouter=True)  # Fallback helper or query course
        .where(QuizAttempt.user_id == current_user.id)
        .order_by(QuizAttempt.created_at.desc())
        .limit(5)
    )
    for att, *rest in attempts.all():
        # Retrieve quiz details to see the title
        from app.models.models import Quiz
        q_details = await db.execute(select(Quiz).where(Quiz.id == att.quiz_id))
        quiz_obj = q_details.scalar_one_or_none()
        title_quiz = quiz_obj.title if quiz_obj else "Quiz"
        
        activity_items.append(
            ActivityListItem(
                id=att.id,
                type="quiz_attempt",
                title="Quiz Completed",
                description=f"Scored {int(att.score)}% on {title_quiz}",
                timestamp=att.created_at,
            )
        )

    # Sort activity feed by timestamp desc
    activity_items.sort(key=lambda x: x.timestamp, reverse=True)
    recent_activity = activity_items[:8]

    # 5. Continue Learning Resume Position
    continue_learning = None
    last_position_result = await db.execute(
        select(Progress)
        .where(Progress.user_id == current_user.id, Progress.status == "position")
        .order_by(Progress.updated_at.desc())
        .limit(1)
    )
    last_position = last_position_result.scalar_one_or_none()

    if last_position:
        # Resolve Course
        course_q = await db.execute(select(Course).where(Course.id == last_position.course_id))
        course_obj = course_q.scalar_one_or_none()

        if course_obj:
            # Resolve Chapter & Lesson indexes
            chapters_q = await db.execute(
                select(Chapter)
                .where(Chapter.course_id == course_obj.id)
                .order_by(Chapter.order)
            )
            ch_list = list(chapters_q.scalars().all())

            ch_idx = 0
            l_idx = 0
            ch_title = "Introduction"
            l_title = "First Lesson"

            # Find matching chapter index
            for idx, ch in enumerate(ch_list):
                if ch.id == last_position.chapter_id:
                    ch_idx = idx
                    ch_title = ch.title
                    
                    lessons_q = await db.execute(
                        select(Lesson).where(Lesson.chapter_id == ch.id).order_by(Lesson.order)
                    )
                    l_list = list(lessons_q.scalars().all())
                    
                    for l_index, ls in enumerate(l_list):
                        if ls.id == last_position.lesson_id:
                            l_idx = l_index
                            l_title = ls.title
                            break
                    break

            # Calculate course progress %
            total_l_result = await db.execute(
                select(func.count(Lesson.id))
                .join(Chapter, Lesson.chapter_id == Chapter.id)
                .where(Chapter.course_id == course_obj.id)
            )
            tot_lessons = total_l_result.scalar() or 0

            comp_l_result = await db.execute(
                select(func.count(Progress.id)).where(
                    Progress.user_id == current_user.id,
                    Progress.course_id == course_obj.id,
                    Progress.status == "completed",
                )
            )
            comp_lessons = comp_l_result.scalar() or 0

            progress_pct = (
                round((comp_lessons / tot_lessons) * 100, 1) if tot_lessons > 0 else 0.0
            )

            continue_learning = ContinueLearningInfo(
                course_id=course_obj.id,
                course_title=course_obj.title,
                chapter_index=ch_idx,
                lesson_index=l_idx,
                chapter_title=ch_title,
                lesson_title=l_title,
                progress_percent=progress_pct,
            )

    return {
        "total_courses": total_courses,
        "total_study_minutes": total_study_minutes,
        "average_quiz_score": average_quiz_score,
        "recent_activity": recent_activity,
        "continue_learning": continue_learning,
    }
