"""Tests for the wrappers of the two search models, without loading a real model."""

import sys
from types import SimpleNamespace

import numpy
import pytest

from cairin.embeddings.providers import LocalEmbedder
from cairin.models import Chunk, SearchResult
from cairin.retrieval.rerank import LocalReranker


class FakeSentenceTransformer:
    """Returns a vector that contains the length of the text that the model would read."""

    max_seq_length = 512

    def __init__(self, name):
        """Accept the model name."""

    def encode_document(self, texts, **options):
        """Return one vector for each document."""
        return numpy.array([[len(text), 0.0] for text in texts])

    def encode_query(self, text, prompt, **options):
        """Return the vector of a question with its instruction."""
        return numpy.array([len(prompt + text), 1.0])


class FakeCrossEncoder:
    """Scores a passage by the number that it contains, and records the batch size."""

    device = SimpleNamespace(type="cpu")

    def __init__(self, name, max_length):
        """Accept the model name and limit."""

    def predict(self, pairs, batch_size, **options):
        """Return one score for each pair of question and passage."""
        FakeCrossEncoder.batch_size = batch_size
        return numpy.array([float(passage) for _, passage in pairs])


@pytest.fixture(autouse=True)
def fake_library(monkeypatch):
    """Replace the library, which is slow to import and would download the models."""
    library = SimpleNamespace(
        SentenceTransformer=FakeSentenceTransformer, CrossEncoder=FakeCrossEncoder
    )
    monkeypatch.setitem(sys.modules, "sentence_transformers", library)


def test_only_questions_receive_the_instruction():
    """The model was trained that way. An instruction in documents would lower the quality."""
    embedder = LocalEmbedder("m", "Find:")
    assert embedder.embed_documents(["abc"]) == [[3.0, 0.0]]
    assert embedder.embed_query("abc") == [9.0, 1.0]
    assert LocalEmbedder("m").embed_query("abc") == [3.0, 1.0]


def test_limit_leaves_room_for_the_special_tokens():
    """Text of the reported length is read completely."""
    assert LocalEmbedder("m").max_tokens == 510


def test_reranker_sorts_by_the_new_score():
    """Scores can be negative. No candidate is lost, and an empty search is accepted."""
    candidates = [
        SearchResult(Chunk(text, text, "h", text, "s", "t", "p.md", "H", 1), 0.5)
        for text in ["-3", "7", "-1"]
    ]
    results = LocalReranker("m").rerank("Q?", candidates)
    assert [(result.chunk.text, result.score) for result in results] == [
        ("7", 7.0),
        ("-1", -1.0),
        ("-3", -3.0),
    ]
    assert LocalReranker("m").rerank("Q?", []) == []


@pytest.mark.parametrize(("device", "batch_size"), [("cpu", 1), ("mps", 32), ("cuda", 32)])
def test_reranker_scores_passages_together_only_on_a_gpu(monkeypatch, device, batch_size):
    """Without a GPU, a batch is slower, because short passages are padded to the longest."""
    monkeypatch.setattr(FakeCrossEncoder, "device", SimpleNamespace(type=device))
    candidate = SearchResult(Chunk("1", "1", "h", "1", "s", "t", "p.md", "H", 1), 0.5)
    LocalReranker("m").rerank("Q?", [candidate])
    assert FakeCrossEncoder.batch_size == batch_size
