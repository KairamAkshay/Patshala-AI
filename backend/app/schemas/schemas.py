"""
Patshala AI — Pydantic Schemas

Request/response schemas for API endpoints.
These provide validation, serialization, and documentation.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, EmailStr


# ============================================================
# User Schemas
# ============================================================
class UserBase(BaseModel):
    """Base user fields."""

    email: EmailStr
    full_name: str | None = None
    avatar_url: str | None = None


class UserCreate(UserBase):
    """Schema for creating/syncing a user from Supabase Auth."""

    id: UUID


class UserResponse(UserBase):
    """User data returned by the API."""

    id: UUID
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ============================================================
# Document Schemas
# ============================================================
class DocumentResponse(BaseModel):
    """Uploaded document response."""

    id: UUID
    user_id: UUID
    filename: str
    original_filename: str
    file_size: int
    page_count: int | None
    status: str
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentStatusResponse(BaseModel):
    """Processing status for a document."""

    document_id: UUID
    status: str
    progress: int = Field(ge=0, le=100)
    current_step: str
    error_message: str | None = None


# ============================================================
# Course Schemas
# ============================================================
class LessonContent(BaseModel):
    """Structured content for a single lesson."""

    title: str
    order: int
    content: str  # Markdown
    key_concepts: list[str] = []
    examples: list[str] = []
    key_takeaways: list[str] = []


class ChapterContent(BaseModel):
    """Chapter with its lessons."""

    title: str
    order: int
    summary: str
    lessons: list[LessonContent]


class CourseStructure(BaseModel):
    """Full generated course structure (from LLM)."""

    title: str
    description: str
    difficulty: str = Field(pattern=r"^(beginner|intermediate|advanced)$")
    estimated_hours: float
    learning_objectives: list[str]
    prerequisites: list[str]
    chapters: list[ChapterContent]


class CourseResponse(BaseModel):
    """Course data returned by the API."""

    id: UUID
    document_id: UUID
    user_id: UUID
    title: str
    description: str | None
    difficulty: str
    estimated_hours: float | None
    learning_objectives: list[str]
    prerequisites: list[str]
    structure: dict  # Full course JSON
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CourseListItem(BaseModel):
    """Lightweight course listing (no structure)."""

    id: UUID
    document_id: UUID
    title: str
    description: str | None
    difficulty: str
    estimated_hours: float | None
    created_at: datetime

    model_config = {"from_attributes": True}


# ============================================================
# Processing Schemas
# ============================================================
class ProcessingRequest(BaseModel):
    """Request to start processing a document."""

    document_id: UUID


class UploadResponse(BaseModel):
    """Response after successful PDF upload."""

    document_id: UUID
    filename: str
    message: str = "File uploaded successfully"


# ============================================================
# Generic Response
# ============================================================
class MessageResponse(BaseModel):
    """Generic message response."""

    message: str
    success: bool = True


# ============================================================
# Progress Schemas (Day 2)
# ============================================================
class ProgressEntry(BaseModel):
    """A single lesson progress record."""

    id: UUID
    lesson_id: UUID | None
    chapter_id: UUID | None
    status: str
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class ProgressSummary(BaseModel):
    """Aggregated progress summary for a course."""

    course_id: UUID
    total_lessons: int
    completed_lessons: int
    completion_percent: float
    last_chapter_index: int | None = None
    last_lesson_index: int | None = None


class SavePositionRequest(BaseModel):
    """Request to save the user's last-viewed lesson position."""

    chapter_index: int = Field(ge=0)
    lesson_index: int = Field(ge=0)


# ============================================================
# Study Session Schemas (Day 2)
# ============================================================
class StartSessionRequest(BaseModel):
    """Request to start a new study session."""

    course_id: UUID


class SessionResponse(BaseModel):
    """Study session data returned by the API."""

    id: UUID
    course_id: UUID
    started_at: datetime
    ended_at: datetime | None = None
    duration_minutes: int | None = None

    model_config = {"from_attributes": True}


class StudyStatsResponse(BaseModel):
    """Aggregated study statistics for a course."""

    total_minutes: int
    session_count: int


# ============================================================
# Quiz Schemas
# ============================================================
class QuizQuestionResponse(BaseModel):
    """Response schema for quiz questions."""

    id: UUID
    question: str
    options: list[str]
    correct_answer: int
    explanation: str | None = None
    order: int

    model_config = {"from_attributes": True}


class QuizResponse(BaseModel):
    """Response schema for a quiz containing its questions."""

    id: UUID
    course_id: UUID
    chapter_id: UUID | None = None
    title: str
    questions: list[QuizQuestionResponse]
    created_at: datetime

    model_config = {"from_attributes": True}


class QuizAttemptRequest(BaseModel):
    """Request schema for submitting a quiz attempt."""

    answers: dict  # question_id (str-UUID) -> selected_option index or short answer text


class QuizAttemptResponse(BaseModel):
    """Response schema for a quiz attempt record."""

    id: UUID
    user_id: UUID
    quiz_id: UUID
    score: float
    total_questions: int
    correct_answers: int
    answers: dict  # JSON dict representing matching answers
    created_at: datetime

    model_config = {"from_attributes": True}


class QuizGenerateRequest(BaseModel):
    """Request schema for generating a quiz."""

    chapter_id: UUID | None = None


# ============================================================
# Chat/Tutor Schemas
# ============================================================
class ChatSendRequest(BaseModel):
    """Request schema for sending a chat message to the tutor."""

    content: str


class ChatMessageResponse(BaseModel):
    """Response schema for a single chat message."""

    id: UUID
    course_id: UUID
    role: str
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ============================================================
# Search Schemas
# ============================================================
class SearchHit(BaseModel):
    """A single search result."""

    type: str  # "chapter" | "lesson"
    id: UUID
    title: str
    chapter_title: str | None = None
    chapter_index: int
    lesson_index: int | None = None
    snippet: str
    score: float


class SearchResponse(BaseModel):
    """Response schema for semantic search."""

    query: str
    results: list[SearchHit]


# ============================================================
# Dashboard Schemas
# ============================================================
class ActivityListItem(BaseModel):
    """A single recent activity item for the user."""

    id: UUID
    type: str  # "upload" | "course_create" | "lesson_complete" | "quiz_attempt" | "study_session"
    title: str
    description: str
    timestamp: datetime


class ContinueLearningInfo(BaseModel):
    """Information needed to resume learning the latest course."""

    course_id: UUID
    course_title: str
    chapter_index: int
    lesson_index: int
    chapter_title: str
    lesson_title: str
    progress_percent: float


class DashboardSummaryResponse(BaseModel):
    """Aggregated dashboard metrics & recent feed."""

    total_courses: int
    total_study_minutes: int
    average_quiz_score: float
    recent_activity: list[ActivityListItem]
    continue_learning: ContinueLearningInfo | None = None


