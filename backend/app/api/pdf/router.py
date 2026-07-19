"""
Patshala AI — PDF API Router

Handles PDF upload, processing trigger, and status checking.
"""

import json
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, UploadFile, File
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.dependencies import get_current_user
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.db.session import get_db
from app.models.models import User, UploadedDocument
from app.schemas.schemas import (
    DocumentResponse,
    DocumentStatusResponse,
    UploadResponse,
)
from app.services.pdf.pdf_service import PDFService
from app.services.pipeline import PipelineOrchestrator
from app.services.ai.course_generator import CourseGeneratorService

logger = get_logger(__name__)
settings = get_settings()
router = APIRouter()


@router.post("/upload", response_model=UploadResponse)
async def upload_pdf(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Upload a PDF file for processing.

    Validates the file, stores it locally, creates a DB record,
    and returns the document ID.
    """
    logger.info(
        "incoming_upload_request",
        user_id=str(current_user.id),
        email=current_user.email,
        filename=file.filename,
        content_type=file.content_type,
    )
    try:
        # Validate
        file_bytes = await file.read()
        PDFService.validate_file(
            filename=file.filename or "unknown.pdf",
            file_size=len(file_bytes),
            content_type=file.content_type,
        )

        # Generate storage path and save locally
        storage_path = PDFService.generate_storage_path(
            str(current_user.id), file.filename or "unknown.pdf"
        )
        local_path = Path(settings.upload_dir) / storage_path
        local_path.parent.mkdir(parents=True, exist_ok=True)
        with open(local_path, "wb") as f:
            f.write(file_bytes)

        # Create document record
        document = UploadedDocument(
            user_id=current_user.id,
            filename=local_path.name,
            original_filename=file.filename or "unknown.pdf",
            storage_path=str(local_path),
            file_size=len(file_bytes),
            status="uploaded",
        )
        db.add(document)
        await db.flush()

        logger.info(
            "pdf_upload_success",
            user_id=str(current_user.id),
            document_id=str(document.id),
            filename=file.filename,
            size=len(file_bytes),
        )

        return {
            "document_id": document.id,
            "filename": file.filename or "unknown.pdf",
            "message": "File uploaded successfully",
        }
    except Exception as e:
        logger.error(
            "pdf_upload_failed",
            user_id=str(current_user.id),
            filename=file.filename,
            error=str(e),
        )
        raise


@router.post("/{document_id}/process", response_model=DocumentResponse)
async def process_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UploadedDocument:
    """
    Trigger the full processing pipeline for an uploaded document.

    Pipeline: Extract → Clean → Chunk → Embed → Generate Course
    """
    # Fetch document
    result = await db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id,
            UploadedDocument.user_id == current_user.id,
        )
    )
    document = result.scalar_one_or_none()
    if not document:
        raise NotFoundError("Document", str(document_id))

    if document.status not in ("uploaded", "failed"):
        raise ValidationError(
            f"Document is already being processed (status: {document.status})"
        )

    # Read file bytes
    file_path = Path(document.storage_path)
    if not file_path.exists():
        raise NotFoundError("File on disk", document.storage_path)

    with open(file_path, "rb") as f:
        file_bytes = f.read()

    # Run pipeline
    orchestrator = PipelineOrchestrator(db)
    pipeline_result = await orchestrator.process_document(document_id, file_bytes)

    # Generate course
    course_generator = CourseGeneratorService(db)
    course = await course_generator.generate_course(
        document_id=document_id,
        user_id=current_user.id,
        chunks=pipeline_result["chunks"],
    )

    # Mark as completed
    document.status = "completed"
    await db.flush()

    logger.info(
        "document_processing_complete",
        document_id=str(document_id),
        course_id=str(course.id),
    )

    return document


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Get the current processing status of a document."""
    result = await db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id,
            UploadedDocument.user_id == current_user.id,
        )
    )
    document = result.scalar_one_or_none()
    if not document:
        raise NotFoundError("Document", str(document_id))

    # Map status to progress percentage
    status_progress = {
        "uploaded": 5,
        "extracting": 15,
        "cleaning": 30,
        "chunking": 45,
        "embedding": 60,
        "generating": 80,
        "completed": 100,
        "failed": 0,
    }

    status_steps = {
        "uploaded": "Waiting to start...",
        "extracting": "Extracting text from PDF...",
        "cleaning": "Cleaning and normalizing text...",
        "chunking": "Splitting into semantic chunks...",
        "embedding": "Generating vector embeddings...",
        "generating": "AI is creating your course...",
        "completed": "Course ready!",
        "failed": "Processing failed",
    }

    return {
        "document_id": document.id,
        "status": document.status,
        "progress": status_progress.get(document.status, 0),
        "current_step": status_steps.get(document.status, "Unknown"),
        "error_message": document.error_message,
    }


@router.get("/", response_model=list[DocumentResponse])
async def list_documents(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[UploadedDocument]:
    """List all documents for the current user."""
    result = await db.execute(
        select(UploadedDocument)
        .where(UploadedDocument.user_id == current_user.id)
        .order_by(UploadedDocument.created_at.desc())
    )
    return list(result.scalars().all())
