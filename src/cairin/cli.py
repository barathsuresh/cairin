"""Command-line interface."""

import logging
import statistics
import textwrap
import time
from pathlib import Path
from typing import Annotated

import typer

from cairin.chunking.splitter import load_token_counter
from cairin.config import Settings
from cairin.embeddings.providers import LocalEmbedder
from cairin.eval.dataset import Question, load_questions
from cairin.eval.metrics import (
    AnswerScore,
    RetrievalScore,
    average,
    score_answer,
    score_retrieval,
)
from cairin.generation.answer import answer_question, write_answer
from cairin.generation.base import LLMClient, LLMError, OpenAICompatibleClient
from cairin.ingestion.pipeline import ingest as run_ingestion
from cairin.retrieval.hybrid import HybridRetriever
from cairin.retrieval.rerank import Reranker, load_reranker
from cairin.retrieval.rewrite import rewrite_question
from cairin.store.base import VectorSearch, WordSearch
from cairin.store.bm25 import BM25Index
from cairin.store.vector import ChromaStore

app = typer.Typer(help="Answer questions from a document collection, with cited sources.")


def open_local_index(settings: Settings) -> tuple[ChromaStore, BM25Index]:
    """Open both parts of the local index, which ingestion writes."""
    vectors = ChromaStore(settings.index_dir / "chroma", settings.embedding_model)
    return vectors, BM25Index(settings.index_dir / "lexical.db")


def open_components(settings: Settings) -> tuple[LocalEmbedder, VectorSearch, WordSearch]:
    """Load the embedding model, and open the index in PostgreSQL or on this computer."""
    embedder = LocalEmbedder(settings.embedding_model, settings.query_instruction)
    if url := settings.database_url.get_secret_value():
        from cairin.store.postgres import PostgresVectors, PostgresWords, open_pool

        pool = open_pool(url)
        return embedder, PostgresVectors(pool, settings.embedding_model), PostgresWords(pool)
    return embedder, *open_local_index(settings)


def open_reranker(settings: Settings) -> Reranker | None:
    """Load the reranking model, or return None if reranking is turned off."""
    return load_reranker(settings.rerank_model) if settings.rerank_model else None


def open_llm(settings: Settings) -> OpenAICompatibleClient:
    """Prepare the language model client, or stop with a message if none is configured."""
    try:
        return OpenAICompatibleClient(settings)
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error


def start_server(settings: Settings, llm: LLMClient, host: str, port: int) -> None:
    """Load the models, open the indexes, and serve requests until the program is stopped."""
    import uvicorn

    from cairin.api.app import create_app

    # The number of the thread shows which lines belong to the same question.
    logging.basicConfig(format="%(asctime)s [%(thread)d] %(message)s")
    logging.getLogger("cairin").setLevel(logging.INFO)
    embedder, vectors, lexical = open_components(settings)
    retriever = HybridRetriever(settings, embedder, vectors, lexical, open_reranker(settings))
    uvicorn.run(create_app(retriever, lexical, llm), host=host, port=port)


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
        embedder = LocalEmbedder(settings.embedding_model, settings.query_instruction)
        report = run_ingestion(tier, settings, count, embedder, *open_local_index(settings))
    except (FileNotFoundError, ValueError) as error:
        raise typer.BadParameter(str(error)) from error
    typer.echo(
        f"{report.indexed_files} files indexed ({report.chunks} chunks), "
        f"{report.unchanged_files} unchanged, {report.removed_files} removed"
    )


@app.command()
def publish() -> None:
    """Copy the local index to the PostgreSQL database in CAIRIN_DATABASE_URL."""
    from cairin.store.postgres import publish as copy_index

    settings = Settings()
    url = settings.database_url.get_secret_value()
    if not url:
        raise typer.BadParameter("CAIRIN_DATABASE_URL is not set")
    typer.echo(f"{copy_index(url, *open_local_index(settings))} chunks published")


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
    retriever = HybridRetriever(settings, *open_components(settings), open_reranker(settings))
    if llm:
        try:
            answer = answer_question(question, retriever, llm)
        except LLMError as error:
            typer.echo(f"Error: {error}", err=True)
            raise typer.Exit(1) from error
        typer.echo(f"{answer.text}\n")
        for number, result in enumerate(answer.sources, start=1):
            typer.echo(f"[{number}] {result.chunk.citation}")
        if answer.unsupported:
            typer.echo(f"\nNot in the cited passages: {', '.join(answer.unsupported)}")
        return
    results = retriever.search(question)
    if not results:
        typer.echo("No results. Run `cairin ingest` first if the index is empty.")
    for number, result in enumerate(results, start=1):
        preview = " ".join(result.chunk.text.removeprefix(result.chunk.heading).split())[:300]
        typer.echo(f"{number}. {result.chunk.citation}  score={result.score:.4f}\n   {preview}\n")


@app.command("eval")
def evaluate(
    dataset: Annotated[Path, typer.Option(help="File with one question per line.")] = Path(
        "data/eval/golden.jsonl"
    ),
    retrieval_only: Annotated[
        bool, typer.Option("--retrieval-only", help="Score the search without writing answers.")
    ] = False,
) -> None:
    """
    Score the search and the answers against a set of questions.

    Every answer is printed, because the automatic checks cannot decide whether
    a passage really supports a claim. A question on which the model fails
    counts as neither correct nor answered. Follow-up questions are rewritten
    first, as in the API, and are skipped when no model is used.
    """
    settings = Settings()
    try:
        questions = load_questions(dataset)
    except (OSError, ValueError) as error:
        raise typer.BadParameter(str(error)) from error
    llm = None if retrieval_only else open_llm(settings)
    retriever = HybridRetriever(settings, *open_components(settings), open_reranker(settings))

    searches: list[RetrievalScore] = []
    answers: list[tuple[Question, AnswerScore]] = []
    seconds: list[float] = []
    failures = 0

    def record_failure(item: Question, error: LLMError) -> None:
        """Count a question for which the model gave no usable reply."""
        nonlocal failures
        failures += 1
        answers.append((item, AnswerScore(False, False, False, 0.0, [])))
        typer.echo(f"   failed: {error}")

    for number, item in enumerate(questions, start=1):
        typer.echo(f"\n{number}. {item.question}")
        question = item.question
        if item.history:
            if not llm:
                typer.echo("   skipped: a follow-up needs the language model")
                continue
            try:
                question = rewrite_question(question, item.history, llm)
            except LLMError as error:
                record_failure(item, error)
                continue
            typer.echo(f"   searched as: {question}")
        results = retriever.search(question, item.sources)
        if item.expected:
            searches.append(score_retrieval(item, results))
            rank = searches[-1].reciprocal_rank
            typer.echo(f"   search: {f'correct at {round(1 / rank)}' if rank else 'missed'}")
        if not llm:
            continue
        start = time.perf_counter()
        try:
            answer = write_answer(question, results, llm)
        except LLMError as error:
            record_failure(item, error)
            continue
        seconds.append(time.perf_counter() - start)
        score = score_answer(item, answer)
        answers.append((item, score))
        typer.echo(
            f"   answer: {'correct' if score.correct else 'WRONG'}, "
            f"expected source cited: {'yes' if score.cites_expected else 'no'}, "
            f"not in cited passages: {', '.join(score.unsupported) or 'none'}\n"
        )
        typer.echo(textwrap.indent(answer.text, "   | "))
        for position, source in enumerate(answer.sources, start=1):
            typer.echo(f"   [{position}] {source.chunk.citation}")

    typer.echo(f"\nSearch, {len(searches)} questions, first {settings.final_top_k} results")
    typer.echo(f"  Hit rate          {average(score.hit for score in searches):.3f}")
    typer.echo(f"  Recall            {average(score.recall for score in searches):.3f}")
    typer.echo(f"  MRR               {average(score.reciprocal_rank for score in searches):.3f}")
    if not llm:
        return
    answerable = [score for item, score in answers if item.expected]
    unanswerable = [score for item, score in answers if not item.expected]
    given = [score for _, score in answers if score.answered]
    typer.echo(f"\nAnswers, {settings.llm_model}")
    for label, scores, passed in [
        ("Correct", answerable, lambda score: score.correct),
        ("Declined, although answerable", answerable, lambda score: not score.answered),
        ("Cites an expected section", answerable, lambda score: score.cites_expected),
        ("Declined, as it should", unanswerable, lambda score: score.correct),
        ("Names or numbers not in cited passages", given, lambda score: bool(score.unsupported)),
    ]:
        typer.echo(f"  {label:<40}{sum(map(passed, scores))} / {len(scores)}")
    coverage = average(score.coverage for score in given)
    typer.echo(f"  {'Sentences with a citation':<40}{coverage:.0%}")
    if seconds:
        typer.echo(f"  {'Median time':<40}{statistics.median(seconds):.1f} s")
    if failures:
        typer.echo(f"  {'Model failures':<40}{failures}")


@app.command()
def serve(
    port: Annotated[int, typer.Option(help="Port on this computer.")] = 8000,
    host: Annotated[str, typer.Option(help="Address to listen on.")] = "127.0.0.1",
) -> None:
    """
    Start the API for the chat UI.

    By default it accepts connections only from this computer, because it has no
    login. A container needs the host 0.0.0.0, and must then restrict access itself.
    """
    settings = Settings()
    start_server(settings, open_llm(settings), host, port)
