"""Tests for ingestion, with real indexes in a temporary folder and a fake embedder."""

import re

import pytest

from cairin.retrieval.hybrid import HybridRetriever
from cairin.store.vector import ChromaStore


def test_only_changes_are_indexed_and_no_old_chunks_remain(workspace):
    """Unchanged files are skipped; edited and deleted files leave nothing behind."""
    assert workspace.ingest() == (0, 2, 0)

    (workspace.pages / "one.md").write_text("# One\nzzz cherry")
    (workspace.pages / "two.md").unlink()

    assert workspace.ingest() == (1, 0, 1)
    assert workspace.vector_texts() == {"One\n\nzzz cherry"}
    assert workspace.lexical.search("apple banana", 10) == []


def test_new_chunk_settings_index_everything_again(workspace):
    """Chunks made with other settings are replaced, even if the files are the same."""
    workspace.settings.chunk_size = 300
    assert workspace.ingest() == (2, 0, 0)


def test_interrupted_file_is_indexed_again(workspace, monkeypatch):
    """If saving stops after the vector store was updated, the next run repairs the file."""
    (workspace.pages / "one.md").write_text("# One\nzzz cherry")
    with monkeypatch.context() as patch:
        patch.setattr(workspace.lexical, "replace_file", lambda *_: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            workspace.ingest()

    assert workspace.ingest() == (1, 1, 0)
    assert workspace.vector_texts() == {"One\n\nzzz cherry", "Two\n\nyyy banana"}


def test_empty_corpus_does_not_clear_the_index(workspace):
    """A tier without files is reported as an error, and the index is kept."""
    for page in workspace.pages.iterdir():
        page.unlink()
    with pytest.raises(FileNotFoundError):
        workspace.ingest()
    assert len(workspace.vector_texts()) == 2


def test_unsafe_model_settings_are_rejected(workspace, tmp_path):
    """Chunks longer than the model's limit and an index from another model are refused."""
    workspace.settings.chunk_size = 1001
    with pytest.raises(ValueError, match="1000 tokens"):
        workspace.ingest()
    with pytest.raises(ValueError, match="built with fake"):
        ChromaStore(tmp_path / "chroma", "other")


def test_retriever_combines_both_searches(workspace):
    """One page is found by its words and the other by its vector."""
    results = HybridRetriever(workspace.settings, *workspace.components).search("banana xxx")
    assert {result.chunk.file_path for result in results} == {"one.md", "two.md"}


def test_guide_filter_applies_before_the_result_limit(workspace):
    """A less relevant page of the selected guide is found even when only one result is allowed."""
    other = workspace.pages.parent / "other"
    other.mkdir()
    (other / "three.md").write_text("# Three\nxyyz apple with many more unrelated words")
    workspace.ingest()

    assert workspace.lexical.guides() == [("tier1", "guide"), ("tier1", "other")]
    for search, query in [
        (workspace.lexical.search, "apple"),
        (workspace.vectors.search, [0.1, 1, 0, 0]),
    ]:
        assert [r.chunk.source for r in search(query, 1)] == ["guide"]
        assert [r.chunk.source for r in search(query, 1, ["other"])] == ["other"]
        assert search(query, 1, ["missing"]) == []


def test_search_logs_the_time_of_its_parts(workspace, caplog):
    """The wait is listed separately, because it grows with the number of users."""
    caplog.set_level("INFO", logger="cairin")
    HybridRetriever(workspace.settings, *workspace.components).search("banana")
    assert re.search(r"Search: waited .* s, both indexes .* s, reranking .* s", caplog.text)


def test_reranker_sorts_all_candidates_before_the_limit(workspace):
    """A candidate below the result limit can still become the first result."""

    class ReverseReranker:
        """Returns the results in the opposite order."""

        def rerank(self, question, results):
            """Reverse the results."""
            return list(reversed(results))

    workspace.settings.final_top_k = 1
    plain = HybridRetriever(workspace.settings, *workspace.components)
    reranked = HybridRetriever(workspace.settings, *workspace.components, ReverseReranker())
    first, last = plain.search("banana xxx")[0], reranked.search("banana xxx")[0]
    assert {first.chunk.file_path, last.chunk.file_path} == {"one.md", "two.md"}


@pytest.mark.parametrize("content", [b"", b"# Only a title", b"\xff\xfe \x00"])
def test_unusual_file_does_not_stop_the_ingestion(workspace, content):
    """Empty and damaged files are recorded once, and the other files are still indexed."""
    (workspace.pages / "odd.md").write_bytes(content)
    (workspace.pages / "three.md").write_text("# Three\nzzz cherry")
    assert workspace.ingest() == (2, 2, 0)
    assert workspace.ingest() == (0, 4, 0)
    assert workspace.lexical.search("cherry", 1)[0].chunk.file_path == "three.md"


def test_one_tier_does_not_affect_another(workspace):
    """Two tiers can contain the same guide and page. Removing one page keeps the other."""
    copy = workspace.pages.parent.parent / "tier2" / "guide"
    copy.mkdir(parents=True)
    (copy / "one.md").write_text("# One\nzzz cherry")
    assert workspace.ingest("tier2") == (1, 0, 0)

    (workspace.pages / "one.md").unlink()
    assert workspace.ingest() == (0, 1, 1)
    assert workspace.vector_texts() == {"One\n\nzzz cherry", "Two\n\nyyy banana"}
