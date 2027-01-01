"""Tests for the wrappers of the two search models, without loading a real model."""

import sys
from types import SimpleNamespace

import numpy
import pytest

from cairin.embeddings.providers import LocalEmbedder
from cairin.models import Chunk, SearchResult
from cairin.retrieval.rerank import CompressedReranker, LocalReranker, load_reranker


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


class FakeTokenizer:
    """Turns a passage into the number that it contains."""

    @classmethod
    def from_file(cls, path):
        """Accept the path of the tokenizer."""
        return cls()

    def enable_truncation(self, limit):
        """Record the limit, because the model cannot read longer text."""
        FakeTokenizer.limit = limit

    def no_padding(self):
        """Accept the setting."""

    def encode_batch(self, pairs):
        """Return one encoding for each pair of question and passage."""
        return [
            SimpleNamespace(ids=[int(text)], attention_mask=[1], type_ids=[0]) for _, text in pairs
        ]


class FakeSession:
    """Scores a passage by its only token. Like some models, it has no `token_type_ids`."""

    def __init__(self, path, options, providers):
        """Accept the model file and the settings."""

    def get_inputs(self):
        """Return the names of the values that the model accepts."""
        return [SimpleNamespace(name="input_ids"), SimpleNamespace(name="attention_mask")]

    def run(self, outputs, values):
        """Return the score, and refuse values that the model does not know."""
        assert set(values) == {"input_ids", "attention_mask"}
        return [values["input_ids"].astype(float)]


def candidates(*passages):
    """Return one search result for each passage."""
    return [
        SearchResult(Chunk(text, text, "h", text, "s", "t", "p.md", "H", 1), 0.5)
        for text in passages
    ]


def use_computer(monkeypatch, gpu, files=("onnx/model_qint8_arm64.onnx", "tokenizer.json")):
    """Pretend that the computer has a GPU or not, and that the model offers these files."""

    class EntryNotFoundError(Exception):
        """Raised when a model does not offer a file."""

    def download(name, file):
        if file not in files:
            raise EntryNotFoundError
        return file

    errors = SimpleNamespace(EntryNotFoundError=EntryNotFoundError)
    torch = SimpleNamespace(
        accelerator=SimpleNamespace(is_available=lambda: gpu), get_num_threads=lambda: 2
    )
    runtime = SimpleNamespace(SessionOptions=SimpleNamespace, InferenceSession=FakeSession)
    for name, module in {
        "torch": torch,
        "onnxruntime": runtime,
        "tokenizers": SimpleNamespace(Tokenizer=FakeTokenizer),
        "huggingface_hub": SimpleNamespace(hf_hub_download=download, errors=errors),
        "huggingface_hub.errors": errors,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)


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


@pytest.mark.parametrize("gpu", [True, False])
def test_reranker_sorts_by_the_new_score(monkeypatch, gpu):
    """Scores can be negative. No candidate is lost, and an empty search is accepted."""
    use_computer(monkeypatch, gpu)
    reranker = load_reranker("m")
    results = reranker.rerank("Q?", candidates("-3", "7", "-1"))
    assert [(result.chunk.text, result.score) for result in results] == [
        ("7", 7.0),
        ("-1", -1.0),
        ("-3", -3.0),
    ]
    assert reranker.rerank("Q?", []) == []


def test_compressed_model_is_used_only_without_a_gpu(monkeypatch):
    """With a GPU, the full model is both faster and more accurate."""
    use_computer(monkeypatch, gpu=True)
    assert isinstance(load_reranker("m"), LocalReranker)
    use_computer(monkeypatch, gpu=False)
    assert isinstance(load_reranker("m"), CompressedReranker)
    assert FakeTokenizer.limit == 512


def test_model_without_a_compressed_version_is_still_used(monkeypatch):
    """Not every reranking model offers one. The full model then works, but more slowly."""
    use_computer(monkeypatch, gpu=False, files=("tokenizer.json",))
    assert isinstance(load_reranker("m"), LocalReranker)


@pytest.mark.parametrize(("device", "batch_size"), [("cpu", 1), ("mps", 32), ("cuda", 32)])
def test_reranker_scores_passages_together_only_on_a_gpu(monkeypatch, device, batch_size):
    """Without a GPU, a batch is slower, because short passages are padded to the longest."""
    monkeypatch.setattr(FakeCrossEncoder, "device", SimpleNamespace(type=device))
    candidate = SearchResult(Chunk("1", "1", "h", "1", "s", "t", "p.md", "H", 1), 0.5)
    LocalReranker("m").rerank("Q?", [candidate])
    assert FakeCrossEncoder.batch_size == batch_size
