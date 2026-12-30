"""Finds and reads the source documents."""

import hashlib
from collections.abc import Iterator
from pathlib import Path

from cairin.models import Document


def load_documents(raw_dir: Path, tier: str) -> Iterator[Document]:
    """
    Read every Markdown file under raw_dir/<tier>/<source>/.

    Files are returned one at a time, in a stable order, so a large corpus does
    not have to fit in memory. A missing tier raises FileNotFoundError, because
    an empty result would look like a corpus whose files had all been removed.
    """
    tier_dir = raw_dir / tier
    if not tier_dir.is_dir():
        raise FileNotFoundError(f"No documents found at {tier_dir}")

    for path in sorted(tier_dir.glob("*/**/*.md")):
        content = path.read_bytes()
        source, *parts = path.relative_to(tier_dir).parts
        yield Document(
            source=source,
            tier=tier,
            file_path="/".join(parts),
            # This variant of UTF-8 also drops the invisible mark at the start of some files.
            text=content.decode("utf-8-sig", errors="replace"),
            file_hash=hashlib.sha256(content).hexdigest(),
        )
