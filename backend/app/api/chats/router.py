"""
Patshala AI — Chats API Router

Handles chat message stream triggers and conversation history.
"""

from uuid import UUID
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.models import User, Course, ChatHistory
from app.schemas.schemas import ChatMessageResponse, ChatSendRequest
from app.services.ai.chat_service import ChatService

router = APIRouter()

@router.post("/courses/{course_id}/chat")
async def send_chat_message(
    course_id: UUID,
    body: ChatSendRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Send a query to the AI tutor and receive a streamed RAG response."""
    # Verify course ownership
    course_result = await db.execute(
        select(Course).where(Course.id == course_id, Course.user_id == current_user.id)
    )
    if not course_result.scalar_one_or_none():
        raise NotFoundError("Course", str(course_id))

    chat_service = ChatService(db)
    generator = chat_service.generate_response_stream(
        course_id=course_id,
        user_id=current_user.id,
        query=body.content,
    )
    return StreamingResponse(generator, media_type="text/plain")


@router.get("/courses/{course_id}/chat", response_model=list[ChatMessageResponse])
async def get_chat_history(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ChatHistory]:
    """Fetch chat history for a course."""
    # Verify course ownership
    course_result = await db.execute(
        select(Course).where(Course.id == course_id, Course.user_id == current_user.id)
    )
    if not course_result.scalar_one_or_none():
        raise NotFoundError("Course", str(course_id))

    chat_service = ChatService(db)
    return await chat_service.get_chat_history(course_id=course_id, user_id=current_user.id)


@router.delete("/courses/{course_id}/chat")
async def clear_chat_history(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Clear conversational history for a course."""
    # Verify course ownership
    course_result = await db.execute(
        select(Course).where(Course.id == course_id, Course.user_id == current_user.id)
    )
    if not course_result.scalar_one_or_none():
        raise NotFoundError("Course", str(course_id))

    chat_service = ChatService(db)
    await chat_service.clear_chat_history(course_id=course_id, user_id=current_user.id)
    return {"success": True, "message": "Chat history cleared"}
