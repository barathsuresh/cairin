"""Keeps the search indexes in step with the documents on disk."""

import logging
from dataclasses import dataclass

from cairin.chunking.splitter import TokenCounter, chunk_document
from cairin.config import Settings
from cairin.embeddings.base import Embedder
from cairin.ingestion.loader import load_documents
from cairin.models import Chunk
from cairin.store.bm25 import BM25Index
from cairin.store.vector import ChromaStore

logger = logging.getLogger(__name__)

# Increase this number when a change to the parser or splitter alters the
# chunks, so that unchanged files are indexed again.
CHUNKING_VERSION = 1

# Files are embedded in groups of about this many chunks, which is faster than
# one file at a time and limits the work that an interruption can lose.
BATCH_CHUNKS = 256


@dataclass
class IngestReport:
    """Counts what an ingestion run did."""

    indexed_files: int = 0
    unchanged_files: int = 0
    removed_files: int = 0
    chunks: int = 0


def ingest(
    tier: str,
    settings: Settings,
    count: TokenCounter,
    embedder: Embedder,
    vectors: ChromaStore,
    lexical: BM25Index,
) -> IngestReport:
    """
    Index the new and changed files of a tier, and remove deleted ones.

    The lexical index is always written last, because it records which files are
    complete. After an interruption, unfinished files are simply indexed again.
    """
    if settings.chunk_size > embedder.max_tokens:
        raise ValueError(
            f"chunk_size is {settings.chunk_size}, but {embedder.model_name} reads only "
            f"{embedder.max_tokens} tokens. The rest of each chunk would be ignored."
        )

    report = IngestReport()
    indexed = lexical.file_versions(tier)
    on_disk: set[tuple[str, str]] = set()
    batch: list[tuple[str, str, str, list[Chunk]]] = []

    def save_batch() -> None:
        """Embed the collected files together, then store them one by one."""
        chunks = [chunk for *_, file_chunks in batch for chunk in file_chunks]
        embedded = embedder.embed_documents([chunk.text for chunk in chunks])
        for source, file_path, _, _ in batch:
            vectors.delete_file(tier, source, file_path)
        vectors.add(chunks, embedded)
        for source, file_path, version, file_chunks in batch:
            lexical.replace_file(tier, source, file_path, version, file_chunks)
        report.indexed_files += len(batch)
        report.chunks += len(chunks)
        batch.clear()
        logger.info("Indexed %d files, %d chunks", report.indexed_files, report.chunks)

    for document in load_documents(settings.data_dir / "raw", tier):
        key = (document.source, document.file_path)
        on_disk.add(key)
        version = (
            f"{CHUNKING_VERSION}:{settings.chunk_size}:{settings.chunk_overlap}:"
            f"{document.file_hash}"
        )
        if indexed.get(key) == version:
            report.unchanged_files += 1
            continue
        chunks = chunk_document(document, settings.chunk_size, settings.chunk_overlap, count)
        batch.append((*key, version, chunks))
        if sum(len(file_chunks) for *_, file_chunks in batch) >= BATCH_CHUNKS:
            save_batch()
    if batch:
        save_batch()

    if not on_disk:
        # An empty folder is more likely a failed download than a deliberate deletion.
        raise FileNotFoundError(f"No Markdown files found for {tier}; the index was not changed")
    for source, file_path in indexed.keys() - on_disk:
        vectors.delete_file(tier, source, file_path)
        lexical.delete_file(tier, source, file_path)
        report.removed_files += 1
    return report
