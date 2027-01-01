"""Tests for the language model client, with a simulated network."""

import json

import httpx
import pytest

from cairin.config import Settings
from cairin.generation.base import LLMError, OpenAICompatibleClient


def make_client(handler, **settings) -> OpenAICompatibleClient:
    """Create a client whose requests go to a function instead of the network."""
    values = {"llm_model": "m", "llm_api_key": "secret", "llm_base_url": "http://llm.test/v1"}
    settings = Settings(_env_file=None, **values | settings)
    return OpenAICompatibleClient(settings, httpx.MockTransport(handler))


def reply(content, finish_reason="stop") -> httpx.Response:
    """Create a successful response."""
    choice = {"message": {"content": content}, "finish_reason": finish_reason}
    return httpx.Response(200, json={"choices": [choice]})


@pytest.mark.parametrize("effort", ["", "none"])
def test_request_format(effort):
    """The request uses the configured endpoint, and the optional setting only when it is set."""
    requests = []

    def handler(request):
        """Record the request."""
        requests.append(request)
        return reply("Hello")

    assert make_client(handler, llm_reasoning_effort=effort).complete("sys", "usr") == "Hello"
    body = json.loads(requests[0].content)
    assert str(requests[0].url) == "http://llm.test/v1/chat/completions"
    assert requests[0].headers["Authorization"] == "Bearer secret"
    assert [message["content"] for message in body["messages"]] == ["sys", "usr"]
    assert body.get("reasoning_effort", "") == effort


@pytest.mark.parametrize(
    ("outcome", "message"),
    [
        (httpx.Response(401, text="bad key secret"), "HTTP 401"),
        (httpx.Response(200, text="<html>"), "unreadable"),
        (httpx.Response(200, json={"choices": []}), "unreadable"),
        (reply("Half a sen", "length"), "length limit"),
        (reply("Half a sen", "content_filter"), "content filter"),
        (reply(None), "empty"),
        (reply("  \n "), "empty"),
        (reply("<think>Only thoughts [1].</think>"), "empty"),
        (reply([{"type": "text", "text": "Hi"}]), "unreadable"),
        (httpx.Response(200, json=[1]), "unreadable"),
        (httpx.ConnectError("refused by llm.test"), "could not be reached"),
        (httpx.ReadTimeout("slow"), "too long"),
    ],
)
def test_failures_become_safe_messages(outcome, message):
    """Every failure raises LLMError, without the key or the address in its message."""

    def handler(request):
        """Return the response, or raise the network error."""
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    with pytest.raises(LLMError, match=message) as error:
        make_client(handler).complete("sys", "usr")
    assert "secret" not in str(error.value) and "llm.test" not in str(error.value)


@pytest.mark.parametrize(
    ("retry_after", "silent", "calls"), [(0, 1, 1), (15, 1, 2), (15, 2, 2), (15, 0, 1)]
)
def test_silent_model_is_asked_once_more_if_configured(retry_after, silent, calls):
    """A hosted model rarely hangs. A local model is only slow, so it is not asked twice."""
    limits = []

    def handler(request):
        """Stay silent for the first requests, and record the time limit of each."""
        limits.append(request.extensions["timeout"]["read"])
        if len(limits) <= silent:
            raise httpx.ReadTimeout("slow")
        return reply("Hello")

    client = make_client(handler, llm_retry_after=retry_after)
    if silent < calls:
        assert client.complete("sys", "usr") == "Hello"
    else:
        with pytest.raises(LLMError, match="too long"):
            client.complete("sys", "usr")
    assert limits == [retry_after or 180] * calls


def test_thinking_text_is_not_part_of_the_reply():
    """Some servers return the model's thoughts first. Their citations must not count."""
    client = make_client(lambda request: reply("<think>\nMaybe [3]?\n</think>\n\nYes [1]."))
    assert client.complete("sys", "usr") == "Yes [1]."


def test_model_is_required():
    """A missing model is reported before any question is asked."""
    with pytest.raises(ValueError, match="CAIRIN_LLM_MODEL"):
        make_client(None, llm_model="")
