"""Improves the order of search results with a second model."""

from collections.abc import Sequence
from dataclasses import replace
from typing import Protocol

from cairin.models import SearchResult


class Reranker(Protocol):
    """Puts search results into a better order."""

    def rerank(self, question: str, results: Sequence[SearchResult]) -> list[SearchResult]:
        """Return the same results, best first, with new scores."""
        ...


class LocalReranker:
    """
    Reads the question together with each passage, on this computer.

    The embedding model sees a question and a passage separately. A cross-encoder
    sees both at once, which is more accurate but too slow for a whole index, so
    it only sorts the candidates that the first search found.
    """

    def __init__(self, model_name: str) -> None:
        """Load the model. It is downloaded on first use."""
        from sentence_transformers import CrossEncoder

        self._model = CrossEncoder(model_name, max_length=512)
        # A batch pads every passage to the longest one. Only a GPU makes up for that.
        self._batch_size = 1 if self._model.device.type == "cpu" else 32

    def rerank(self, question: str, results: Sequence[SearchResult]) -> list[SearchResult]:
        """Return the results in order of the model's score, which may be negative."""
        if not results:
            return []
        scores = self._model.predict(
            [(question, result.chunk.text) for result in results],
            batch_size=self._batch_size,
            show_progress_bar=False,
        )
        scored = [
            replace(result, score=float(score))
            for result, score in zip(results, scores, strict=True)
        ]
        return sorted(scored, key=lambda result: result.score, reverse=True)
