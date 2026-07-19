"""
Patshala AI — SQLAlchemy ORM Models

Complete database schema with:
- Users (synced from Supabase Auth)
- UploadedDocuments (PDF tracking)
- Courses, Chapters, Lessons (course structure)
- EmbeddingMetadata (vector index tracking)
- Progress, ChatHistory, Quizzes (learning features)
- StudySessions (analytics)

All models use UUID primary keys, timestamps, and proper relationships.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Column,
    String,
    Text,
    Integer,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Enum as SAEnum,
    JSON,
)
from sqlalchemy.dialects.postgresql import UUID

# Fallback to cross-platform JSON type for SQLite compatibility
JSONB = JSON
from sqlalchemy.orm import relationship

from app.db.session import Base


# ============================================================
# Helper: Common timestamp columns
# ============================================================
class TimestampMixin:
    """Adds created_at and updated_at columns to any model."""

    created_at = Column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )


# ============================================================
# Users
# ============================================================
class User(Base, TimestampMixin):
    """
    User profiles synced from Supabase Auth.
    The `id` matches the Supabase Auth user UUID.
    """

    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=True)
    avatar_url = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    # Relationships
    documents = relationship("UploadedDocument", back_populates="user", lazy="selectin")
    courses = relationship("Course", back_populates="user", lazy="selectin")
    progress = relationship("Progress", back_populates="user", lazy="selectin")
    chat_history = relationship("ChatHistory", back_populates="user", lazy="selectin")
    quiz_attempts = relationship("QuizAttempt", back_populates="user", lazy="selectin")
    study_sessions = relationship("StudySession", back_populates="user", lazy="selectin")


# ============================================================
# Uploaded Documents
# ============================================================
class UploadedDocument(Base, TimestampMixin):
    """
    Tracks uploaded PDF files and their processing status.
    """

    __tablename__ = "uploaded_documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    filename = Column(String(500), nullable=False)
    original_filename = Column(String(500), nullable=False)
    storage_path = Column(Text, nullable=False)
    file_size = Column(Integer, nullable=False)  # bytes
    page_count = Column(Integer, nullable=True)
    status = Column(
        String(50),
        default="uploaded",
        nullable=False,
        index=True,
    )
    error_message = Column(Text, nullable=True)

    # Relationships
    user = relationship("User", back_populates="documents")
    courses = relationship("Course", back_populates="document", lazy="selectin")
    embedding_metadata = relationship(
        "EmbeddingMetadata", back_populates="document", uselist=False, lazy="selectin"
    )

    __table_args__ = (
        Index("ix_documents_user_status", "user_id", "status"),
    )


# ============================================================
# Courses
# ============================================================
class Course(Base, TimestampMixin):
    """
    AI-generated courses from uploaded documents.
    The `structure` JSONB field stores the full course JSON.
    """

    __tablename__ = "courses"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("uploaded_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    difficulty = Column(String(50), default="intermediate", nullable=False)
    estimated_hours = Column(Float, nullable=True)
    learning_objectives = Column(JSONB, default=list, nullable=False)
    prerequisites = Column(JSONB, default=list, nullable=False)
    structure = Column(JSONB, nullable=False)  # Full course structure

    # Relationships
    document = relationship("UploadedDocument", back_populates="courses")
    user = relationship("User", back_populates="courses")
    chapters = relationship(
        "Chapter", back_populates="course", lazy="selectin", cascade="all, delete-orphan"
    )
    progress = relationship("Progress", back_populates="course", lazy="selectin")
    chat_history = relationship("ChatHistory", back_populates="course", lazy="selectin")
    quizzes = relationship("Quiz", back_populates="course", lazy="selectin")
    study_sessions = relationship("StudySession", back_populates="course", lazy="selectin")

    __table_args__ = (
        Index("ix_courses_user", "user_id"),
        Index("ix_courses_document", "document_id"),
    )


# ============================================================
# Chapters
# ============================================================
class Chapter(Base, TimestampMixin):
    """Course chapters — ordered sections within a course."""

    __tablename__ = "chapters"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id = Column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
    )
    title = Column(String(500), nullable=False)
    summary = Column(Text, nullable=True)
    order = Column(Integer, nullable=False)

    # Relationships
    course = relationship("Course", back_populates="chapters")
    lessons = relationship(
        "Lesson", back_populates="chapter", lazy="selectin", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_chapters_course_order", "course_id", "order"),
    )


# ============================================================
# Lessons
# ============================================================
class Lesson(Base, TimestampMixin):
    """Individual lessons within a chapter."""

    __tablename__ = "lessons"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    chapter_id = Column(
        UUID(as_uuid=True),
        ForeignKey("chapters.id", ondelete="CASCADE"),
        nullable=False,
    )
    title = Column(String(500), nullable=False)
    content = Column(JSONB, nullable=False)  # Structured lesson content
    order = Column(Integer, nullable=False)

    # Relationships
    chapter = relationship("Chapter", back_populates="lessons")

    __table_args__ = (
        Index("ix_lessons_chapter_order", "chapter_id", "order"),
    )


# ============================================================
# Embedding Metadata
# ============================================================
class EmbeddingMetadata(Base, TimestampMixin):
    """
    Tracks FAISS vector indexes for documents.
    One index per document.
    """

    __tablename__ = "embedding_metadata"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("uploaded_documents.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    chunk_count = Column(Integer, nullable=False)
    model_name = Column(String(255), nullable=False)
    index_path = Column(Text, nullable=False)
    dimension = Column(Integer, nullable=False)

    # Relationships
    document = relationship("UploadedDocument", back_populates="embedding_metadata")


# ============================================================
# Progress
# ============================================================
class Progress(Base, TimestampMixin):
    """Tracks user progress through courses."""

    __tablename__ = "progress"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    course_id = Column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
    )
    chapter_id = Column(UUID(as_uuid=True), nullable=True)
    lesson_id = Column(UUID(as_uuid=True), nullable=True)
    status = Column(String(50), default="not_started", nullable=False)
    completed_at = Column(DateTime, nullable=True)

    # Relationships
    user = relationship("User", back_populates="progress")
    course = relationship("Course", back_populates="progress")

    __table_args__ = (
        Index("ix_progress_user_course", "user_id", "course_id"),
    )


# ============================================================
# Chat History
# ============================================================
class ChatHistory(Base, TimestampMixin):
    """RAG-based chat messages for a course."""

    __tablename__ = "chat_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    course_id = Column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
    )
    role = Column(String(20), nullable=False)  # "user" | "assistant"
    content = Column(Text, nullable=False)

    # Relationships
    user = relationship("User", back_populates="chat_history")
    course = relationship("Course", back_populates="chat_history")

    __table_args__ = (
        Index("ix_chat_user_course", "user_id", "course_id"),
    )


# ============================================================
# Quizzes
# ============================================================
class Quiz(Base, TimestampMixin):
    """Quizzes generated for a course or chapter."""

    __tablename__ = "quizzes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id = Column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
    )
    chapter_id = Column(UUID(as_uuid=True), nullable=True)
    title = Column(String(500), nullable=False)

    # Relationships
    course = relationship("Course", back_populates="quizzes")
    questions = relationship(
        "QuizQuestion", back_populates="quiz", lazy="selectin", cascade="all, delete-orphan"
    )
    attempts = relationship("QuizAttempt", back_populates="quiz", lazy="selectin")


# ============================================================
# Quiz Questions
# ============================================================
class QuizQuestion(Base, TimestampMixin):
    """Individual quiz questions with multiple-choice options."""

    __tablename__ = "quiz_questions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    quiz_id = Column(
        UUID(as_uuid=True),
        ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=False,
    )
    question = Column(Text, nullable=False)
    options = Column(JSONB, nullable=False)  # List of option strings
    correct_answer = Column(Integer, nullable=False)  # Index of correct option
    explanation = Column(Text, nullable=True)
    order = Column(Integer, nullable=False)

    # Relationships
    quiz = relationship("Quiz", back_populates="questions")

    __table_args__ = (
        Index("ix_questions_quiz_order", "quiz_id", "order"),
    )


# ============================================================
# Quiz Attempts
# ============================================================
class QuizAttempt(Base, TimestampMixin):
    """Records of user quiz attempts and scores."""

    __tablename__ = "quiz_attempts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    quiz_id = Column(
        UUID(as_uuid=True),
        ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=False,
    )
    score = Column(Float, nullable=False)
    total_questions = Column(Integer, nullable=False)
    correct_answers = Column(Integer, nullable=False)
    answers = Column(JSONB, nullable=False)  # {question_id: selected_option}

    # Relationships
    user = relationship("User", back_populates="quiz_attempts")
    quiz = relationship("Quiz", back_populates="attempts")

    __table_args__ = (
        Index("ix_attempts_user_quiz", "user_id", "quiz_id"),
    )


# ============================================================
# Study Sessions
# ============================================================
class StudySession(Base, TimestampMixin):
    """Tracks time spent studying a course."""

    __tablename__ = "study_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    course_id = Column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
    )
    started_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    ended_at = Column(DateTime, nullable=True)
    duration_minutes = Column(Integer, nullable=True)

    # Relationships
    user = relationship("User", back_populates="study_sessions")
    course = relationship("Course", back_populates="study_sessions")

    __table_args__ = (
        Index("ix_sessions_user_course", "user_id", "course_id"),
    )
