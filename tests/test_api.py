"""Tests for the HTTP endpoints, with a fake search and a fake language model."""

import pytest
from fastapi.testclient import TestClient

from cairin.api.app import create_app
from cairin.generation.base import LLMError
from cairin.models import Chunk, SearchResult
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
