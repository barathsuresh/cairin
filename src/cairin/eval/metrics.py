"""Scores for retrieved chunks and generated answers."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from cairin.eval.dataset import Question, Section
from cairin.models import Answer, SearchResult

FENCED_CODE = re.compile(r"```.*?(?:```|\Z)", re.DOTALL)
CITATION = re.compile(r"\[\d+\]")
# Inline code, names such as s3:GetObject, and numbers.
EXACT_TERM = re.compile(
    r"`([^`\n]+)`|\b([A-Za-z][\w-]*:[A-Za-z]\w*)|(?<![\w.])(\d[\d,.]*\d|\d)(?!\w)"
)


@dataclass(frozen=True)
class RetrievalScore:
    """
    How well the results of one question match its expected sections.

    `recall` is the share of expected sections that were found. A question may
    have more alternatives than there are results, so it cannot always reach 1.
    `reciprocal_rank` is 1 divided by the position of the first correct result,
    or 0 if there is none.
    """

    recall: float
    reciprocal_rank: float

    @property
    def hit(self) -> bool:
        """Tell whether at least one result is correct."""
        return self.reciprocal_rank > 0


@dataclass(frozen=True)
class AnswerScore:
    """
    Automatic checks of one answer.

    `correct` means that the answer contains the expected fact, or that it
    declined a question the documents cannot answer. `cites_expected` means that
    a cited source is one of the expected sections. `coverage` is the share of
    sentences with a citation. `unsupported` lists exact names and numbers that
    no cited passage contains. These are signs of a problem, not proof: only a
    reader can judge whether a passage supports a claim.
    """

    answered: bool
    correct: bool
    cites_expected: bool
    coverage: float
    unsupported: list[str]


def score_retrieval(question: Question, results: Sequence[SearchResult]) -> RetrievalScore:
    """Compare the results, best first, with the expected sections of the question."""
    found = [Section.of(result.chunk) for result in results]
    expected = set(question.expected)
    ranks = [rank for rank, section in enumerate(found, start=1) if section in expected]
    return RetrievalScore(
        recall=len(expected & set(found)) / len(expected),
        reciprocal_rank=1 / ranks[0] if ranks else 0.0,
    )


def citation_coverage(text: str) -> float:
    """
    Return the share of sentences that contain a citation.

    Code blocks and lines that introduce something with a colon are not counted,
    because they make no claim of their own.
    """
    prose = FENCED_CODE.sub("\n", text)
    # Move a citation that follows the full stop into the sentence that it belongs to.
    prose = re.sub(r"([.!?])((?:\s*\[\d+\])+)", r"\2\1", prose)
    sentences = [
        sentence
        for line in prose.splitlines()
        for sentence in re.split(r"(?<=[.!?])\s+", line.strip())
        if re.search(r"[^\W\d_]", sentence) and not sentence.endswith(":")
    ]
    return average(bool(CITATION.search(sentence)) for sentence in sentences)


def unsupported_terms(answer: Answer) -> list[str]:
    """Return the exact names and numbers in an answer that no cited passage contains."""
    passages = "\n".join(result.chunk.text for result in answer.sources).replace("`", "").lower()
    text = CITATION.sub("", answer.text)
    terms = ("".join(groups).strip() for groups in EXACT_TERM.findall(text))
    return [term for term in dict.fromkeys(terms) if term and term.lower() not in passages]


def score_answer(question: Question, answer: Answer) -> AnswerScore:
    """Check one answer against the answer key and against its own sources."""
    answered = bool(answer.sources)
    if question.expected:
        correct = answered and bool(re.search(question.answer, answer.text, re.IGNORECASE))
    else:
        correct = not answered
    cited = {Section.of(result.chunk) for result in answer.sources}
    return AnswerScore(
        answered=answered,
        correct=correct,
        cites_expected=not cited.isdisjoint(question.expected),
        coverage=citation_coverage(answer.text) if answered else 0.0,
        unsupported=unsupported_terms(answer) if answered else [],
    )


def average(values: Iterable[float]) -> float:
    """Return the mean, or 0 if there are no values."""
    values = list(values)
    return sum(values) / len(values) if values else 0.0
