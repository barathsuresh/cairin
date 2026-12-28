"""Tests for merging search results."""

from cairin.models import Chunk, SearchResult
from cairin.retrieval.hybrid import reciprocal_rank_fusion


def ranking(*names: str) -> list[SearchResult]:
    """Create results from names such as "a1": the letter is the content, the digit the copy."""
    return [
        SearchResult(Chunk(name, name[0], "h", name[0], "s", "t", f"{name}.md", "H", 1), 9.0)
        for name in names
    ]


def test_chunks_found_by_both_searches_come_first():
    """A chunk in both lists beats the first chunk of a single list."""
    merged = reciprocal_rank_fusion([ranking("a1", "b1"), ranking("c1", "b1")])
    assert [result.chunk.chunk_id for result in merged] == ["b1", "a1", "c1"]
    assert merged[0].score == 2 / 62


def test_identical_text_is_returned_once():
    """Copies are merged, do not gain extra score, and do not push other chunks down."""
    merged = reciprocal_rank_fusion([ranking("a1", "a2", "b1")])
    assert [(result.chunk.chunk_id, result.score) for result in merged] == [
        ("a1", 1 / 61),
        ("b1", 1 / 62),
    ]
