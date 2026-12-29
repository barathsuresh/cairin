"""Command-line interface."""

import logging
from typing import Annotated

import typer

from cairin.chunking.splitter import load_token_counter
from cairin.config import Settings
from cairin.embeddings.providers import LocalEmbedder
from cairin.generation.answer import answer_question
from cairin.generation.base import LLMError, OpenAICompatibleClient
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


def open_llm(settings: Settings) -> OpenAICompatibleClient:
    """Prepare the language model client, or stop with a message if none is configured."""
    try:
        return OpenAICompatibleClient(settings)
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error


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
    """Answer a question from the indexed documents, or show the search results only."""
    settings = Settings()
    llm = None if retrieval_only else open_llm(settings)
    retriever = HybridRetriever(settings, *open_components(settings))
    if llm:
        try:
            answer = answer_question(question, retriever, llm)
        except LLMError as error:
            typer.echo(f"Error: {error}", err=True)
            raise typer.Exit(1) from error
        typer.echo(f"{answer.text}\n")
        for number, result in enumerate(answer.sources, start=1):
            typer.echo(f"[{number}] {result.chunk.citation}")
        return
    results = retriever.search(question)
    if not results:
        typer.echo("No results. Run `cairin ingest` first if the index is empty.")
    for number, result in enumerate(results, start=1):
        preview = " ".join(result.chunk.text.removeprefix(result.chunk.heading).split())[:300]
        typer.echo(f"{number}. {result.chunk.citation}  score={result.score:.4f}\n   {preview}\n")


@app.command()
def serve(port: Annotated[int, typer.Option(help="Port on this computer.")] = 8000) -> None:
    """
    Start the API for the chat UI.

    It accepts connections only from this computer, because it has no login.
    """
    import uvicorn

    from cairin.api.app import create_app

    settings = Settings()
    llm = open_llm(settings)
    embedder, vectors, lexical = open_components(settings)
    retriever = HybridRetriever(settings, embedder, vectors, lexical)
    uvicorn.run(create_app(retriever, lexical, llm), host="127.0.0.1", port=port)
