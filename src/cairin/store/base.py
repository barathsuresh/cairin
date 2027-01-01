"""The interfaces that every search index provides, locally and in PostgreSQL."""

from collections.abc import Sequence
from typing import Protocol

from cairin.models import SearchResult


class VectorSearch(Protocol):
    """Finds the chunks closest to a query vector."""

    def search(
        self, vector: Sequence[float], limit: int, sources: Sequence[str] = ()
    ) -> list[SearchResult]:
        """Return the closest chunks, best first, from the named guides or from all."""
        ...


class WordSearch(Protocol):
    """Finds chunks by their exact words, and knows which guides are indexed."""

    def guides(self) -> list[tuple[str, str]]:
        """Return the tier and name of every indexed guide, in alphabetical order."""
        ...

    def search(self, question: str, limit: int, sources: Sequence[str] = ()) -> list[SearchResult]:
        """Return the best matching chunks, best first, from the named guides or from all."""
        ...
