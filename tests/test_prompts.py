"""Tests for the prompt and the citation check."""

import pytest

from cairin.generation.answer import answer_question, check_citations
from cairin.generation.prompts import ABSTENTION, build_user_prompt
from cairin.models import Chunk, SearchResult

RESULTS = [
    SearchResult(Chunk(name, name, "h", f"Title\ntext {name}", "s", "t", f"{name}.md", "T", 1), 1)
    for name in "abc"
]


class FakeRetriever:
    """Returns fixed results and records the requested guides."""

    def __init__(self, results):
        """Keep the results to return."""
        self.results = results

    def search(self, question, sources=()):
        """Return the fixed results."""
        self.sources = sources
        return self.results


class FakeLLM:
    """Returns a fixed reply and records the prompts."""

    prompts = ()

    def complete(self, system, user):
        """Return an answer that cites the second source."""
        self.prompts = (system, user)
        return "Yes [2]."


def test_prompt_numbers_the_sources_without_showing_paths():
    """The model sees numbers and text, but no file path that it could copy or alter."""
    prompt = build_user_prompt("Why?", RESULTS)
    assert "[1] Title\ntext a" in prompt and "[3] Title\ntext c" in prompt
    assert prompt.endswith("Question: Why?")
    assert ".md" not in prompt


@pytest.mark.parametrize(
    ("reply", "text", "files"),
    [
        ("A [3]. B [1][3].", "A [1]. B [2][1].", ["c.md", "a.md"]),
        ("A [1, 2].", "A [1][2].", ["a.md", "b.md"]),
        ("A [2]. B [9].", "A [1]. B.", ["b.md"]),
        ("A [2, 0].", "A [1].", ["b.md"]),
        ("Use `x[1]` [2].\n```\ny [3]\n```", "Use `x[1]` [1].\n```\ny [3]\n```", ["b.md"]),
    ],
)
def test_citations_are_checked_and_renumbered(reply, text, files):
    """Unknown numbers are removed, the rest follow the source order, and code is unchanged."""
    answer = check_citations(reply, RESULTS)
    assert answer.text == text
    assert [source.chunk.file_path for source in answer.sources] == files


@pytest.mark.parametrize(
    "reply", ["A claim.", "A claim [9].", "Only code `x[1]`.", "[1] [2]", ABSTENTION]
)
def test_reply_without_valid_citation_becomes_an_abstention(reply):
    """An answer that cannot be traced to a source is not shown."""
    answer = check_citations(reply, RESULTS)
    assert (answer.text, answer.sources) == (ABSTENTION, [])


def test_question_is_searched_then_answered():
    """The guide filter reaches the search, and the cited source is returned."""
    retriever, llm = FakeRetriever(RESULTS), FakeLLM()
    answer = answer_question("Why?", retriever, llm, ["s"])
    assert retriever.sources == ["s"]
    assert (answer.text, answer.sources) == ("Yes [1].", [RESULTS[1]])


def test_model_is_not_called_without_results():
    """An empty search leads directly to an abstention."""
    llm = FakeLLM()
    assert answer_question("Why?", FakeRetriever([]), llm).text == ABSTENTION
    assert not llm.prompts
