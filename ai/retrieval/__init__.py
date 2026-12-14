"""Vector storage and citation-preserving guideline retrieval."""

from ai.retrieval.service import (
    Citation,
    RetrievalResult,
    RetrievalService,
    RetrievedPassage,
)
from ai.retrieval.store import (
    ChromaVectorStore,
    InMemoryVectorStore,
    VectorMatch,
    VectorStore,
    build_vector_store,
)

__all__ = [
    "ChromaVectorStore",
    "Citation",
    "InMemoryVectorStore",
    "RetrievalResult",
    "RetrievalService",
    "RetrievedPassage",
    "VectorMatch",
    "VectorStore",
    "build_vector_store",
]
