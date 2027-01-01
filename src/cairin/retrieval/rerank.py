"""Improves the order of search results with a second model."""

from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from typing import Protocol

from cairin.models import SearchResult


class Reranker(Protocol):
    """Puts search results into a better order."""

    def rerank(self, question: str, results: Sequence[SearchResult]) -> list[SearchResult]:
        """Return the same results, best first, with new scores."""
        ...


def sort_by_score(results: Sequence[SearchResult], scores: Iterable[float]) -> list[SearchResult]:
    """Give each result its new score, which may be negative, and return the best first."""
    scored = [
        replace(result, score=float(score)) for result, score in zip(results, scores, strict=True)
    ]
    return sorted(scored, key=lambda result: result.score, reverse=True)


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
        """Return the results in order of the model's score."""
        if not results:
            return []
        scores = self._model.predict(
            [(question, result.chunk.text) for result in results],
            batch_size=self._batch_size,
            show_progress_bar=False,
        )
        return sort_by_score(results, scores)


class CompressedReranker:
    """
    Runs the compressed version of a reranking model on the processor.

    It stores its numbers with 8 bits instead of 32. Without a GPU this is more than
    twice as fast, and the order of the results changes only slightly.
    """

    # The publisher offers the same file under several names, one for each processor type.
    MODEL_FILE = "onnx/model_qint8_arm64.onnx"

    def __init__(self, model_name: str) -> None:
        """
        Load the model. It is downloaded on first use.

        Raises EntryNotFoundError if the model has no compressed version.
        """
        import onnxruntime
        import torch
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        model_path = hf_hub_download(model_name, self.MODEL_FILE)
        self._tokenizer = Tokenizer.from_file(hf_hub_download(model_name, "tokenizer.json"))
        self._tokenizer.enable_truncation(512)
        self._tokenizer.no_padding()
        # Several passages at once with one thread each are faster than one after the other
        # with several threads. PyTorch knows the limit that OMP_NUM_THREADS sets.
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 1
        self._session = onnxruntime.InferenceSession(
            model_path, options, providers=["CPUExecutionProvider"]
        )
        self._inputs = {value.name for value in self._session.get_inputs()}
        self._pool = ThreadPoolExecutor(torch.get_num_threads())

    def rerank(self, question: str, results: Sequence[SearchResult]) -> list[SearchResult]:
        """Return the results in order of the model's score."""
        pairs = [(question, result.chunk.text) for result in results]
        return sort_by_score(
            results, self._pool.map(self._score, self._tokenizer.encode_batch(pairs))
        )

    def _score(self, encoding) -> float:
        """Return the model's score for one encoded pair of question and passage."""
        import numpy

        values = {
            "input_ids": encoding.ids,
            "attention_mask": encoding.attention_mask,
            "token_type_ids": encoding.type_ids,
        }
        inputs = {
            name: numpy.array([value], dtype=numpy.int64)
            for name, value in values.items()
            if name in self._inputs
        }
        return self._session.run(None, inputs)[0].item()


def load_reranker(model_name: str) -> Reranker:
    """
    Load the version of the model that suits this computer.

    With a GPU, the full model is faster and slightly more accurate. Without one, the
    compressed version is used if the model offers it.
    """
    import torch
    from huggingface_hub.errors import EntryNotFoundError

    if not torch.accelerator.is_available():
        try:
            return CompressedReranker(model_name)
        except EntryNotFoundError:
            pass  # The full model gives the same kind of scores, but more slowly.
    return LocalReranker(model_name)
