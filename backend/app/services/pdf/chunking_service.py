"""
Patshala AI — Chunking Service

Splits cleaned text into semantically meaningful chunks for embedding.
Uses tiktoken for accurate token counting and respects paragraph boundaries.
"""

import tiktoken

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()


class ChunkingService:
    """Splits text into token-bounded chunks with overlap."""

    def __init__(
        self,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
    ):
        self.chunk_size = chunk_size or settings.chunk_size
        self.chunk_overlap = chunk_overlap or settings.chunk_overlap
        self.encoder = tiktoken.get_encoding("cl100k_base")

    def count_tokens(self, text: str) -> int:
        """Count tokens in a string using tiktoken."""
        return len(self.encoder.encode(text))

    def chunk_text(self, text: str) -> list[str]:
        """
        Split text into chunks that respect token limits and paragraph boundaries.

        Strategy:
        1. Split by paragraphs (double newline)
        2. Greedily accumulate paragraphs until chunk_size is reached
        3. When limit is hit, finalize chunk and start new one with overlap

        Args:
            text: Cleaned text to chunk.

        Returns:
            List of text chunks, each within chunk_size tokens.
        """
        if not text.strip():
            return []

        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

        chunks: list[str] = []
        current_paragraphs: list[str] = []
        current_tokens = 0

        for paragraph in paragraphs:
            para_tokens = self.count_tokens(paragraph)

            # If a single paragraph exceeds chunk_size, split it by sentences
            if para_tokens > self.chunk_size:
                # Flush current buffer first
                if current_paragraphs:
                    chunks.append("\n\n".join(current_paragraphs))
                    current_paragraphs = []
                    current_tokens = 0

                # Split large paragraph into smaller pieces
                sentence_chunks = self._split_large_paragraph(paragraph)
                chunks.extend(sentence_chunks)
                continue

            # Check if adding this paragraph exceeds the limit
            if current_tokens + para_tokens > self.chunk_size:
                # Finalize current chunk
                chunks.append("\n\n".join(current_paragraphs))

                # Start new chunk with overlap from the tail of the previous
                overlap_paragraphs = self._get_overlap_paragraphs(
                    current_paragraphs
                )
                current_paragraphs = overlap_paragraphs + [paragraph]
                current_tokens = sum(
                    self.count_tokens(p) for p in current_paragraphs
                )
            else:
                current_paragraphs.append(paragraph)
                current_tokens += para_tokens

        # Don't forget the last chunk
        if current_paragraphs:
            chunks.append("\n\n".join(current_paragraphs))

        logger.info(
            "text_chunked",
            total_chunks=len(chunks),
            avg_tokens=sum(self.count_tokens(c) for c in chunks) // max(len(chunks), 1),
            chunk_size=self.chunk_size,
            overlap=self.chunk_overlap,
        )

        return chunks

    def _split_large_paragraph(self, paragraph: str) -> list[str]:
        """Split a paragraph that exceeds chunk_size into sentence-level chunks."""
        # Split by sentence-ending punctuation
        sentences = []
        current = ""
        for char in paragraph:
            current += char
            if char in ".!?" and len(current) > 20:
                sentences.append(current.strip())
                current = ""
        if current.strip():
            sentences.append(current.strip())

        chunks: list[str] = []
        current_group: list[str] = []
        current_tokens = 0

        for sentence in sentences:
            sent_tokens = self.count_tokens(sentence)
            if current_tokens + sent_tokens > self.chunk_size and current_group:
                chunks.append(" ".join(current_group))
                current_group = []
                current_tokens = 0
            current_group.append(sentence)
            current_tokens += sent_tokens

        if current_group:
            chunks.append(" ".join(current_group))

        return chunks

    def _get_overlap_paragraphs(self, paragraphs: list[str]) -> list[str]:
        """Get paragraphs from the end that fit within the overlap token budget."""
        overlap_paragraphs: list[str] = []
        overlap_tokens = 0

        for para in reversed(paragraphs):
            para_tokens = self.count_tokens(para)
            if overlap_tokens + para_tokens > self.chunk_overlap:
                break
            overlap_paragraphs.insert(0, para)
            overlap_tokens += para_tokens

        return overlap_paragraphs
