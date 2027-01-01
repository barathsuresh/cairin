"""Tests for the start on AWS, without a connection to AWS."""

from pathlib import Path

import httpx
import pytest

from cairin.aws import bedrock_auth, download_index
from cairin.config import Settings
from cairin.generation.base import OpenAICompatibleClient


class FakeS3:
    """Holds files in memory, in two pages as S3 does for long lists."""

    def __init__(self, files, broken=""):
        """Keep the files. The download of the file named `broken` fails."""
        self.files = files
        self.broken = broken
        self.downloads = 0

    def get_paginator(self, operation):
        """Return an object that lists the files."""
        assert operation == "list_objects_v2"
        return self

    def paginate(self, Bucket):
        """List one file on each page. A page without files has no Contents."""
        assert Bucket == "b"
        return [{"Contents": [{"Key": key}]} for key in self.files] + [{}]

    def download_file(self, bucket, key, path):
        """Write one file to the disk."""
        if key == self.broken:
            raise OSError("connection lost")
        self.downloads += 1
        Path(path).write_text(self.files[key])


FILES = {"lexical.db": "words", "chroma/id/data.bin": "vectors"}


def test_index_is_copied_with_its_folders(tmp_path):
    """Chroma finds its files only at the same relative paths."""
    target = tmp_path / "indexes"
    download_index(FakeS3(FILES), "b", target)
    assert (target / "lexical.db").read_text() == "words"
    assert (target / "chroma/id/data.bin").read_text() == "vectors"


def test_existing_index_is_not_copied_again(tmp_path):
    """Lambda can restart the program and keep the disk."""
    s3 = FakeS3(FILES)
    download_index(s3, "b", tmp_path / "indexes")
    download_index(s3, "b", tmp_path / "indexes")
    assert s3.downloads == 2


def test_interrupted_copy_is_not_used(tmp_path):
    """Half an index would give wrong answers, so the next start must copy it again."""
    target = tmp_path / "indexes"
    with pytest.raises(OSError, match="connection lost"):
        download_index(FakeS3(FILES, broken="chroma/id/data.bin"), "b", target)
    assert not target.exists()
    download_index(FakeS3(FILES), "b", target)
    assert (target / "chroma/id/data.bin").exists()


def test_empty_bucket_is_an_error(tmp_path):
    """Otherwise Chroma would create an empty index, and every question would be declined."""
    with pytest.raises(FileNotFoundError, match="b"):
        download_index(FakeS3({}), "b", tmp_path / "indexes")


def test_each_request_gets_a_key_from_the_current_permissions(monkeypatch):
    """The permissions of a Lambda function change over time, so a stored key would expire."""
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "fake")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "fake")
    keys = []

    def handler(request):
        """Record the key of the request."""
        keys.append(request.headers["Authorization"])
        reply = {"message": {"content": "Hello"}, "finish_reason": "stop"}
        return httpx.Response(200, json={"choices": [reply]})

    settings = Settings(_env_file=None, llm_model="m", llm_base_url="http://llm.test/v1")
    client = OpenAICompatibleClient(settings, httpx.MockTransport(handler), bedrock_auth)
    for identity in ("FIRST", "SECOND"):
        monkeypatch.setenv("AWS_ACCESS_KEY_ID", identity)
        assert client.complete("sys", "usr") == "Hello"
    assert all(key.startswith("Bearer bedrock-api-key-") for key in keys)
    assert keys[0] != keys[1]
