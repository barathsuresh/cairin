"""Splits documents into chunks that fit the embedding model."""

import hashlib
import re
from collections.abc import Callable

from tokenizers import Tokenizer

from cairin.ingestion.markdown import parse_markdown
from cairin.models import Chunk, Document

TokenCounter = Callable[[str], int]

# Places to split, from best to worst: paragraph, line, sentence, word.
# Each pattern matches just after the separator, so no text is lost.
# shortcut: a code block that contains blank lines can be split between chunks,
# parse code blocks as single units if this harms the answers.
BOUNDARIES = (r"(?<=\n\n)", r"(?<=\n)", r"(?<=[.!?] )", r"(?<= )")


def load_token_counter(model_name: str) -> TokenCounter:
    """
    Return a function that counts tokens exactly as the embedding model does.

    The tokenizer is downloaded on first use and cached. Truncation is turned
    off, because it would report long text as if it fitted the model.
    """
    tokenizer = Tokenizer.from_pretrained(model_name)
    tokenizer.no_truncation()
    tokenizer.no_padding()
    return lambda text: len(tokenizer.encode(text, add_special_tokens=False).ids)


def split_text(
    text: str, limit: int, count: TokenCounter, boundaries: tuple[str, ...] = BOUNDARIES
) -> list[str]:
    """
    Split text into pieces of at most `limit` tokens.

    Neighbouring parts are joined while they fit. A part that is too long by
    itself is split again at the next, finer boundary. Joining the returned
    pieces always gives back the original text.
    """
    if count(text) <= limit:
        return [text]
    if not boundaries:
        # A single very long word. A token holds at least one character.
        return [text[i : i + limit] for i in range(0, len(text), limit)]

    pieces: list[str] = []
    current = ""
    for part in re.split(boundaries[0], text):
        if count(current + part) <= limit:
            current += part
            continue
        if current:
            pieces.append(current)
        *finished, current = split_text(part, limit, count, boundaries[1:])
        pieces.extend(finished)
    return [*pieces, current] if current else pieces


def last_words(text: str, limit: int, count: TokenCounter) -> str:
    """Return as many whole words from the end of the text as fit in `limit` tokens."""
    start = len(text)
    for word in reversed(list(re.finditer(r"\S+", text))):
        if count(text[word.start() :]) > limit:
            break
        start = word.start()
    return text[start:]


def chunk_document(
    document: Document, chunk_size: int, overlap: int, count: TokenCounter
) -> list[Chunk]:
    """
    Split a document into chunks of at most `chunk_size` tokens.

    Chunks never cross a heading, so each one covers a single topic. Every chunk
    starts with its breadcrumb. When a section needs several chunks, each one
    also repeats the end of the previous chunk, so that a statement cut at the
    boundary can still be understood.
    """
    chunks: list[Chunk] = []
    for section in parse_markdown(document.text):
        # A very long breadcrumb keeps its end, which is the most specific part.
        breadcrumb = last_words(section.heading, chunk_size // 4, count)
        room = chunk_size - count(breadcrumb)
        pieces = [section.text]
        if count(section.text) > room:
            pieces = split_text(section.text, room - overlap, count)

        previous = ""
        for piece in pieces:
            repeated = last_words(previous, overlap, count)
            previous = piece
            if not piece.strip():
                continue
            text = f"{breadcrumb}\n\n{repeated}{piece}".strip()
            content_hash = hashlib.sha256(text.encode()).hexdigest()
            identity = f"{document.source}\0{document.file_path}\0{len(chunks)}\0{content_hash}"
            chunks.append(
                Chunk(
                    chunk_id=hashlib.sha256(identity.encode()).hexdigest(),
                    content_hash=content_hash,
                    file_hash=document.file_hash,
                    text=text,
                    source=document.source,
                    tier=document.tier,
                    file_path=document.file_path,
                    heading=section.heading,
                    token_count=count(text),
                )
            )
    return chunks
