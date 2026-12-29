"""Tests for ingestion, with real indexes in a temporary folder and a fake embedder."""

import pytest

from cairin.config import Settings
from cairin.ingestion.pipeline import ingest
from cairin.retrieval.hybrid import HybridRetriever
from cairin.store.bm25 import BM25Index
from cairin.store.vector import ChromaStore


class FakeEmbedder:
    """Describes a text by how often it contains each of a few letters."""

    model_name = "fake"
    max_tokens = 1000

    def embed_documents(self, texts):
        """Return one vector for each text."""
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        """Return the letter counts; the first value prevents an empty vector."""
        return [0.1, *(float(text.count(letter)) for letter in "xyz")]


class Workspace:
    """A small corpus with its indexes."""

    def __init__(self, path):
        """Create two pages and empty indexes."""
        self.settings = Settings(_env_file=None, data_dir=path, index_dir=path / "indexes")
        self.pages = path / "raw" / "tier1" / "guide"
        self.pages.mkdir(parents=True)
        (self.pages / "one.md").write_text("# One\nxxx apple")
        (self.pages / "two.md").write_text("# Two\nyyy banana")
        self.vectors = ChromaStore(path / "chroma", "fake")
        self.lexical = BM25Index(path / "lexical.db")
        self.components = (FakeEmbedder(), self.vectors, self.lexical)

    def ingest(self):
        """Run the ingestion and return (indexed, unchanged, removed) file counts."""
        report = ingest("tier1", self.settings, lambda text: len(text.split()), *self.components)
        return report.indexed_files, report.unchanged_files, report.removed_files

    def vector_texts(self):
        """Return the text of every chunk in the vector store."""
        return {result.chunk.text for result in self.vectors.search([0.1, 1, 1, 1], 50)}


@pytest.fixture
def workspace(tmp_path):
    """Return a workspace whose two pages have been indexed."""
    workspace = Workspace(tmp_path)
    assert workspace.ingest() == (2, 0, 0)
    return workspace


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
