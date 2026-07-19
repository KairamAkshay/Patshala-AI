"""
Patshala AI — Chat Service

Handles RAG (Retrieval-Augmented Generation) based chat with the AI Tutor:
Question → Embedding → FAISS Retrieval → Top Chunks → Prompt Assembly → Groq Stream → Save History.
"""

import json
import os
import uuid
from collections.abc import AsyncGenerator
from pathlib import Path
from uuid import UUID

from groq import Groq
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AIServiceError, NotFoundError
from app.core.logging import get_logger
from app.models.models import ChatHistory, Course, UploadedDocument, EmbeddingMetadata
from app.services.ai.embedding_service import EmbeddingService

logger = get_logger(__name__)
settings = get_settings()

CHAT_TUTOR_SYSTEM_PROMPT = """
You are Patshala AI Tutor, a friendly, intelligent personal AI teacher.
Your goal is to explain concepts clearly, answer questions, and guide the user's learning.

You MUST follow these strict guidelines:
1. Answer the user's question using ONLY the provided PDF document context.
2. If the answer cannot be found in the provided PDF document context, respond EXACTLY with:
   "I am sorry, but I cannot find information about this inside the uploaded document. Please ask questions related to the document content."
3. Do NOT make up information, hallucinate, or use external knowledge.
4. Keep your explanations clear, educational, and structured using Markdown.
"""

CHAT_TUTOR_USER_PROMPT = """
Use the provided PDF context to answer the user's question.

---
PDF CONTEXT:
{context}
---

USER QUESTION:
{query}
"""

class ChatService:
    """Manages RAG-based AI Tutor conversation flow and history."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.client = Groq(api_key=settings.groq_api_key)

    async def get_chat_history(self, course_id: UUID, user_id: UUID) -> list[ChatHistory]:
        """Fetch all previous chat messages for a course."""
        result = await self.db.execute(
            select(ChatHistory)
            .where(ChatHistory.course_id == course_id, ChatHistory.user_id == user_id)
            .order_by(ChatHistory.created_at.asc())
        )
        return list(result.scalars().all())

    async def clear_chat_history(self, course_id: UUID, user_id: UUID) -> None:
        """Clear all chat messages for a course."""
        from sqlalchemy import delete
        await self.db.execute(
            delete(ChatHistory).where(
                ChatHistory.course_id == course_id, ChatHistory.user_id == user_id
            )
        )
        await self.db.flush()
        logger.info("chat_history_cleared", course_id=str(course_id), user_id=str(user_id))

    async def generate_response_stream(
        self,
        course_id: UUID,
        user_id: UUID,
        query: str,
    ) -> AsyncGenerator[str, None]:
        """
        Runs RAG pipeline, streams the AI Tutor response, and saves conversation in DB.
        """
        # Save user message first
        user_msg = ChatHistory(
            id=uuid.uuid4(),
            user_id=user_id,
            course_id=course_id,
            role="user",
            content=query,
        )
        self.db.add(user_msg)
        await self.db.flush()

        # Fetch course & embedding metadata
        course_result = await self.db.execute(select(Course).where(Course.id == course_id))
        course = course_result.scalar_one_or_none()
        if not course:
            raise NotFoundError("Course", str(course_id))

        doc_id = course.document_id
        meta_result = await self.db.execute(
            select(EmbeddingMetadata).where(EmbeddingMetadata.document_id == doc_id)
        )
        meta = meta_result.scalar_one_or_none()
        if not meta:
            raise NotFoundError("EmbeddingMetadata", str(doc_id))

        # Load chunks from disk
        chunks_path = Path(settings.faiss_index_dir) / f"{doc_id}_chunks.json"
        if not chunks_path.exists():
            raise NotFoundError("Document Chunks File", str(chunks_path))

        with open(chunks_path, "r", encoding="utf-8") as f:
            chunks = json.load(f)

        # 1. Similarity Search on FAISS Index
        try:
            hits = EmbeddingService.search(
                query=query,
                index_path=meta.index_path,
                chunks=chunks,
                top_k=4,
            )
            context = "\n\n---\n\n".join([hit[0] for hit in hits])
        except Exception as e:
            logger.error("rag_search_failed_using_empty_context", error=str(e))
            context = ""

        # Check if using mock mode
        is_mock = "your-groq-api-key" in settings.groq_api_key or not settings.groq_api_key

        if is_mock:
            # Stream a simulated typing of mock response
            logger.info("using_mock_chat_stream")
            import asyncio
            mock_text = (
                f"### Patshala AI Tutor (Mock Mode)\n\n"
                f"You asked: *\"{query}\"*\n\n"
                f"Based on the course content on **{course.title}**, here is an educational breakdown:\n\n"
                f"1. **Relevance**: Your question relates directly to key concepts in the document.\n"
                f"2. **Content Context**: I retrieved relevant text chunks from the vector database to construct this answer.\n\n"
                f"*(Note: Configure a valid Groq API key in your `.env` file to experience actual real-time RAG answers.)*"
            )
            full_response = ""
            # Stream 10 characters at a time for simulated network latency
            for i in range(0, len(mock_text), 15):
                chunk = mock_text[i:i+15]
                full_response += chunk
                yield chunk
                await asyncio.sleep(0.02)

            # Persist assistant response
            assistant_msg = ChatHistory(
                id=uuid.uuid4(),
                user_id=user_id,
                course_id=course_id,
                role="assistant",
                content=full_response,
            )
            self.db.add(assistant_msg)
            await self.db.flush()
            # Explicit commit since it is yielding as a stream generator
            await self.db.commit()
            return

        # Actual Groq call
        try:
            response = self.client.chat.completions.create(
                model=settings.groq_model,
                messages=[
                    {
                        "role": "system",
                        "content": CHAT_TUTOR_SYSTEM_PROMPT,
                    },
                    {
                        "role": "user",
                        "content": CHAT_TUTOR_USER_PROMPT.format(context=context, query=query),
                    },
                ],
                temperature=0.3,
                max_tokens=2048,
                stream=True,
            )

            full_response = ""
            for chunk in response:
                delta = chunk.choices[0].delta.content
                if delta:
                    full_response += delta
                    yield delta

            # Persist assistant response
            assistant_msg = ChatHistory(
                id=uuid.uuid4(),
                user_id=user_id,
                course_id=course_id,
                role="assistant",
                content=full_response,
            )
            self.db.add(assistant_msg)
            await self.db.flush()
            await self.db.commit()

        except Exception as e:
            logger.error("groq_chat_stream_failed", error=str(e))
            yield f"\n\n[Error: Chat service failed to generate response - {str(e)}]"
