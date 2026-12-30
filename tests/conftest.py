"""A small corpus with real indexes and a fake embedder, shared by several tests."""

import pytest

from cairin.config import Settings
from cairin.ingestion.pipeline import ingest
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

    def ingest(self, tier="tier1"):
        """Run the ingestion and return (indexed, unchanged, removed) file counts."""
        report = ingest(tier, self.settings, lambda text: len(text.split()), *self.components)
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
