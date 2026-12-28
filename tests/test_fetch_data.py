"""Offline tests for the corpus download script."""

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "fetch_data.py"
spec = importlib.util.spec_from_file_location("fetch_data", SCRIPT)
fetch_data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch_data)


def test_page_names_keeps_only_local_pages():
    """Nested pages are found once; external links and unsafe paths are ignored."""
    toc = {
        "contents": [
            {"href": "a.html", "contents": [{"href": "b.c.html#part"}, {"href": "a.html"}]},
            {"href": "https://example.com/x.html"},
            {"href": "../escape.html"},
            {"title": "No link"},
        ]
    }
    assert fetch_data.page_names(toc) == {"a", "b.c"}


def test_refresh_removes_old_pages_only_after_success(tmp_path, monkeypatch):
    """
    A normal run keeps existing pages. A refresh deletes pages that left the
    guide, but keeps them if any download failed.
    """
    toc = json.dumps({"contents": [{"href": "new.html"}]}).encode()
    page_type = "text/html"

    def fake_download(url):
        return ("application/json", toc) if url.endswith(".json") else (page_type, b"# New")

    monkeypatch.setattr(fetch_data, "download", fake_download)
    (tmp_path / "old.md").write_text("# Old")

    assert len(fetch_data.fetch_guide("g", "path", tmp_path, refresh=True)) == 1
    assert [p.name for p in tmp_path.iterdir()] == ["old.md"]

    page_type = "text/markdown"
    assert fetch_data.fetch_guide("g", "path", tmp_path, refresh=False) == []
    assert (tmp_path / "old.md").exists()

    assert fetch_data.fetch_guide("g", "path", tmp_path, refresh=True) == []
    assert [p.name for p in tmp_path.iterdir()] == ["new.md"]
