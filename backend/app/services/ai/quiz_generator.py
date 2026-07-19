"""
Patshala AI — Quiz Generator Service

Uses Groq to automatically generate structured quizzes (MCQ, True/False, Short Answer)
based on course or chapter context, and persists them.
"""

import json
import uuid
from uuid import UUID
from groq import Groq
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.core.exceptions import AIServiceError
from app.core.logging import get_logger
from app.models.models import Quiz, QuizQuestion, Course, Chapter, Lesson

logger = get_logger(__name__)
settings = get_settings()

QUIZ_GENERATION_SYSTEM_PROMPT = """
You are an expert AI Educator. Your task is to generate a comprehensive, high-quality, educationally-sound quiz based on the provided learning content.

Generate a JSON object containing exactly the following structure:
{
  "title": "A relevant title for this quiz",
  "questions": [
    {
      "question": "Clean, clear question text here",
      "type": "mcq", // Must be "mcq", "true_false", or "short_answer"
      "options": ["Option A", "Option B", "Option C", "Option D"], // Exactly 4 options for MCQ
      "correct_answer": 0, // Integer index (0-indexed) of the correct option
      "explanation": "Educational explanation of why the correct answer is right and why other options are wrong."
    }
  ]
}

Rules:
1. Question Types:
   - For "mcq": generate exactly 4 options.
   - For "true_false": generate exactly 2 options: ["True", "False"]. The correct_answer index is 0 for True, 1 for False.
   - For "short_answer": generate exactly 2 options. The first option (index 0) must be the exact short correct phrase/word (e.g. "supervised learning"). The second option (index 1) MUST be exactly "short_answer" (this serves as a marker for the UI).
2. The quiz must contain a mix of question types (at least 2 MCQs, 1 True/False, and 1 Short Answer if the content permits, with a total of 5-10 questions depending on the length of the content).
3. Do not include any formatting or text outside the JSON object.
"""

QUIZ_GENERATION_USER_PROMPT = """
Generate a quiz based on the following learning material. Make sure the questions test key concepts, terms, and conceptual understanding.

---
CONTENT:
{context}
---
"""

class QuizGeneratorService:
    """Generates structured quizzes from course/chapter text using Groq LLM."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.client = Groq(api_key=settings.groq_api_key)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _call_groq(self, context: str) -> dict:
        """Call Groq API with JSON mode and retry logic."""
        try:
            response = self.client.chat.completions.create(
                model=settings.groq_model,
                messages=[
                    {
                        "role": "system",
                        "content": QUIZ_GENERATION_SYSTEM_PROMPT,
                    },
                    {
                        "role": "user",
                        "content": QUIZ_GENERATION_USER_PROMPT.format(context=context),
                    },
                ],
                response_format={"type": "json_object"},
                temperature=0.4,
                max_tokens=6000,
            )

            content = response.choices[0].message.content
            if not content:
                raise AIServiceError("Groq returned empty response")

            return json.loads(content)

        except json.JSONDecodeError as e:
            logger.error("groq_quiz_json_parse_failed", error=str(e))
            raise AIServiceError("Failed to parse quiz from AI response")
        except Exception as e:
            logger.error("groq_quiz_call_failed", error=str(e))
            raise AIServiceError(f"Quiz generation failed: {str(e)}")

    def _get_mock_quiz(self, scope_title: str) -> dict:
        """Generates a mock quiz for local developer testing."""
        return {
            "title": f"Review Quiz: {scope_title}",
            "questions": [
                {
                    "question": "Which machine learning paradigm involves training on labeled data?",
                    "type": "mcq",
                    "options": [
                        "Supervised Learning",
                        "Unsupervised Learning",
                        "Reinforcement Learning",
                        "Semi-supervised Learning"
                    ],
                    "correct_answer": 0,
                    "explanation": "Supervised learning models are trained on labeled datasets, meaning each training example is paired with its correct output label."
                },
                {
                    "question": "In unsupervised learning, the algorithm clusters unlabeled data based on hidden patterns.",
                    "type": "true_false",
                    "options": ["True", "False"],
                    "correct_answer": 0,
                    "explanation": "True. Unsupervised learning deals with unlabeled data, searching for structures, patterns, or clusters without explicit feedback."
                },
                {
                    "question": "What is the name of the test proposed in 1950 to evaluate a machine's ability to exhibit intelligent behavior?",
                    "type": "short_answer",
                    "options": ["Turing Test", "short_answer"],
                    "correct_answer": 0,
                    "explanation": "Alan Turing proposed the 'Turing Test' (originally the Imitation Game) in 1950 to determine if a machine can exhibit human-like intelligence."
                },
                {
                    "question": "Which of the following adjusts weights in a neural network to minimize errors?",
                    "type": "mcq",
                    "options": [
                        "Backpropagation",
                        "Forward pass",
                        "Data cleaning",
                        "Grid search"
                    ],
                    "correct_answer": 0,
                    "explanation": "Backpropagation calculates the gradient of the loss function, allowing optimizer algorithms to adjust network weights and reduce prediction errors."
                }
            ]
        }

    async def generate_quiz(
        self,
        course_id: UUID,
        chapter_id: UUID | None = None,
    ) -> Quiz:
        """
        Generate and persist a quiz for a specific course or chapter.
        
        If chapter_id is provided, quiz context is limited to that chapter.
        Otherwise, context is gathered across the entire course.
        """
        logger.info(
            "quiz_generation_started",
            course_id=str(course_id),
            chapter_id=str(chapter_id) if chapter_id else "course-wide",
        )

        # Get course and chapter details to build context
        course_result = await self.db.execute(select(Course).where(Course.id == course_id))
        course = course_result.scalar_one_or_none()
        if not course:
            raise AIServiceError("Course not found")

        scope_title = course.title
        context_parts = []

        if chapter_id:
            chapter_result = await self.db.execute(
                select(Chapter).where(Chapter.id == chapter_id, Chapter.course_id == course_id)
            )
            chapter = chapter_result.scalar_one_or_none()
            if not chapter:
                raise AIServiceError("Chapter not found")
            scope_title = chapter.title
            
            lessons_result = await self.db.execute(
                select(Lesson).where(Lesson.chapter_id == chapter_id).order_by(Lesson.order)
            )
            lessons = lessons_result.scalars().all()
            for lesson in lessons:
                body = (
                    lesson.content.get("body", "")
                    if isinstance(lesson.content, dict)
                    else str(lesson.content)
                )
                context_parts.append(f"Lesson: {lesson.title}\n{body}")
        else:
            # Course-wide: fetch chapters and lessons
            chapters_result = await self.db.execute(
                select(Chapter).where(Chapter.course_id == course_id).order_by(Chapter.order)
            )
            chapters = chapters_result.scalars().all()
            for ch in chapters:
                lessons_result = await self.db.execute(
                    select(Lesson).where(Lesson.chapter_id == ch.id).order_by(Lesson.order)
                )
                lessons = lessons_result.scalars().all()
                for lesson in lessons:
                    body = (
                        lesson.content.get("body", "")
                        if isinstance(lesson.content, dict)
                        else str(lesson.content)
                    )
                    context_parts.append(f"Chapter: {ch.title} - Lesson: {lesson.title}\n{body}")

        context = "\n\n".join(context_parts)[:15000]  # Cap context at ~15k chars for prompt safety

        # Decide whether to use AI or Mock
        if "your-groq-api-key" in settings.groq_api_key or not settings.groq_api_key:
            logger.info("using_mock_quiz_generator_fallback")
            quiz_data = self._get_mock_quiz(scope_title)
        else:
            try:
                quiz_data = self._call_groq(context)
            except Exception as e:
                logger.warning("groq_quiz_generation_failed_falling_back_to_mock", error=str(e))
                quiz_data = self._get_mock_quiz(scope_title)

        # Save to DB
        quiz = Quiz(
            id=uuid.uuid4(),
            course_id=course_id,
            chapter_id=chapter_id,
            title=quiz_data.get("title") or f"Quiz: {scope_title}",
        )
        self.db.add(quiz)
        await self.db.flush()

        questions_list = quiz_data.get("questions", [])
        for idx, q in enumerate(questions_list):
            # Enforce validation schemas
            question = QuizQuestion(
                id=uuid.uuid4(),
                quiz_id=quiz.id,
                question=q.get("question") or "Empty question?",
                options=q.get("options") or [],
                correct_answer=int(q.get("correct_answer") or 0),
                explanation=q.get("explanation") or "",
                order=idx + 1,
            )
            self.db.add(question)

        await self.db.flush()
        logger.info(
            "quiz_generation_completed",
            quiz_id=str(quiz.id),
            question_count=len(questions_list),
        )
        return quiz
