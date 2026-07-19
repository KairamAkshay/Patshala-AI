"""
Patshala AI — Text Processor

Cleans and normalizes extracted PDF text for optimal chunking and embedding.
Removes artifacts, normalizes whitespace, fixes encoding issues.
"""

import re
import unicodedata

from app.core.logging import get_logger

logger = get_logger(__name__)


class TextProcessor:
    """Cleans raw PDF text into a normalized, chunk-ready format."""

    # Patterns for common PDF artifacts
    _HEADER_FOOTER_PATTERN = re.compile(
        r"^(?:page\s*\d+|©.*|all rights reserved.*|\d+\s*$)",
        re.IGNORECASE | re.MULTILINE,
    )
    _MULTIPLE_NEWLINES = re.compile(r"\n{3,}")
    _MULTIPLE_SPACES = re.compile(r"[ \t]{2,}")
    _HYPHENATION = re.compile(r"(\w+)-\n(\w+)")
    _BULLET_NORMALIZE = re.compile(r"^[•●○■□▪▫–—]\s*", re.MULTILINE)

    @classmethod
    def clean(cls, raw_text: str) -> str:
        """
        Clean raw PDF text through a multi-step pipeline.

        Steps:
        1. Normalize Unicode
        2. Fix hyphenated line breaks
        3. Remove headers/footers
        4. Normalize bullets
        5. Collapse whitespace
        6. Strip leading/trailing whitespace per line

        Args:
            raw_text: Raw text extracted from PDF.

        Returns:
            Cleaned, normalized text ready for chunking.
        """
        if not raw_text or not raw_text.strip():
            return ""

        text = raw_text

        # 1. Unicode normalization (NFC form)
        text = unicodedata.normalize("NFC", text)

        # 2. Fix hyphenated words split across lines
        text = cls._HYPHENATION.sub(r"\1\2", text)

        # 3. Remove common headers/footers
        text = cls._HEADER_FOOTER_PATTERN.sub("", text)

        # 4. Normalize bullet points to standard dash
        text = cls._BULLET_NORMALIZE.sub("- ", text)

        # 5. Replace smart quotes and special chars
        replacements = {
            "\u2018": "'",   # Left single quote
            "\u2019": "'",   # Right single quote
            "\u201c": '"',   # Left double quote
            "\u201d": '"',   # Right double quote
            "\u2013": "-",   # En dash
            "\u2014": " - ", # Em dash
            "\u2026": "...", # Ellipsis
            "\u00a0": " ",   # Non-breaking space
            "\t": " ",       # Tab to space
        }
        for old, new in replacements.items():
            text = text.replace(old, new)

        # 6. Collapse multiple spaces into single
        text = cls._MULTIPLE_SPACES.sub(" ", text)

        # 7. Collapse excessive newlines
        text = cls._MULTIPLE_NEWLINES.sub("\n\n", text)

        # 8. Strip whitespace from each line
        lines = [line.strip() for line in text.split("\n")]
        text = "\n".join(lines)

        # 9. Remove empty lines at start/end
        text = text.strip()

        original_length = len(raw_text)
        cleaned_length = len(text)
        reduction = (
            ((original_length - cleaned_length) / original_length * 100)
            if original_length > 0
            else 0
        )

        logger.info(
            "text_cleaned",
            original_length=original_length,
            cleaned_length=cleaned_length,
            reduction_percent=f"{reduction:.1f}%",
        )

        return text
