"""Converts Markdown into plain sections that keep their place in the document."""

import re
from dataclasses import dataclass

FENCE = re.compile(r"\s*(`{3,}|~{3,})(.*)")
HEADING = re.compile(r"(#{1,6})\s+(.+?)(?:\s+#+)?\s*")
# The target of a link, which may itself contain one level of parentheses.
TARGET = r"\((?:[^()]|\([^()]*\))*\)"
IMAGE = re.compile(r"!\[([^\]]*)\]" + TARGET)
LINK = re.compile(r"\[([^\]]*)\]" + TARGET)
# A list item that is only a link to another page or section of the same site.
NAVIGATION_ITEM = re.compile(r"\s*[-+*]\s+\[[^\]]*\]\((?!https?:)[^)]*\)\s*")
# A divider or empty emphasis, such as "------" or "****".
DECORATION = re.compile(r"\s*[-*_.][-*_.\s]*")
BOLD_LINE = re.compile(r"\s*\*\*[^*]+\*\*\s*")


@dataclass(frozen=True)
class Section:
    """The text under one heading, with its breadcrumb, such as "Encryption > SSE-KMS"."""

    heading: str
    text: str


def clean_line(line: str) -> str:
    """
    Remove markup that adds no meaning, and keep the words.

    Links and images are reduced to their text. Only specific HTML tags are
    removed, because technical documents also use angle brackets for
    placeholders, such as <bucket-name>. Escapes inside inline code are kept.
    """
    line = LINK.sub(r"\1", IMAGE.sub(r"\1", line))
    line = re.sub(r"<a\s[^>]*>|</a>|</sup>", "", line)
    line = re.sub(r"<br\s*/?>", " ", line).replace("<sup>", "^")
    parts = re.split(r"(`[^`]*`)", line)
    parts[::2] = [re.sub(r"\\([^\w\s])", r"\1", part) for part in parts[::2]]
    return "".join(parts).rstrip()


def parse_markdown(text: str) -> list[Section]:
    """
    Split a document at its headings and return the sections that contain text.

    Fenced code is copied unchanged, so a comment such as "# Create a client" is
    not mistaken for a heading. Lists of links to other pages are dropped: they
    repeat many keywords but answer no question, which would mislead the search.
    """
    sections: list[Section] = []
    path: list[tuple[int, str]] = []
    body: list[str] = []
    fence = ""

    def finish_section() -> None:
        """Store the lines collected so far under the current heading."""
        content = re.sub(r"\n{3,}", "\n\n", "\n".join(body)).strip("\n")
        if content.strip():
            sections.append(Section(" > ".join(title for _, title in path), content))
        body.clear()

    for line in text.splitlines():
        marker = FENCE.fullmatch(line)
        if fence:
            body.append(line)
            # A fence is closed by the same character, repeated at least as often.
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
        elif marker:
            fence = marker[1]
            body.append(line)
        elif heading := HEADING.fullmatch(line):
            finish_section()
            level = len(heading[1])
            # Some pages write tab labels as "[ Python ]".
            title = re.sub(r"^\[ (.*) \]$", r"\1", clean_line(heading[2]))
            path = [item for item in path if item[0] < level] + [(level, title)]
        elif NAVIGATION_ITEM.fullmatch(line):
            while body and not body[-1].strip():
                body.pop()
            # Also drop the label of the list, such as "**Topics**".
            if body and BOLD_LINE.fullmatch(body[-1]):
                body.pop()
        elif not DECORATION.fullmatch(line):
            body.append(clean_line(line))
    finish_section()
    return sections
