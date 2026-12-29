"""Data structures passed between the stages of the pipeline."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Document:
    """
    One source file, as read from disk.

    `source` is the folder name of the guide, and `file_path` is relative to that
    folder. `file_hash` shows whether the file has changed since it was indexed.
    """

    source: str
    tier: str
    file_path: str
    text: str
    file_hash: str


@dataclass(frozen=True)
class Chunk:
    """
    A section of a document, small enough to embed and to cite.

    `text` begins with the heading breadcrumb, which gives short sections enough
    context to be found. `chunk_id` depends on the content, so edited text always
    receives a new ID.
    """

    chunk_id: str
    content_hash: str
    file_hash: str
    text: str
    source: str
    tier: str
    file_path: str
    heading: str
    token_count: int

    @property
    def citation(self) -> str:
        """Return the reference shown to users: [source/file_path#heading]."""
        return f"[{self.source}/{self.file_path}#{self.heading}]"


@dataclass(frozen=True)
class SearchResult:
    """
    A retrieved chunk and its score.

    Scores rank the results of a single query. They are not a measure of
    confidence and cannot be compared between queries.
    """

    chunk: Chunk
    score: float


@dataclass(frozen=True)
class Answer:
    """
    A generated answer and the search results that it cites.

    The citation [n] in the text refers to the nth source. An answer without
    sources means that the documents do not contain the information.

    `unsupported` lists exact names and numbers in the text that no cited
    passage contains. The model may have added them from memory.
    """

    text: str
    sources: list[SearchResult]
    unsupported: list[str] = field(default_factory=list)
