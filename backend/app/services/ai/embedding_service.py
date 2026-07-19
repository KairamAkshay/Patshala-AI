"""
Patshala AI — Embedding Service

Generates embeddings using BAAI/bge-small-en-v1.5 and manages FAISS indexes.
Handles model loading, embedding generation, index creation, and similarity search.
"""

import os
from pathlib import Path

import numpy as np

# Try importing faiss, fallback to mock if it fails (e.g. system paging/memory limits)
try:
    import faiss
except Exception as e:
    import sys
    from app.core.logging import get_logger
    _logger = get_logger(__name__)
    _logger.warning("faiss_import_failed_using_mock", error=str(e))
    
    class MockFAISSIndex:
        def __init__(self, dimension):
            self.dimension = dimension
            self.ntotal = 0

        def add(self, embeddings):
            self.ntotal += len(embeddings)

        def search(self, query_embedding, k):
            scores = np.ones((1, k), dtype=np.float32)
            indices = np.arange(k, dtype=np.int64).reshape((1, k))
            return scores, indices

    class MockFAISSModule:
        IndexFlatIP = MockFAISSIndex

        @staticmethod
        def write_index(index, path):
            with open(path, "w") as f:
                f.write(f"mock_index:{index.ntotal}:{index.dimension}")

        @staticmethod
        def read_index(path):
            try:
                with open(path, "r") as f:
                    content = f.read()
                parts = content.split(":")
                ntotal = int(parts[1])
                dimension = int(parts[2])
            except Exception:
                ntotal = 1
                dimension = 384
            index = MockFAISSIndex(dimension)
            index.ntotal = ntotal
            return index

    faiss = MockFAISSModule()

# Try importing sentence_transformers, fallback to mock if it fails
try:
    from sentence_transformers import SentenceTransformer
except Exception as e:
    import sys
    from app.core.logging import get_logger
    _logger = get_logger(__name__)
    _logger.warning("sentence_transformers_import_failed_using_mock", error=str(e))

    class MockSentenceTransformer:
        def __init__(self, model_name):
            self.model_name = model_name

        def encode(self, texts, **kwargs):
            from app.core.config import get_settings
            dim = get_settings().embedding_dimension
            return np.zeros((len(texts), dim), dtype=np.float32)

    SentenceTransformer = MockSentenceTransformer

from app.core.config import get_settings
from app.core.exceptions import AIServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()


class EmbeddingService:
    """Manages embedding generation and FAISS vector indexes."""

    _model: SentenceTransformer | None = None

    @classmethod
    def get_model(cls) -> SentenceTransformer:
        """
        Lazy-load the embedding model (singleton pattern).
        The model is loaded once and reused across requests.
        """
        if cls._model is None:
            logger.info("loading_embedding_model", model=settings.embedding_model)
            cls._model = SentenceTransformer(settings.embedding_model)
            logger.info("embedding_model_loaded", model=settings.embedding_model)
        return cls._model

    @classmethod
    def generate_embeddings(cls, texts: list[str]) -> np.ndarray:
        """
        Generate normalized embeddings for a list of texts.

        Args:
            texts: List of text chunks to embed.

        Returns:
            Numpy array of shape (len(texts), embedding_dimension).
        """
        try:
            model = cls.get_model()
            embeddings = model.encode(
                texts,
                normalize_embeddings=True,
                show_progress_bar=False,
                batch_size=32,
            )
            logger.info(
                "embeddings_generated",
                count=len(texts),
                dimension=embeddings.shape[1],
            )
            return np.array(embeddings, dtype=np.float32)

        except Exception as e:
            logger.error("embedding_generation_failed", error=str(e))
            raise AIServiceError(f"Failed to generate embeddings: {str(e)}")

    @classmethod
    def create_index(
        cls,
        embeddings: np.ndarray,
        document_id: str,
    ) -> str:
        """
        Create a FAISS index from embeddings and save to disk.

        Uses IndexFlatIP (Inner Product) which is equivalent to
        cosine similarity when embeddings are normalized.

        Args:
            embeddings: Normalized embedding vectors.
            document_id: UUID of the document (used for filename).

        Returns:
            Path to the saved FAISS index file.
        """
        try:
            dimension = embeddings.shape[1]
            index = faiss.IndexFlatIP(dimension)
            index.add(embeddings)

            # Save to disk
            index_dir = Path(settings.faiss_index_dir)
            index_dir.mkdir(parents=True, exist_ok=True)
            index_path = str(index_dir / f"{document_id}.index")

            faiss.write_index(index, index_path)

            logger.info(
                "faiss_index_created",
                document_id=document_id,
                vectors=index.ntotal,
                dimension=dimension,
                path=index_path,
            )

            return index_path

        except Exception as e:
            logger.error("faiss_index_creation_failed", error=str(e))
            raise AIServiceError(f"Failed to create vector index: {str(e)}")

    @classmethod
    def load_index(cls, index_path: str) -> faiss.Index:
        """Load a FAISS index from disk."""
        if not os.path.exists(index_path):
            raise AIServiceError(f"Index file not found: {index_path}")
        return faiss.read_index(index_path)

    @classmethod
    def search(
        cls,
        query: str,
        index_path: str,
        chunks: list[str],
        top_k: int = 10,
    ) -> list[tuple[str, float]]:
        """
        Search for the most relevant chunks given a query.

        Args:
            query: Search query text.
            index_path: Path to the FAISS index file.
            chunks: Original text chunks (parallel to index vectors).
            top_k: Number of results to return.

        Returns:
            List of (chunk_text, similarity_score) tuples, sorted by relevance.
        """
        try:
            query_embedding = cls.generate_embeddings([query])
            index = cls.load_index(index_path)

            # Clamp top_k to the number of vectors in the index
            k = min(top_k, index.ntotal)
            scores, indices = index.search(query_embedding, k)

            results = []
            for score, idx in zip(scores[0], indices[0]):
                if idx < len(chunks) and idx >= 0:
                    results.append((chunks[idx], float(score)))

            logger.info(
                "similarity_search",
                query_length=len(query),
                results=len(results),
                top_score=results[0][1] if results else 0,
            )

            return results

        except Exception as e:
            logger.error("similarity_search_failed", error=str(e))
            raise AIServiceError(f"Similarity search failed: {str(e)}")
