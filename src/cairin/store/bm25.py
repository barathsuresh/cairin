"""Exact-word search with the BM25 ranking of SQLite FTS5."""

import re
import sqlite3
from collections.abc import Iterator, Sequence
from dataclasses import astuple, fields
from pathlib import Path
from threading import Lock

from cairin.models import Chunk, SearchResult

# Words that appear in most questions but say nothing about the topic. Without
# this list, a long passage full of them can outrank the passage with the answer.
STOP_WORDS = frozenset(
    "a an and are as at be been but by can could did do does for from had has have how i if in "
    "into is it its many may me much my of on or our own should so than that the their them then "
    "there these they this those to was we were what when where which who why will with would "
    "you your".split()
)

COLUMNS = ", ".join(field.name for field in fields(Chunk))

# The full-text index refers to the chunks table instead of copying its text.
# The triggers keep both in step. The porter tokenizer matches word forms, so
# "encrypting" also finds "encrypted".
SCHEMA = f"""
CREATE TABLE IF NOT EXISTS files (
    tier TEXT, source TEXT, file_path TEXT, version TEXT NOT NULL,
    PRIMARY KEY (tier, source, file_path)
);
CREATE TABLE IF NOT EXISTS chunks (id INTEGER PRIMARY KEY, {COLUMNS});
CREATE INDEX IF NOT EXISTS chunks_by_file ON chunks (tier, source, file_path);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    text, content='chunks', content_rowid='id', tokenize='porter unicode61'
);
CREATE TRIGGER IF NOT EXISTS chunk_added AFTER INSERT ON chunks BEGIN
    INSERT INTO chunks_fts (rowid, text) VALUES (new.id, new.text);
END;
CREATE TRIGGER IF NOT EXISTS chunk_deleted AFTER DELETE ON chunks BEGIN
    INSERT INTO chunks_fts (chunks_fts, rowid, text) VALUES ('delete', old.id, old.text);
END;
"""


def topic_words(question: str) -> list[str]:
    """
    Return the words of a question that say something about its topic.

    Common words are left out, unless the question contains nothing else.
    """
    # SQLite ends a query at a null character, which would leave a quote open.
    words = question.replace("\0", " ").split()
    words = [word for word in words if re.search(r"[^\W_]", word)]
    return [word for word in words if word.lower().strip(".,;:!?") not in STOP_WORDS] or words


def match_expression(question: str) -> str:
    """
    Convert a question into an FTS5 query that matches any of its words.

    FTS5 gives a meaning to many characters; for example, "s3:PutObject" would
    search a column named "s3". Quoting each word makes it plain text. A quoted
    word that contains punctuation is matched as a phrase, in the same order.
    """
    return " OR ".join('"' + word.replace('"', '""') + '"' for word in topic_words(question))


class BM25Index:
    """
    Finds chunks by their exact words, and records which files are indexed.

    The file records are what makes ingestion repeatable: a file counts as
    indexed only when its record and its chunks are saved, in one transaction.
    """

    def __init__(self, path: Path) -> None:
        """Open the index, or create it if it does not exist."""
        path.parent.mkdir(parents=True, exist_ok=True)
        # The API reads from several threads. SQLite allows this, but two reads at the
        # same moment can disturb each other and return too few rows.
        self._lock = Lock()
        self._connection = sqlite3.connect(path, check_same_thread=False)
        self._connection.executescript(SCHEMA)

    def file_versions(self, tier: str) -> dict[tuple[str, str], str]:
        """Return the indexed version of each file in a tier, by source and file path."""
        rows = self._connection.execute(
            "SELECT source, file_path, version FROM files WHERE tier = ?", (tier,)
        )
        return {(source, file_path): version for source, file_path, version in rows}

    def guides(self) -> list[tuple[str, str]]:
        """Return the tier and name of every indexed guide, in alphabetical order."""
        with self._lock:
            return self._connection.execute(
                "SELECT DISTINCT tier, source FROM files ORDER BY tier, source"
            ).fetchall()

    def chunks(self) -> Iterator[Chunk]:
        """Return every indexed chunk, for a copy of the index."""
        for row in self._connection.execute(f"SELECT {COLUMNS} FROM chunks ORDER BY id"):
            yield Chunk(*row)

    def replace_file(
        self, tier: str, source: str, file_path: str, version: str, chunks: Sequence[Chunk]
    ) -> None:
        """Replace all chunks of one file and record its version, in one transaction."""
        with self._connection:
            self._delete(tier, source, file_path)
            self._connection.execute(
                "INSERT INTO files VALUES (?, ?, ?, ?)", (tier, source, file_path, version)
            )
            placeholders = ", ".join("?" for _ in fields(Chunk))
            self._connection.executemany(
                f"INSERT INTO chunks ({COLUMNS}) VALUES ({placeholders})", map(astuple, chunks)
            )

    def delete_file(self, tier: str, source: str, file_path: str) -> None:
        """Remove one file and all of its chunks."""
        with self._connection:
            self._delete(tier, source, file_path)

    def _delete(self, *location: str) -> None:
        """Delete the rows of one file inside the current transaction."""
        for table in ("chunks", "files"):
            self._connection.execute(
                f"DELETE FROM {table} WHERE tier = ? AND source = ? AND file_path = ?", location
            )

    def search(self, question: str, limit: int, sources: Sequence[str] = ()) -> list[SearchResult]:
        """
        Return the best matching chunks, best first.

        `sources` limits the search to the named guides; an empty list means all.
        SQLite reports better matches as lower numbers, so the sign is reversed.
        """
        expression = match_expression(question)
        if not expression:
            return []
        in_sources = ""
        if sources:
            placeholders = ", ".join("?" for _ in sources)
            # Without the plus sign, SQLite searches the text index once for every chunk
            # of the selected guides, which takes seconds instead of milliseconds.
            in_sources = f"AND +rowid IN (SELECT id FROM chunks WHERE source IN ({placeholders})) "
        with self._lock:
            rows = self._connection.execute(
                f"SELECT {COLUMNS}, -rank FROM (SELECT rowid AS id, rank FROM chunks_fts "
                f"WHERE chunks_fts MATCH ? {in_sources}ORDER BY rank LIMIT ?) "
                "JOIN chunks USING (id) ORDER BY rank",
                (expression, *sources, limit),
            ).fetchall()
        return [SearchResult(Chunk(*row[:-1]), row[-1]) for row in rows]
