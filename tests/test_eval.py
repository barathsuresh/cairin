"""Tests for the evaluation questions and scores."""

from pathlib import Path

import pytest

from cairin.eval.dataset import Question, load_questions
from cairin.eval.metrics import (
    citation_coverage,
    score_answer,
    score_retrieval,
    unsupported_terms,
)
from cairin.models import Answer, Chunk, SearchResult

GOLDEN = Path(__file__).parent.parent / "data" / "eval" / "golden.jsonl"


def result(heading: str, text: str = "") -> SearchResult:
    """Create a search result from one section of a page."""
    return SearchResult(Chunk(heading, heading, "h", text, "guide", "t", "p.md", heading, 1), 1)


def question(*headings: str, answer: str = "") -> Question:
    """Create a question that is answered by the given sections of a page."""
    expected = [{"source": "guide", "file_path": "p.md", "heading": name} for name in headings]
    return Question(question="Q?", expected=expected, answer=answer)


def test_golden_questions_are_valid():
    """The question set loads, and every answerable question can be checked."""
    questions = load_questions(GOLDEN)
    assert any(not item.expected for item in questions)
    assert all(item.answer for item in questions if item.expected)


@pytest.mark.parametrize(
    "line", ["{}", '{"question": "Q", "expected": [], "answer": "("}', '{"question": "Q"}']
)
def test_invalid_question_reports_its_line(tmp_path, line):
    """A mistake in the file is found before the evaluation starts."""
    path = tmp_path / "questions.jsonl"
    path.write_text('{"question": "Q", "expected": []}\n' + line)
    with pytest.raises(ValueError, match="line 2"):
        load_questions(path)


def test_retrieval_score():
    """Repeated chunks of a section count once, and the first correct position is used."""
    score = score_retrieval(question("A", "B"), [result("X"), result("A"), result("A")])
    assert (score.recall, score.reciprocal_rank, score.hit) == (0.5, 0.5, True)
    assert not score_retrieval(question("A"), []).hit


@pytest.mark.parametrize(
    ("text", "coverage"),
    [
        ("One [1]. Two [2].", 1.0),
        ("One. [1] Two.", 0.5),
        ("For example:\n```\ncode. More code.\n```\n- One [1]\n- Two", 0.5),
        ("Version 1.5 is used [1].", 1.0),
    ],
)
def test_citation_coverage(text, coverage):
    """Code and introductions are ignored, and a citation may follow the full stop."""
    assert citation_coverage(text) == coverage


def test_unsupported_terms():
    """Exact names and numbers are compared with the cited passages, but citations are not."""
    answer = Answer(
        "Use `aws:SecureTransport` with s3:GetObject, up to 10,000 or 77 parts [1].",
        [result("A", "Allow `s3:GetObject` for 10,000 parts")],
    )
    assert unsupported_terms(answer) == ["aws:SecureTransport", "77"]


def test_answer_score():
    """An answer must contain the fact, and a question without an answer must be declined."""
    good = Answer("It is 5 GB [1].", [result("A", "5 GB")])
    declined = Answer("Not found.", [])

    score = score_answer(question("A", answer="5 GB"), good)
    assert (score.correct, score.cites_expected, score.unsupported) == (True, True, [])
    assert not score_answer(question("B", answer="6 GB"), good).correct
    assert not score_answer(question("B", answer="5 GB"), good).cites_expected
    assert not score_answer(question("A", answer="found"), declined).correct
    assert score_answer(question(), declined).correct
    assert not score_answer(question(), good).correct
