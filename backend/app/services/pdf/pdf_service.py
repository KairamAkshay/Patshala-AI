"""
Patshala AI — PDF Service

Handles PDF file validation, storage, and text extraction using PyMuPDF.
Isolated service with no dependencies on other services.
"""

import io
import uuid
from pathlib import Path

import fitz  # PyMuPDF

from app.core.config import get_settings
from app.core.exceptions import FileProcessingError, ValidationError
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

# Maximum file size in bytes
MAX_FILE_SIZE = settings.max_upload_size_mb * 1024 * 1024


class PDFService:
    """Handles PDF validation, storage, and text extraction."""

    @staticmethod
    def validate_file(filename: str, file_size: int, content_type: str | None) -> None:
        """
        Validate an uploaded PDF file.

        Raises:
            ValidationError: If the file fails validation.
        """
        if not filename.lower().endswith(".pdf"):
            raise ValidationError(f"Invalid file type: '{filename}'. Only PDF files are accepted.")

        if content_type and content_type not in settings.allowed_file_types:
            raise ValidationError(f"Invalid content type: '{content_type}'. Expected 'application/pdf'.")

        if file_size > MAX_FILE_SIZE:
            raise ValidationError(
                f"File too large: {file_size / (1024 * 1024):.1f}MB. "
                f"Maximum allowed: {settings.max_upload_size_mb}MB."
            )

        if file_size == 0:
            raise ValidationError("File is empty.")

    @staticmethod
    def generate_storage_path(user_id: str, filename: str) -> str:
        """Generate a unique storage path for a PDF file."""
        unique_id = uuid.uuid4().hex[:12]
        safe_name = Path(filename).stem[:50]  # Truncate long filenames
        return f"{user_id}/{unique_id}_{safe_name}.pdf"

    @staticmethod
    def extract_text(file_bytes: bytes) -> tuple[str, int]:
        """
        Extract text from a PDF file using PyMuPDF.

        Args:
            file_bytes: Raw PDF file bytes.

        Returns:
            Tuple of (extracted_text, page_count).

        Raises:
            FileProcessingError: If text extraction fails.
        """
        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            page_count = len(doc)

            if page_count == 0:
                raise FileProcessingError("PDF has no pages.")

            text_parts: list[str] = []
            for page_num in range(page_count):
                page = doc[page_num]
                page_text = page.get_text("text")
                if page_text.strip():
                    text_parts.append(page_text)

            doc.close()

            full_text = "\n\n".join(text_parts)

            if not full_text.strip():
                raise FileProcessingError(
                    "Could not extract text from PDF. "
                    "The file may be scanned/image-based."
                )

            logger.info(
                "pdf_text_extracted",
                page_count=page_count,
                text_length=len(full_text),
            )

            return full_text, page_count

        except FileProcessingError:
            raise
        except Exception as e:
            logger.error("pdf_extraction_failed", error=str(e))
            raise FileProcessingError(f"Failed to extract text from PDF: {str(e)}")
