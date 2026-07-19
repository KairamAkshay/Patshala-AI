"""
Patshala AI — Search Service

Implements hybrid semantic search:
1. Generates search query embedding.
2. Performs similarity search against document FAISS index.
3. Cross-references matching chunks with lessons/chapters text.
4. Performs direct keyword relevancy matching on titles, concepts, and content.
5. Ranks and returns top matching chapters and lessons with context snippets.
"""

import json
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.models.models import Course, Chapter, Lesson, EmbeddingMetadata
from app.services.ai.embedding_service import EmbeddingService
from app.schemas.schemas import SearchHit

logger = get_logger(__name__)
settings = get_settings()

class SearchService:
    """Provides semantic and keyword search across course chapters and lessons."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def search_course(
        self,
        course_id: UUID,
        query: str,
        top_k: int = 5,
    ) -> list[SearchHit]:
        """
        Search course contents (chapters/lessons) using semantic similarity and keyword ranking.
        """
        logger.info("search_started", course_id=str(course_id), query=query)

        # Get course
        course_result = await self.db.execute(select(Course).where(Course.id == course_id))
        course = course_result.scalar_one_or_none()
        if not course:
            raise NotFoundError("Course", str(course_id))

        # Get chapters and lessons
        chapters_result = await self.db.execute(
            select(Chapter).where(Chapter.course_id == course_id).order_by(Chapter.order)
        )
        chapters = list(chapters_result.scalars().all())
        chapter_map = {ch.id: ch for ch in chapters}
        chapter_indices = {ch.id: idx for idx, ch in enumerate(chapters)}

        lessons_list = []
        for ch in chapters:
            lessons_result = await self.db.execute(
                select(Lesson).where(Lesson.chapter_id == ch.id).order_by(Lesson.order)
            )
            lessons = list(lessons_result.scalars().all())
            for idx, lesson in enumerate(lessons):
                lessons_list.append((ch.id, idx, lesson))

        # 1. Try vector/FAISS similarity search
        faiss_hits = []
        doc_id = course.document_id
        meta_result = await self.db.execute(
            select(EmbeddingMetadata).where(EmbeddingMetadata.document_id == doc_id)
        )
        meta = meta_result.scalar_one_or_none()

        if meta:
            chunks_path = Path(settings.faiss_index_dir) / f"{doc_id}_chunks.json"
            if chunks_path.exists():
                try:
                    with open(chunks_path, "r", encoding="utf-8") as f:
                        chunks = json.load(f)
                    
                    faiss_hits = EmbeddingService.search(
                        query=query,
                        index_path=meta.index_path,
                        chunks=chunks,
                        top_k=5,
                    )
                except Exception as e:
                    logger.warning("search_faiss_failed_falling_back_to_text_only", error=str(e))

        # 2. Score and rank lessons
        query_words = [w.lower() for w in query.split() if len(w) > 2]
        scored_results = []

        for ch_id, l_idx, lesson in lessons_list:
            score = 0.0
            matched_snippets = []

            title_lower = lesson.title.lower()
            body = (
                lesson.content.get("body", "")
                if isinstance(lesson.content, dict)
                else str(lesson.content)
            )
            body_lower = body.lower()

            concepts = (
                lesson.content.get("key_concepts", [])
                if isinstance(lesson.content, dict)
                else getattr(lesson, "key_concepts", [])
            )
            concepts_lower = [c.lower() for c in concepts]

            takeaways = (
                lesson.content.get("key_takeaways", [])
                if isinstance(lesson.content, dict)
                else getattr(lesson, "key_takeaways", [])
            )
            takeaways_lower = [t.lower() for t in takeaways]

            # Keyword scoring
            for word in query_words:
                if word in title_lower:
                    score += 2.0
                for c in concepts_lower:
                    if word in c:
                        score += 1.0
                for t in takeaways_lower:
                    if word in t:
                        score += 0.8
                if word in body_lower:
                    score += 0.5
                    # Extract a matching snippet
                    idx = body_lower.find(word)
                    start = max(0, idx - 40)
                    end = min(len(body), idx + 80)
                    matched_snippets.append(f"...{body[start:end]}...")

            # FAISS similarity match reinforcement
            for chunk_text, sim_score in faiss_hits:
                # If the lesson contains words or concepts present in the top semantic chunk, reinforce the score
                # Let's check overlap of key terms
                chunk_words = set([w.lower() for w in chunk_text.split() if len(w) > 4])
                lesson_words = set(title_lower.split() + [w for c in concepts_lower for w in c.split()])
                overlap = chunk_words.intersection(lesson_words)
                if len(overlap) > 0:
                    score += float(sim_score) * 1.5
                    # Extract snippet from matching chunk
                    if not matched_snippets:
                        matched_snippets.append(chunk_text[:120] + "...")

            # Chapter matches
            chapter = chapter_map[ch_id]
            ch_idx = chapter_indices[ch_id]

            if score > 0:
                snippet = matched_snippets[0] if matched_snippets else (body[:120] + "...")
                # Normalize snippet whitespace
                snippet = " ".join(snippet.split())
                
                hit = SearchHit(
                    type="lesson",
                    id=lesson.id,
                    title=lesson.title,
                    chapter_title=chapter.title,
                    chapter_index=ch_idx,
                    lesson_index=l_idx,
                    snippet=snippet,
                    score=round(score, 2),
                )
                scored_results.append(hit)

        # Also search chapter summaries
        for idx, ch in enumerate(chapters):
            score = 0.0
            title_lower = ch.title.lower()
            summary = ch.summary or ""
            summary_lower = summary.lower()

            for word in query_words:
                if word in title_lower:
                    score += 1.5
                if word in summary_lower:
                    score += 0.5

            if score > 0:
                hit = SearchHit(
                    type="chapter",
                    id=ch.id,
                    title=ch.title,
                    chapter_title=None,
                    chapter_index=idx,
                    lesson_index=None,
                    snippet=summary[:120] + "..." if summary else "Chapter overview.",
                    score=round(score, 2),
                )
                scored_results.append(hit)

        # Sort by score descending
        scored_results.sort(key=lambda x: x.score, reverse=True)

        logger.info("search_completed", hits_found=len(scored_results))
        return scored_results[:top_k]
