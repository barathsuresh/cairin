"""Tests for the splitter. Tokens are counted as words, so no model is needed."""

from cairin.chunking.splitter import chunk_document, last_words, split_text
from cairin.models import Document


def count_words(text: str) -> int:
    """Count tokens; every ten characters of a long word count as one more token."""
    return sum(1 + (len(word) - 1) // 10 for word in text.split())


def make_document(text: str) -> Document:
    """Create a document with fixed metadata."""
    return Document("guide", "tier1", "page.md", text, "hash")


def test_split_text_loses_nothing_and_respects_the_limit():
    """Paragraphs, lines, sentences, and very long words are all split within the limit."""
    text = "One two. Three four five six.\n\nLine a\nLine b c d e f g\n\n" + "x" * 95 + " end"
    pieces = split_text(text, 4, count_words)
    assert "".join(pieces) == text
    assert max(map(count_words, pieces)) <= 4


def test_split_text_prefers_paragraphs():
    """Text is split between paragraphs when they fit."""
    assert split_text("a b c\n\nd e f", 4, count_words) == ["a b c\n\n", "d e f"]


def test_last_words():
    """Whole words are taken from the end, up to the limit."""
    assert last_words("a b c d", 2, count_words) == "c d"
    assert last_words("", 2, count_words) == ""


def test_chunks_have_breadcrumb_overlap_and_size_limit():
    """Long sections are split with overlap, and no chunk exceeds the size."""
    words = " ".join(f"w{i}" for i in range(50))
    chunks = chunk_document(make_document(f"# Top\n{words}\n## Next\nshort"), 20, 5, count_words)

    assert all(chunk.token_count <= 20 for chunk in chunks)
    assert all(chunk.text.startswith("Top") for chunk in chunks)
    assert chunks[1].text.startswith("Top\n\nw9 w10 w11 w12 w13 w14")
    # The overlap does not carry over into the next section.
    assert chunks[-1].text == "Top > Next\n\nshort"
    assert chunks[-1].citation == "[guide/page.md#Top > Next]"


def test_long_breadcrumb_still_fits():
    """A breadcrumb longer than the limit keeps its end, and the chunk stays within the size."""
    heading = " ".join(f"h{i}" for i in range(40))
    [chunk] = chunk_document(make_document(f"# {heading}\nbody"), 20, 5, count_words)
    assert chunk.text == "h35 h36 h37 h38 h39\n\nbody"


def test_ids_are_stable_and_follow_content():
    """The same input gives the same IDs; edited or repeated text gets different ones."""
    text = "# A\nsame\n# A\nsame"
    first = chunk_document(make_document(text), 20, 5, count_words)
    again = chunk_document(make_document(text), 20, 5, count_words)
    edited = chunk_document(make_document("# A\nchanged"), 20, 5, count_words)
    assert first == again
    assert len({chunk.chunk_id for chunk in [*first, *edited]}) == 3
