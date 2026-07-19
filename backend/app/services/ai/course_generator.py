"""
Patshala AI — Course Generator Service

Uses Groq API to generate structured courses from document chunks.
Handles context assembly, LLM calls, response parsing, and persistence.
"""

import json
import uuid
from uuid import UUID

from groq import Groq
from sqlalchemy.ext.asyncio import AsyncSession
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.core.exceptions import AIServiceError
from app.core.logging import get_logger
from app.models.models import Course, Chapter, Lesson
from app.schemas.schemas import CourseStructure
from app.services.ai.prompts import (
    COURSE_GENERATION_SYSTEM_PROMPT,
    COURSE_GENERATION_USER_PROMPT,
)

logger = get_logger(__name__)
settings = get_settings()


class CourseGeneratorService:
    """Generates structured courses from document content using Groq LLM."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.client = Groq(api_key=settings.groq_api_key)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _call_groq(self, context: str) -> dict:
        """
        Call Groq API with retry logic for reliability.

        Uses JSON mode to ensure valid JSON output.
        """
        try:
            response = self.client.chat.completions.create(
                model=settings.groq_model,
                messages=[
                    {
                        "role": "system",
                        "content": COURSE_GENERATION_SYSTEM_PROMPT,
                    },
                    {
                        "role": "user",
                        "content": COURSE_GENERATION_USER_PROMPT.format(
                            context=context
                        ),
                    },
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=8000,
            )

            content = response.choices[0].message.content
            if not content:
                raise AIServiceError("Groq returned empty response")

            return json.loads(content)

        except json.JSONDecodeError as e:
            logger.error("groq_json_parse_failed", error=str(e))
            raise AIServiceError("Failed to parse course structure from AI response")
        except Exception as e:
            logger.error("groq_call_failed", error=str(e))
            raise AIServiceError(f"Course generation failed: {str(e)}")

    def _build_context(self, chunks: list[str], max_tokens: int = 6000) -> str:
        """
        Build context from chunks, staying within token budget.

        Takes chunks in order (assumed most relevant first) and concatenates
        until the approximate token budget is reached.
        """
        context_parts: list[str] = []
        estimated_tokens = 0

        for chunk in chunks:
            # Rough estimate: 1 token ≈ 4 characters
            chunk_tokens = len(chunk) // 4
            if estimated_tokens + chunk_tokens > max_tokens:
                break
            context_parts.append(chunk)
            estimated_tokens += chunk_tokens

        return "\n\n---\n\n".join(context_parts)

    async def generate_course(
        self,
        document_id: UUID,
        user_id: UUID,
        chunks: list[str],
    ) -> Course:
        """
        Generate a complete course from document chunks and persist it.

        Args:
            document_id: UUID of the source document.
            user_id: UUID of the requesting user.
            chunks: Text chunks from the document.

        Returns:
            The persisted Course ORM object.
        """
        logger.info(
            "course_generation_started",
            document_id=str(document_id),
            chunk_count=len(chunks),
        )

        # Build context from chunks
        context = self._build_context(chunks)

        # Use local mock course generator if Groq API key is a placeholder
        if "your-groq-api-key" in settings.groq_api_key or not settings.groq_api_key:
            logger.info("using_mock_course_generator_fallback")
            raw_course = {
                "title": "Introduction to Artificial Intelligence (Local Mock)",
                "description": "A comprehensive introductory course on the foundations, history, and applications of Artificial Intelligence.",
                "difficulty": "beginner",
                "estimated_hours": 4.5,
                "learning_objectives": [
                    "Understand core concepts of AI and Machine Learning",
                    "Explain the difference between supervised and unsupervised learning",
                    "Describe the basics of Neural Networks and NLP"
                ],
                "prerequisites": ["Basic computer literacy"],
                "chapters": [
                    {
                        "title": "Foundations of AI",
                        "order": 1,
                        "summary": "Introduction to artificial intelligence definitions, Turing test, and main goals.",
                        "lessons": [
                            {
                                "title": "What is Intelligence?",
                                "order": 1,
                                "content": "### What is Intelligence?\n\nArtificial Intelligence (AI) refers to the simulation of human intelligence in machines that are programmed to think like humans and mimic their actions.\n\n#### Key Milestones:\n- **1950**: Alan Turing publishes 'Computing Machinery and Intelligence' introducing the Turing Test.\n- **1956**: Dartmouth Workshop launches the field of AI research.\n\nIn this course, we explore different architectures, from traditional expert systems to modern deep neural networks.",
                                "key_concepts": ["Turing Test", "Dartmouth Workshop", "Symbolic AI"],
                                "examples": ["Chess-playing computers", "Rule-based medical diagnostic systems"],
                                "key_takeaways": ["AI is a broad field encompassing machine learning, deep learning, robotics, and NLP."]
                            },
                            {
                                "title": "Supervised vs. Unsupervised Learning",
                                "order": 2,
                                "content": "### Machine Learning Paradigms\n\nMachine learning is a subset of AI that allows computers to learn from data without being explicitly programmed.\n\n#### Supervised Learning\nIn supervised learning, the model is trained on labeled data. The goal is to learn a mapping function from input to output.\n\n#### Unsupervised Learning\nIn unsupervised learning, the model is trained on unlabeled data. It seeks to discover hidden patterns or structures.",
                                "key_concepts": ["Labeled Data", "Clustering", "Feature extraction"],
                                "examples": ["Spam filtering (supervised)", "Customer segmentation (unsupervised)"],
                                "key_takeaways": ["Supervised learning maps inputs to outputs; unsupervised learning finds hidden structures in unlabeled data."]
                            }
                        ]
                    },
                    {
                        "title": "Neural Networks & Modern AI",
                        "order": 2,
                        "summary": "Deep dive into perceptrons, deep neural networks, and generative models.",
                        "lessons": [
                            {
                                "title": "Neurons and Perceptrons",
                                "order": 1,
                                "content": "### Neural Networks\n\nAn artificial neural network (ANN) is a computing system inspired by the biological neural networks that constitute animal brains.\n\n#### Structure of a Neuron:\n1. **Inputs**: Features or signals from previous layers.\n2. **Weights**: Multipliers that adjust the strength of the input.\n3. **Bias**: Shift value added to the weighted sum.\n4. **Activation Function**: Decides whether the neuron should fire.",
                                "key_concepts": ["Perceptron", "Activation Function", "Backpropagation"],
                                "examples": ["Simple logic gate implementation using perceptrons"],
                                "key_takeaways": ["Neural networks learn by adjusting weights through error backpropagation."]
                            }
                        ]
                    }
                ]
            }
        else:
            # Call Groq for course generation
            raw_course = self._call_groq(context)

        # Validate against our schema
        try:
            course_data = CourseStructure(**raw_course)
        except Exception as e:
            logger.error("course_validation_failed", error=str(e))
            raise AIServiceError(f"Generated course structure is invalid: {str(e)}")

        # Persist to database
        course = Course(
            id=uuid.uuid4(),
            document_id=document_id,
            user_id=user_id,
            title=course_data.title,
            description=course_data.description,
            difficulty=course_data.difficulty,
            estimated_hours=course_data.estimated_hours,
            learning_objectives=course_data.learning_objectives,
            prerequisites=course_data.prerequisites,
            structure=raw_course,
        )
        self.db.add(course)

        # Persist chapters and lessons
        for chapter_data in course_data.chapters:
            chapter = Chapter(
                id=uuid.uuid4(),
                course_id=course.id,
                title=chapter_data.title,
                summary=chapter_data.summary,
                order=chapter_data.order,
            )
            self.db.add(chapter)

            for lesson_data in chapter_data.lessons:
                lesson = Lesson(
                    id=uuid.uuid4(),
                    chapter_id=chapter.id,
                    title=lesson_data.title,
                    content={
                        "body": lesson_data.content,
                        "key_concepts": lesson_data.key_concepts,
                        "examples": lesson_data.examples,
                        "key_takeaways": lesson_data.key_takeaways,
                    },
                    order=lesson_data.order,
                )
                self.db.add(lesson)

        await self.db.flush()

        logger.info(
            "course_generated",
            course_id=str(course.id),
            title=course_data.title,
            chapters=len(course_data.chapters),
        )

        return course
