"""Tests for the Markdown parser."""

from cairin.ingestion.markdown import Section, clean_line, parse_markdown


def test_breadcrumb_follows_heading_levels():
    """A heading replaces those at its own level or deeper; empty sections are skipped."""
    text = "# Guide\n## A\n### A1\none\n## B\n#### [ Python ]\ntwo"
    assert parse_markdown(text) == [
        Section("Guide > A > A1", "one"),
        Section("Guide > B > Python", "two"),
    ]


def test_text_before_the_first_heading_is_kept():
    """A document without headings is one section with an empty breadcrumb."""
    assert parse_markdown("Just text.") == [Section("", "Just text.")]


def test_code_is_not_changed():
    """Comments in code are not headings, and an inner, shorter fence does not end the block."""
    code = "````bash\n# Create a client\n```\necho [a](b) \\.\n````"
    assert parse_markdown(f"# Title\n{code}") == [Section("Title", code)]


def test_navigation_lists_are_removed():
    """Lists of local links are dropped with their label; other list items stay."""
    text = (
        "# T\nIntro\n\n**Topics**\n+ [One](one.md)\n+ [Two](#two)\n\n+ [Site](https://a.b)\n+ Text"
    )
    assert parse_markdown(text) == [Section("T", "Intro\n\n+ Site\n+ Text")]


def test_decoration_is_removed_outside_code_and_tables():
    """Dividers do not create a section, but code and table separators are kept."""
    table = "| a |\n| --- |\n| b |"
    text = f"# A\n------\n****\n# B\n{table}\n```\n---\n```"
    assert parse_markdown(text) == [Section("B", f"{table}\n```\n---\n```")]


def test_clean_line_keeps_the_words():
    """Markup is removed, but placeholders and inline code are preserved."""
    assert (
        clean_line('<a name="x"></a>See [`Put`](u_(v).md) in <bucket>') == "See `Put` in <bucket>"
    )
    assert clean_line("[![Video](i.png)](u)<br />2<sup>30</sup> a\\+b `c\\.d`") == (
        "Video 2^30 a+b `c\\.d`"
    )
    assert parse_markdown("# Using C#\ntext")[0].heading == "Using C#"
