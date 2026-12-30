"""Loads the evaluation questions."""

import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from cairin.models import Chunk
from cairin.retrieval.rewrite import Turn


class Section(BaseModel):
    """
    A section of a page that answers a question.

    Sections are used instead of chunk IDs, because chunk IDs change whenever
    the chunk settings change.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: str
    file_path: str
    heading: str

    @classmethod
    def of(cls, chunk: Chunk) -> "Section":
        """Return the section that a chunk belongs to."""
        return cls(source=chunk.source, file_path=chunk.file_path, heading=chunk.heading)


class Question(BaseModel):
    """
    A question with its answer key.

    `expected` lists every section that contains the answer; any one of them is
    enough. An empty list means that the documents do not contain the answer.
    `answer` is a pattern that a correct answer must contain, and `sources` is
    the guide filter to apply. `history` holds earlier messages, oldest first,
    which make the question a follow-up.
    """

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1)
    expected: list[Section]
    answer: str = ""
    sources: list[str] = []
    history: list[Turn] = []

    @field_validator("answer")
    @classmethod
    def check_pattern(cls, pattern: str) -> str:
        """Reject an invalid pattern when the file is loaded, not after a long run."""
        try:
            re.compile(pattern)
        except re.error as error:
            raise ValueError(f"invalid pattern: {error}") from error
        return pattern


def load_questions(path: Path) -> list[Question]:
    """Read one question per line. Raise ValueError with the line number if one is invalid."""
    questions = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            questions.append(Question.model_validate_json(line))
        except ValidationError as error:
            raise ValueError(f"{path}, line {number}: {error}") from error
    if not questions:
        raise ValueError(f"{path} contains no questions")
    return questions
