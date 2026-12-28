"""The interface that every embedding backend provides."""

from collections.abc import Sequence
from typing import Protocol


class Embedder(Protocol):
    """
    Converts text into vectors, so that texts with similar meanings are close.

    Documents and queries have separate methods, because some models expect
    them to be prepared differently. `max_tokens` is the longest text, in the
    model's own tokens, that is read completely.
    """

    model_name: str
    max_tokens: int

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one vector for each text, in the same order."""
        ...

    def embed_query(self, text: str) -> list[float]:
        """Return the vector for a search query."""
        ...
