"""Vector store that keeps its data on disk with Chroma."""

from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from cairin.models import Chunk, SearchResult


class ChromaStore:
    """
    Finds chunks by meaning.

    Vectors from different models cannot be compared, so the store remembers
    which model created it and refuses to open with another one.
    """

    def __init__(self, path: Path, model_name: str) -> None:
        """Open the store, or create it if it does not exist. Usage reports are disabled."""
        self.model_name = model_name
        client = chromadb.PersistentClient(path, ChromaSettings(anonymized_telemetry=False))
        self._collection = client.get_or_create_collection(
            "chunks",
            metadata={"embedding_model": model_name},
            configuration={"hnsw": {"space": "cosine"}},
            embedding_function=None,
        )
        indexed_with = (self._collection.metadata or {}).get("embedding_model")
        if indexed_with != model_name:
            raise ValueError(
                f"The index was built with {indexed_with}, but the configured model is "
                f"{model_name}. Delete the index directory and run the ingestion again."
            )

    def add(self, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]) -> None:
        """Store chunks with their vectors. A chunk with a known ID is replaced."""
        if not chunks:
            return
        records = [asdict(chunk) for chunk in chunks]
        self._collection.upsert(
            ids=[record.pop("chunk_id") for record in records],
            documents=[record.pop("text") for record in records],
            metadatas=records,
            embeddings=vectors,
        )

    def embeddings(self, chunk_ids: Sequence[str]) -> dict[str, list[float]]:
        """Return the stored vectors of the given chunks by ID, for a copy of the index."""
        found = self._collection.get(ids=list(chunk_ids), include=["embeddings"])
        return {
            chunk_id: vector.tolist()
            for chunk_id, vector in zip(found["ids"], found["embeddings"], strict=True)
        }

    def delete_file(self, tier: str, source: str, file_path: str) -> None:
        """Remove every chunk of one file. Do nothing if there are none."""
        self._collection.delete(
            where={"$and": [{"tier": tier}, {"source": source}, {"file_path": file_path}]}
        )

    def search(
        self, vector: Sequence[float], limit: int, sources: Sequence[str] = ()
    ) -> list[SearchResult]:
        """
        Return the closest chunks, best first. The score is the cosine similarity.

        `sources` limits the search to the named guides; an empty list means all.
        """
        found = self._collection.query(
            query_embeddings=[vector],
            n_results=limit,
            where={"source": {"$in": list(sources)}} if sources else None,
        )
        return [
            SearchResult(Chunk(chunk_id=chunk_id, text=text, **metadata), 1 - distance)
            for chunk_id, text, metadata, distance in zip(
                found["ids"][0],
                found["documents"][0],
                found["metadatas"][0],
                found["distances"][0],
                strict=True,
            )
        ]
