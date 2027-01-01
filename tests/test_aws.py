"""Tests for the start on AWS, without a connection to AWS."""

import httpx

from cairin.aws import bedrock_auth
from cairin.config import Settings
from cairin.generation.base import OpenAICompatibleClient


def test_each_request_gets_a_key_from_the_current_permissions(monkeypatch):
    """The credentials of a server change over time, so a stored key would expire."""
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
