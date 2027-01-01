"""
Tests for the search in PostgreSQL.

They need a server with the pgvector extension, and are skipped without one. Set
CAIRIN_TEST_DATABASE_URL to an empty database, because the tests replace its tables.
"""

import os

import pytest

from cairin.retrieval.hybrid import HybridRetriever

URL = os.environ.get("CAIRIN_TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="CAIRIN_TEST_DATABASE_URL is not set")


@pytest.fixture
def published(workspace):
    """Publish a corpus of two guides, and return it with both searches in PostgreSQL."""
    from cairin.store.postgres import PostgresVectors, PostgresWords, open_pool, publish

    other = workspace.pages.parent / "other"
    other.mkdir()
    (other / "three.md").write_text("# Three\nxyyz allow s3:PutObject with --sse-kms-key-id\0 here")
    workspace.ingest()
    assert publish(URL, workspace.vectors, workspace.lexical) == 3
    with open_pool(URL) as pool:
        yield workspace, PostgresVectors(pool, "fake"), PostgresWords(pool)


def paths(results):
    """Return the file of each result."""
    return [result.chunk.file_path for result in results]


def test_exact_names_and_word_forms_are_found(published):
    """Names with punctuation match as a whole, and other forms of a word also match."""
    _, _, words = published
    assert paths(words.search("s3:PutObject", 10)) == ["three.md"]
    assert paths(words.search("what is the --sse-kms-key-id?", 10)) == ["three.md"]
    assert paths(words.search("apples bananas", 10)) == ["one.md", "two.md"]
    assert words.search("s3:GetObject", 10) == []


@pytest.mark.parametrize("question", ["", "?", "_", "a\0b", "' & | ! <-> :*", "%s", "what is"])
def test_query_syntax_is_treated_as_text(published, question):
    """Characters with a meaning in SQL or in text queries never cause an error."""
    assert published[2].search(question, 10) == []


def test_results_equal_the_local_index(published):
    """Every field of a chunk and the similarity survive the copy."""
    workspace, vectors, words = published
    query = [0.1, 1, 0, 0]
    ours, theirs = vectors.search(query, 10), workspace.vectors.search(query, 10)
    assert paths(ours) == paths(theirs) and len(ours) == 3
    assert [r.score for r in ours] == pytest.approx([r.score for r in theirs], abs=1e-5)
    assert ours[0].chunk == theirs[0].chunk
    assert words.guides() == workspace.lexical.guides()


def test_guide_filter_applies_before_the_result_limit(published):
    """A less relevant page of the selected guide is found even when one result is allowed."""
    _, vectors, words = published
    for search, query in [(words.search, "apple allow"), (vectors.search, [0.1, 1, 0, 0])]:
        assert paths(search(query, 1, ["other"])) == ["three.md"]
        assert search(query, 1, ["missing"]) == []


def test_retriever_works_with_postgres(published):
    """Both searches fit into the retriever that the API uses."""
    workspace, vectors, words = published
    retriever = HybridRetriever(workspace.settings, workspace.components[0], vectors, words)
    assert set(paths(retriever.search("banana xxx"))) >= {"one.md", "two.md"}


def test_publishing_again_replaces_everything(published):
    """A removed page can no longer be found, and open connections keep working."""
    from cairin.store.postgres import publish

    workspace, vectors, words = published
    (workspace.pages / "one.md").unlink()
    workspace.ingest()
    assert publish(URL, workspace.vectors, workspace.lexical) == 2
    assert words.search("apple", 10) == []
    assert "one.md" not in paths(vectors.search([0.1, 1, 0, 0], 10))


def test_index_of_another_model_is_refused(published):
    """Vectors from different models cannot be compared."""
    from cairin.store.postgres import PostgresVectors, open_pool

    with open_pool(URL) as pool, pytest.raises(ValueError, match="built with fake"):
        PostgresVectors(pool, "other")
