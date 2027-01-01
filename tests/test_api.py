"""Tests for the HTTP endpoints, with a fake search and a fake language model."""

import re
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from cairin.api.app import create_app
from cairin.generation.base import LLMError
from cairin.models import Chunk, SearchResult
from cairin.retrieval.hybrid import HybridRetriever
from cairin.store.bm25 import BM25Index

CHUNK = Chunk(
    "id", "ch", "fh", "Title > Part\nThe text", "guide", "tier1", "p.md", "Title > Part", 5
)


class FakeSearch:
    """Finds one chunk and records the requested guides."""

    def search(self, question, sources=()):
        """Return the chunk."""
        self.question = question
        self.sources = sources
        return [SearchResult(CHUNK, 0.5)]


class FakeLLM:
    """Returns the configured reply, or raises it if it is an error."""

    reply = "Yes [1]."

    def complete(self, system, user):
        """Return or raise the reply."""
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@pytest.fixture
def service(tmp_path):
    """Return a test client, the fake search, and the fake model."""
    lexical = BM25Index(tmp_path / "lexical.db")
    lexical.replace_file("tier1", "guide", "p.md", "v1", [CHUNK])
    search, llm = FakeSearch(), FakeLLM()
    return TestClient(create_app(search, lexical, llm)), search, llm


def test_health_lists_the_guides(service):
    """The database is also usable from the worker thread that handles the request."""
    assert service[0].get("/health").json() == {
        "status": "ok",
        "guides": [{"tier": "tier1", "source": "guide"}],
    }


def test_query_returns_the_answer_and_source_cards(service):
    """The heading is not repeated in the card text, and the filter reaches the search."""
    client, search, _ = service
    response = client.post("/query", json={"question": " Why? ", "sources": ["guide"]})
    assert search.sources == ["guide"]
    assert response.json() == {
        "question": "Why?",
        "text": "Yes [1].",
        "unsupported": [],
        "sources": [
            {
                "source": "guide",
                "tier": "tier1",
                "file_path": "p.md",
                "heading": "Title > Part",
                "text": "The text",
                "score": 0.5,
            }
        ],
    }


def test_time_of_each_step_is_logged_without_the_question(service, caplog):
    """The log shows which step was slow. A question can be private, so it is left out."""
    caplog.set_level("INFO", logger="cairin")
    service[0].post("/query", json={"question": "Secret plan?"})
    assert re.search(r"Answered in \d+\.\d s: rewriting .* s, search .* s, model .* s", caplog.text)
    assert "Secret" not in caplog.text


def test_failure_of_the_model_is_logged_with_its_time(service, caplog):
    """A time limit can then be told apart from an immediate refusal."""
    service[2].reply = LLMError("No connection.")
    service[0].post("/query", json={"question": "Why?"})
    assert re.search(r"No connection\. Failed after \d+\.\d s\.", caplog.text)


def test_follow_up_is_rewritten_before_the_search(service):
    """The rewritten question is searched and returned, so that the user can check it."""
    client, search, llm = service
    llm.reply = "What is the limit of S3? [1]"
    history = [{"question": "What is S3?", "answer": "Storage."}]
    response = client.post("/query", json={"question": "Its limit?", "history": history})
    assert search.question == response.json()["question"] == llm.reply


@pytest.mark.parametrize("question", ["", "   ", "x" * 2001])
def test_invalid_questions_are_rejected(service, question):
    """Empty and very long questions do not reach the search."""
    assert service[0].post("/query", json={"question": question}).status_code == 422


def test_model_failure_is_reported(service):
    """The user receives the reason, with a status that differs from an internal error."""
    client, _, llm = service
    llm.reply = LLMError("The language model could not be reached.")
    response = client.post("/query", json={"question": "Why?"})
    assert (response.status_code, response.json()) == (502, {"detail": str(llm.reply)})


def test_only_the_chat_ui_may_call_from_a_browser(service):
    """Other websites receive no permission to read answers."""
    for origin, allowed in [("http://localhost:5173", True), ("http://evil.test", False)]:
        headers = service[0].get("/health", headers={"Origin": origin}).headers
        assert (headers.get("access-control-allow-origin") == origin) is allowed


def test_unexpected_failure_is_explained_without_details(service):
    """
    The browser may read the reply, and it does not reveal internal information.

    Without the origin header, the chat UI would report that the backend is not running.
    """
    client, search, _ = service

    def fail(question, sources=()):
        """Fail as a damaged index would."""
        raise RuntimeError("disk error in /private/index.db")

    search.search = fail
    origin = "http://localhost:5173"
    response = client.post("/query", json={"question": "Why?"}, headers={"Origin": origin})
    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == origin
    assert "index.db" not in response.text


def test_invalid_unicode_is_replaced(service):
    """Half of a character pair cannot be encoded, so it would stop the search or the model."""
    client, search, llm = service
    prompts = []
    llm.complete = lambda system, user: prompts.append(user) or "What is it? [1]"
    half = r"\ud800"
    body = (
        f'{{"question": "Why{half}", "sources": ["guide{half}"], '
        f'"history": [{{"question": "a{half}", "answer": "b{half}"}}]}}'
    )
    response = client.post("/query", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 200
    assert search.sources == ["guide?"]
    assert "User: a?" in prompts[0] and "Last question: Why?" in prompts[0]


@pytest.fixture
def full_service(workspace):
    """Return a client whose search uses the real indexes, and the fake model."""
    retriever, llm = HybridRetriever(workspace.settings, *workspace.components), FakeLLM()
    return TestClient(create_app(retriever, workspace.lexical, llm)), llm


@pytest.mark.parametrize(
    "question",
    [
        "apple",
        "apple\0",
        '"apple" OR (',
        'apple 5"',
        "apple; DROP TABLE chunks",
        "apple \U0001f34e",
    ],
)
def test_answer_comes_from_the_indexed_file(full_service, question):
    """A page travels from disk to the source card, whatever characters the question has."""
    response = full_service[0].post("/query", json={"question": question})
    assert response.json()["sources"][0]["file_path"] == "one.md"
    assert response.json()["sources"][0]["text"] == "xxx apple"


@pytest.mark.parametrize("guide", ["missing", "guide') OR 1=1 --", ""])
def test_unknown_guide_is_declined_without_calling_the_model(full_service, guide):
    """A filter that matches nothing must not fall back to all guides."""
    client, llm = full_service
    llm.reply = LLMError("The model must not be called.")
    response = client.post("/query", json={"question": "apple", "sources": [guide]})
    assert (response.status_code, response.json()["sources"]) == (200, [])


def test_simultaneous_requests_do_not_mix(full_service):
    """The threads of the API share one database connection and one embedding model."""
    client, _ = full_service

    def ask(number):
        """Ask for one of the two pages, and list the guides as the chat UI does."""
        word, page = [("apple", "one.md"), ("banana", "two.md")][number % 2]
        body = client.post("/query", json={"question": word}).json()
        guides = client.get("/health").json()["guides"]
        return body["sources"][0]["file_path"] == page and len(guides) == 1

    with ThreadPoolExecutor(8) as pool:
        assert all(pool.map(ask, range(80)))
