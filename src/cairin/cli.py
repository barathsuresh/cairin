"""Command-line interface."""

import logging
from typing import Annotated

import typer

from cairin.chunking.splitter import load_token_counter
from cairin.config import Settings
from cairin.embeddings.providers import LocalEmbedder
from cairin.ingestion.pipeline import ingest as run_ingestion
from cairin.retrieval.hybrid import HybridRetriever
from cairin.store.bm25 import BM25Index
from cairin.store.vector import ChromaStore

app = typer.Typer(help="Answer questions from a document collection, with cited sources.")


def open_components(settings: Settings) -> tuple[LocalEmbedder, ChromaStore, BM25Index]:
    """Load the embedding model and open both search indexes."""
    embedder = LocalEmbedder(settings.embedding_model)
    vectors = ChromaStore(settings.index_dir / "chroma", settings.embedding_model)
    return embedder, vectors, BM25Index(settings.index_dir / "lexical.db")


@app.command()
def ingest(
    tier: Annotated[str, typer.Option(help="Folder under data/raw to index.")] = "tier1",
) -> None:
    """Index new and changed documents, and remove deleted ones."""
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    logging.getLogger("cairin").setLevel(logging.INFO)
    settings = Settings()
    count = load_token_counter(settings.embedding_model)
    try:
        report = run_ingestion(tier, settings, count, *open_components(settings))
    except (FileNotFoundError, ValueError) as error:
        raise typer.BadParameter(str(error)) from error
    typer.echo(
        f"{report.indexed_files} files indexed ({report.chunks} chunks), "
        f"{report.unchanged_files} unchanged, {report.removed_files} removed"
    )


@app.command()
def query(
    question: str,
    retrieval_only: Annotated[
        bool, typer.Option("--retrieval-only", help="Show the retrieved chunks without an answer.")
    ] = False,
) -> None:
    """Search the indexed documents for a question."""
    if not retrieval_only:
        raise typer.BadParameter("Answers are not available yet. Add --retrieval-only.")
    settings = Settings()
    results = HybridRetriever(settings, *open_components(settings)).search(question)
    if not results:
        typer.echo("No results. Run `cairin ingest` first if the index is empty.")
    for number, result in enumerate(results, start=1):
        preview = " ".join(result.chunk.text.removeprefix(result.chunk.heading).split())[:300]
        typer.echo(f"{number}. {result.chunk.citation}  score={result.score:.4f}\n   {preview}\n")
