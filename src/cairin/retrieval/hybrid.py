"""Combines search by meaning with search by exact words."""

import logging
from collections.abc import Iterable, Sequence
from threading import Lock
from time import perf_counter

from cairin.config import Settings
from cairin.embeddings.base import Embedder
from cairin.models import SearchResult
from cairin.retrieval.rerank import Reranker
from cairin.store.base import VectorStore
from cairin.store.bm25 import BM25Index

logger = logging.getLogger(__name__)


def reciprocal_rank_fusion(
    rankings: Iterable[Sequence[SearchResult]], k: int = 60
) -> list[SearchResult]:
    """
    Merge several ranked lists into one, best first.

    Cosine and BM25 scores use different scales and cannot be added. This uses
    only positions: a chunk receives 1 / (k + rank) from each list in which it
    appears. The usual value of 60 stops the first position from dominating.

    Chunks with identical text count as one, because repeated text would take
    up result positions without adding information.
    """
    scores: dict[str, float] = {}
    chunks = {}
    for ranking in rankings:
        unique = dict.fromkeys(result.chunk.content_hash for result in ranking)
        for rank, content_hash in enumerate(unique, start=1):
            scores[content_hash] = scores.get(content_hash, 0) + 1 / (k + rank)
        for result in ranking:
            chunks.setdefault(result.chunk.content_hash, result.chunk)
    best_first = sorted(scores, key=scores.__getitem__, reverse=True)
    return [SearchResult(chunks[key], scores[key]) for key in best_first]


class HybridRetriever:
    """Runs both searches for a question and returns the merged results."""

    def __init__(
        self,
        settings: Settings,
        embedder: Embedder,
        vectors: VectorStore,
        lexical: BM25Index,
        reranker: Reranker | None = None,
    ) -> None:
        """Keep the search components and the configured result limits."""
        self._settings = settings
        self._embedder = embedder
        self._vectors = vectors
        self._lexical = lexical
        self._reranker = reranker
        self._lock = Lock()

    def search(self, question: str, sources: Sequence[str] = ()) -> list[SearchResult]:
        """
        Return the most relevant chunks for a question, best first.

        `sources` limits the search to the named guides; an empty list means all.
        Searches run one at a time, because the models and the database connection
        are shared between the threads of the API.
        """
        start = perf_counter()
        with self._lock:
            began = perf_counter()
            by_meaning = self._vectors.search(
                self._embedder.embed_query(question), self._settings.vector_top_k, sources
            )
            by_words = self._lexical.search(question, self._settings.bm25_top_k, sources)
            results = reciprocal_rank_fusion([by_meaning, by_words])
            found = perf_counter()
            if self._reranker:
                results = self._reranker.rerank(question, results)
            end = perf_counter()
        logger.info(
            "Search: waited %.2f s, both indexes %.2f s, reranking %.2f s",
            *(began - start, found - began, end - found),
        )
        return results[: self._settings.final_top_k]
