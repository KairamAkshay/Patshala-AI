"""
Patshala AI — Pipeline Orchestrator

Orchestrates the full PDF processing pipeline:
Upload → Validate → Extract → Clean → Chunk → Embed → Index

Each step updates the document status in the database.
"""

import json
from pathlib import Path
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import FileProcessingError, NotFoundError
from app.core.logging import get_logger
from app.models.models import UploadedDocument, EmbeddingMetadata
from app.services.pdf.pdf_service import PDFService
from app.services.pdf.text_processor import TextProcessor
from app.services.pdf.chunking_service import ChunkingService
from app.services.ai.embedding_service import EmbeddingService

logger = get_logger(__name__)
settings = get_settings()


class PipelineOrchestrator:
    """Orchestrates the end-to-end document processing pipeline."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.pdf_service = PDFService()
        self.text_processor = TextProcessor()
        self.chunking_service = ChunkingService()

    async def _update_status(
        self,
        document_id: UUID,
        status: str,
        error_message: str | None = None,
    ) -> None:
        """Update document processing status in the database."""
        values = {"status": status}
        if error_message:
            values["error_message"] = error_message
        await self.db.execute(
            update(UploadedDocument)
            .where(UploadedDocument.id == document_id)
            .values(**values)
        )
        await self.db.flush()
        logger.info("pipeline_status_update", document_id=str(document_id), status=status)

    async def process_document(
        self,
        document_id: UUID,
        file_bytes: bytes,
    ) -> dict:
        """
        Run the full processing pipeline for a document.

        Args:
            document_id: UUID of the uploaded document.
            file_bytes: Raw PDF file bytes.

        Returns:
            Dict with processing results (chunk_count, page_count, index_path).
        """
        try:
            # Step 1: Extract text
            await self._update_status(document_id, "extracting")
            raw_text, page_count = self.pdf_service.extract_text(file_bytes)

            # Update page count
            await self.db.execute(
                update(UploadedDocument)
                .where(UploadedDocument.id == document_id)
                .values(page_count=page_count)
            )
            await self.db.flush()

            # Step 2: Clean text
            await self._update_status(document_id, "cleaning")
            cleaned_text = self.text_processor.clean(raw_text)

            # Step 3: Chunk text
            await self._update_status(document_id, "chunking")
            chunks = self.chunking_service.chunk_text(cleaned_text)

            if not chunks:
                raise FileProcessingError(
                    "No meaningful text chunks could be extracted from the document."
                )

            # Save chunks to disk for later retrieval
            chunks_dir = Path(settings.faiss_index_dir)
            chunks_dir.mkdir(parents=True, exist_ok=True)
            chunks_path = str(chunks_dir / f"{document_id}_chunks.json")
            with open(chunks_path, "w", encoding="utf-8") as f:
                json.dump(chunks, f, ensure_ascii=False)

            # Step 4: Generate embeddings
            await self._update_status(document_id, "embedding")
            embeddings = EmbeddingService.generate_embeddings(chunks)

            # Step 5: Create FAISS index
            index_path = EmbeddingService.create_index(
                embeddings, str(document_id)
            )

            # Step 6: Save embedding metadata
            embedding_meta = EmbeddingMetadata(
                document_id=document_id,
                chunk_count=len(chunks),
                model_name=settings.embedding_model,
                index_path=index_path,
                dimension=settings.embedding_dimension,
            )
            self.db.add(embedding_meta)

            # Mark as ready for course generation
            await self._update_status(document_id, "generating")

            logger.info(
                "pipeline_completed",
                document_id=str(document_id),
                page_count=page_count,
                chunk_count=len(chunks),
            )

            return {
                "page_count": page_count,
                "chunk_count": len(chunks),
                "index_path": index_path,
                "chunks": chunks,
            }

        except FileProcessingError:
            await self._update_status(
                document_id, "failed", error_message=str(FileProcessingError)
            )
            raise
        except Exception as e:
            error_msg = f"Pipeline failed: {str(e)}"
            await self._update_status(document_id, "failed", error_message=error_msg)
            logger.exception("pipeline_failed", document_id=str(document_id))
            raise FileProcessingError(error_msg)
