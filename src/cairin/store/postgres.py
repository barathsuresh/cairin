"""
Search by meaning and by words in PostgreSQL, for several servers that share one index.

Documents are prepared in the local index. `publish` then copies that index, so the
database only answers searches and never receives changes while it is in use.
"""

import re
from collections.abc import Sequence
from dataclasses import astuple, fields
from itertools import batched

import psycopg
from psycopg_pool import ConnectionPool

from cairin.models import Chunk, SearchResult
from cairin.store.bm25 import BM25Index, topic_words
from cairin.store.vector import ChromaStore

COLUMNS = ", ".join(field.name for field in fields(Chunk))

# The words are separated in the same way in questions and in the text. Otherwise the
# parser of PostgreSQL would read "example.com/path" as one word, for example.
SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;
DROP TABLE IF EXISTS chunks, guides, index_info;
CREATE TABLE index_info (embedding_model text NOT NULL);
CREATE TABLE guides (tier text, source text, PRIMARY KEY (tier, source));
CREATE TABLE chunks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    chunk_id text, content_hash text, file_hash text, text text, source text,
    tier text, file_path text, heading text, token_count int,
    embedding vector NOT NULL,
    words tsvector GENERATED ALWAYS AS (
        to_tsvector('english', regexp_replace(text, '[^[:alnum:]]+', ' ', 'g'))
    ) STORED
);
"""


def open_pool(url: str) -> ConnectionPool:
    """
    Open connections that the threads of the API share.

    A connection is tested before use, so a restart of the database does not cause
    errors afterwards. More candidates than the default of 40 make the search by
    meaning more exact. Compiling queries would take longer than running them.
    """
    return ConnectionPool(
        url,
        min_size=1,
        max_size=4,
        open=True,
        check=ConnectionPool.check_connection,
        kwargs={"autocommit": True, "options": "-c hnsw.ef_search=100 -c jit=off"},
    )


def publish(url: str, vectors: ChromaStore, lexical: BM25Index) -> int:
    """
    Replace the index in PostgreSQL with a copy of the local index, and return its size.

    Everything happens in one transaction. Searches see the old index until the new
    one is complete, and keep it if the copy fails. They may wait while it runs.
    """
    with psycopg.connect(url) as connection, connection.cursor() as cursor:
        cursor.execute(SCHEMA)
        cursor.execute("INSERT INTO index_info VALUES (%s)", (vectors.model_name,))
        cursor.executemany("INSERT INTO guides VALUES (%s, %s)", lexical.guides())
        count = 0
        with cursor.copy(f"COPY chunks ({COLUMNS}, embedding) FROM STDIN") as copy:
            for chunks in batched(lexical.chunks(), 5000):
                embeddings = vectors.embeddings([chunk.chunk_id for chunk in chunks])
                for chunk in chunks:
                    # PostgreSQL cannot store null characters.
                    row = [v.replace("\0", "") if isinstance(v, str) else v for v in astuple(chunk)]
                    copy.write_row((*row, str(list(embeddings[chunk.chunk_id]))))
                count += len(chunks)
        # An index on vectors needs a fixed length, which depends on the model.
        size = cursor.execute("SELECT vector_dims(embedding) FROM chunks LIMIT 1").fetchone()
        if not size:
            raise ValueError("The local index is empty. Run `cairin ingest` first.")
        cursor.execute(f"ALTER TABLE chunks ALTER embedding TYPE vector({size[0]})")
        cursor.execute("CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops)")
        cursor.execute("CREATE INDEX ON chunks USING gin (words)")
        cursor.execute("CREATE INDEX ON chunks (source)")
        cursor.execute("ANALYZE chunks")
    return count


def search(pool: ConnectionPool, query: str, values: Sequence[object]) -> list[SearchResult]:
    """Run a query that returns the columns of a chunk and a score."""
    with pool.connection() as connection:
        rows = connection.execute(query, values).fetchall()
    return [SearchResult(Chunk(*row[:-1]), row[-1]) for row in rows]


class PostgresVectors:
    """Finds chunks by meaning."""

    def __init__(self, pool: ConnectionPool, model_name: str) -> None:
        """Keep the connections, and refuse an index that another model has created."""
        self._pool = pool
        with pool.connection() as connection:
            (indexed_with,) = connection.execute("SELECT * FROM index_info").fetchone()
        if indexed_with != model_name:
            raise ValueError(
                f"The index was built with {indexed_with}, but the configured model is "
                f"{model_name}. Publish an index that was built with this model."
            )

    def search(
        self, vector: Sequence[float], limit: int, sources: Sequence[str] = ()
    ) -> list[SearchResult]:
        """
        Return the closest chunks, best first. The score is the cosine similarity.

        `sources` limits the search to the named guides; an empty list means all.
        The vector index ignores guides and could return too few results for a small
        one, so a limited search compares all chunks of the named guides instead.
        """
        table, values = "chunks", [str(list(vector)), limit]
        if sources:
            table = "(SELECT * FROM chunks WHERE source = ANY(%s) OFFSET 0) AS selected"
            values.insert(1, list(sources))
        found = search(
            self._pool,
            f"SELECT {COLUMNS}, embedding <=> %s::vector AS distance FROM {table} "
            "ORDER BY distance LIMIT %s",
            values,
        )
        return [SearchResult(result.chunk, 1 - result.score) for result in found]


class PostgresWords:
    """
    Finds chunks by their exact words.

    PostgreSQL has no BM25 ranking. Its own ranking does not know which words are
    rare, but after reranking it found almost the same sections in the evaluation.
    """

    def __init__(self, pool: ConnectionPool) -> None:
        """Keep the connections."""
        self._pool = pool

    def guides(self) -> list[tuple[str, str]]:
        """Return the tier and name of every indexed guide, in alphabetical order."""
        with self._pool.connection() as connection:
            return connection.execute(
                'SELECT * FROM guides ORDER BY tier COLLATE "C", source COLLATE "C"'
            ).fetchall()

    def search(self, question: str, limit: int, sources: Sequence[str] = ()) -> list[SearchResult]:
        """
        Return the best matching chunks, best first.

        A chunk matches if it contains any word of the question. A word that contains
        punctuation is matched as a phrase. `sources` limits the search to the named
        guides; an empty list means all.
        """
        words = [re.sub(r"[\W_]+", " ", word) for word in topic_words(question)]
        if not words:
            return []
        expression = " || ".join(["phraseto_tsquery('english', %s)"] * len(words))
        in_sources = "AND source = ANY(%s) " if sources else ""
        return search(
            self._pool,
            f"WITH query AS MATERIALIZED (SELECT {expression} AS query) "
            f"SELECT {COLUMNS}, ts_rank(words, query, 1) AS score FROM chunks, query "
            f"WHERE words @@ query {in_sources}ORDER BY score DESC, id LIMIT %s",
            [*words, *([list(sources)] if sources else []), limit],
        )
