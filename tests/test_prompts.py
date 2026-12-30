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
        ("A [1; 3].", "A [1][2].", ["a.md", "c.md"]),
        ("A [1-3].", "A [1][2][3].", ["a.md", "b.md", "c.md"]),
        ("A [2\u20133].", "A [1][2].", ["b.md", "c.md"]),
        ("A \u30102\u3011.", "A [1].", ["b.md"]),
        ("A [Source 2]. B [sources 1, 3].", "A [1]. B [2][3].", ["b.md", "a.md", "c.md"]),
        ("Use `x[1]` [2].\n```\ny [3]\n```", "Use `x[1]` [1].\n```\ny [3]\n```", ["b.md"]),
    ],
)
def test_citations_are_checked_and_renumbered(reply, text, files):
    """Unknown numbers are removed, the rest follow the source order, and code is unchanged."""
    answer = check_citations(reply, RESULTS)
    assert answer.text == text
    assert [source.chunk.file_path for source in answer.sources] == files


@pytest.mark.parametrize(
    "reply",
    [
        "A claim.",
        "A claim [9].",
        "Only code `x[1]`.",
        "[1] [2]",
        "Digits match [0-9].",
        ABSTENTION,
        f"{ABSTENTION} [1]",
        ABSTENTION.replace(".", " [1][2]."),
    ],
)
def test_reply_without_valid_citation_becomes_an_abstention(reply):
    """An answer that cannot be traced to a source is not shown."""
    answer = check_citations(reply, RESULTS)
    assert (answer.text, answer.sources) == (ABSTENTION, [])


def test_citation_at_the_end_of_a_code_block_is_kept():
    """A model may cite an example inside its block. The answer must not be lost."""
    answer = check_citations('Use this:\n```json\n{"a": [1]}\n[2]\n```', RESULTS)

    assert answer.text == 'Use this:\n```json\n{"a": [1]}\n```\n\n[1]'
    assert answer.sources == [RESULTS[1]]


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


def test_names_and_numbers_without_support_are_reported():
    """Exact terms are compared with the cited passages only, and citations are not numbers."""
    passage = Chunk(
        "x", "x", "h", "Allow `s3:GetObject` for 10,000 parts", "s", "t", "x.md", "T", 1
    )
    results = [SearchResult(passage, 1), RESULTS[0]]
    answer = check_citations(
        "Use `aws:SecureTransport` with s3:GetObject, up to 10,000 or 77 parts [1].", results
    )
    assert answer.unsupported == ["aws:SecureTransport", "77"]


def test_list_numbers_are_not_reported():
    """The numbering of steps is not a claim, but a number inside a step is."""
    answer = check_citations("1. Wait 77 days [1].\n2. Retry [1].\n3) Stop [1].", RESULTS)
    assert answer.unsupported == ["77"]


def test_very_long_number_in_brackets_does_not_stop_the_answer():
    """Python refuses to convert thousands of digits, which a looping model can produce."""
    answer = check_citations(f"A [{'9' * 5000}]. B [2].", RESULTS)
    assert answer.sources == [RESULTS[1]]


def test_partial_answer_with_the_abstention_phrase_is_kept():
    """A reply that explains what the sources do cover is still useful to the reader."""
    reply = f"{ABSTENTION} The sources describe only the default limit [2]."
    assert check_citations(reply, RESULTS).sources == [RESULTS[1]]
