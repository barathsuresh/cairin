"""Embedding backends."""

from collections.abc import Sequence


class LocalEmbedder:
    """
    Runs a sentence-transformers model on this computer.

    The model is downloaded on first use. A GPU is used when one is available,
    including the one in Apple computers.
    """

    def __init__(self, model_name: str, query_instruction: str = "") -> None:
        """
        Load the model. The import is placed here because it takes several seconds.

        `query_instruction` is placed before every question, but not before
        documents. Changing it does not require a new index.
        """
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self._query_prompt = f"{query_instruction} " if query_instruction else ""
        self._model = SentenceTransformer(model_name)
        # The model adds a special token at the start and at the end of the text.
        self.max_tokens = self._model.max_seq_length - 2

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one normalized vector for each text, in the same order."""
        return self._model.encode_document(
            list(texts), normalize_embeddings=True, show_progress_bar=False
        ).tolist()

    def embed_query(self, text: str) -> list[float]:
        """Return the normalized vector for a search query."""
        return self._model.encode_query(
            text,
            prompt=self._query_prompt,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).tolist()
