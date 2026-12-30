"""Tests for exact-word search."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from cairin.models import Chunk
from cairin.store.bm25 import BM25Index, match_expression


def make_chunk(text: str) -> Chunk:
    """Create a chunk whose ID and hash equal its text."""
    return Chunk(text, text, "hash", text, "guide", "tier1", "page.md", "Title", 1)


@pytest.fixture
def index(tmp_path):
    """Return an index that contains three chunks of one file."""
    index = BM25Index(tmp_path / "lexical.db")
    texts = [
        "allow s3:PutObject here",
        "allow s3:GetObject here",
        "encrypted with --sse-kms-key-id",
    ]
    index.replace_file("tier1", "guide", "page.md", "v1", [make_chunk(text) for text in texts])
    return index


def found(index: BM25Index, question: str) -> list[str]:
    """Return the texts found for a question."""
    return [result.chunk.text for result in index.search(question, 10)]


def test_exact_names_and_word_forms(index):
    """Names with punctuation match exactly, and other forms of a word also match."""
    assert found(index, "s3:PutObject") == ["allow s3:PutObject here"]
    assert found(index, "--sse-kms-key-id") == ["encrypted with --sse-kms-key-id"]
    assert found(index, "encrypting") == ["encrypted with --sse-kms-key-id"]


@pytest.mark.parametrize(
    "question", ['"', "a:b", "x AND", "NOT", "(", "te*st", "^y", "it's {z}", "a\0b", "?", "", "_"]
)
def test_query_syntax_is_treated_as_text(index, question):
    """Characters and keywords of the FTS5 query language never cause an error."""
    assert found(index, question) == []


def test_common_words_are_ignored_unless_alone():
    """Filler words are dropped from a question, but a query of only filler words still works."""
    assert match_expression("How many parts can it have?") == '"parts"'
    assert match_expression("what is") == '"what" OR "is"'


def test_replacing_and_deleting_a_file(index):
    """Old chunks can no longer be found, and the file record is updated."""
    index.replace_file("tier1", "guide", "page.md", "v2", [make_chunk("new")])
    assert found(index, "allow new") == ["new"]
    assert index.file_versions("tier1") == {("guide", "page.md"): "v2"}

    index.delete_file("tier1", "guide", "page.md")
    assert found(index, "new") == []
    assert index.file_versions("tier1") == {}


def test_reads_from_several_threads_are_complete(index):
    """Two threads that read at once must not receive an empty or partial result."""
    expected = index.guides()
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda _: index.guides(), range(2000)))
    assert expected and all(guides == expected for guides in results)
