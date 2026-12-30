"""Tests for reading source documents."""

import pytest

from cairin.ingestion.loader import load_documents


def test_reads_markdown_with_its_location(tmp_path):
    """Nested Markdown files are found; other files are ignored."""
    folder = tmp_path / "tier1" / "guide" / "part"
    folder.mkdir(parents=True)
    (folder / "page.md").write_text("# Title")
    (folder / "image.png").write_bytes(b"\x89")

    [document] = load_documents(tmp_path, "tier1")

    assert (document.source, document.tier) == ("guide", "tier1")
    assert (document.file_path, document.text) == ("part/page.md", "# Title")


def test_missing_tier_is_an_error(tmp_path):
    """A missing folder is reported instead of returning no documents."""
    with pytest.raises(FileNotFoundError):
        list(load_documents(tmp_path, "tier1"))


def test_byte_order_mark_does_not_hide_the_first_heading(tmp_path):
    """Some editors on Windows write this invisible character at the start of a file."""
    page = tmp_path / "tier1" / "guide" / "page.md"
    page.parent.mkdir(parents=True)
    page.write_bytes(b"\xef\xbb\xbf# Title\ntext")
    assert [document.text for document in load_documents(tmp_path, "tier1")] == ["# Title\ntext"]
