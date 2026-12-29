"""The interface that every vector store provides."""

from collections.abc import Sequence
from typing import Protocol

from cairin.models import Chunk, SearchResult


class VectorStore(Protocol):
    """Stores chunks with their vectors, and finds the chunks closest to a query vector."""

    def add(self, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]) -> None:
        """Store chunks with their vectors, given in the same order."""
        ...

    def delete_file(self, tier: str, source: str, file_path: str) -> None:
        """Remove every chunk of one file. Do nothing if there are none."""
        ...

    def search(
        self, vector: Sequence[float], limit: int, sources: Sequence[str] = ()
    ) -> list[SearchResult]:
        """Return the closest chunks, best first, from the named guides or from all."""
        ...
