"""The language model interface, and a client for OpenAI-compatible endpoints."""

import logging
import re
from collections.abc import Callable
from typing import Protocol

import httpx

from cairin.config import Settings

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """
    The language model could not produce a complete answer.

    The message is shown to users, so it must not contain keys or addresses.
    """


class LLMClient(Protocol):
    """Writes text in response to instructions and a user message."""

    def complete(self, system: str, user: str) -> str:
        """Return the model's reply. Raise LLMError if there is no complete reply."""
        ...


class OpenAICompatibleClient:
    """
    Calls the chat endpoint that OpenAI, Ollama, vLLM, and others provide.

    The provider is chosen only by the configured base URL, key, and model.
    """

    def __init__(
        self,
        settings: Settings,
        transport: httpx.BaseTransport | None = None,
        auth: Callable[[httpx.Request], httpx.Request] | None = None,
    ) -> None:
        """
        Prepare the connection. Raise ValueError if no model is configured.

        `transport` lets tests replace the network. The long read timeout allows
        for a local model that must first be loaded into memory. `auth` signs each
        request, for providers whose keys are valid only for a short time.
        """
        if not settings.llm_model:
            raise ValueError("Set CAIRIN_LLM_MODEL to generate answers.")
        # Temperature 0 makes answers as repeatable as the model allows.
        self._options = {"model": settings.llm_model, "temperature": 0}
        if settings.llm_reasoning_effort:
            self._options["reasoning_effort"] = settings.llm_reasoning_effort
        self._retry = settings.llm_retry_after > 0
        key = settings.llm_api_key.get_secret_value()
        self._http = httpx.Client(
            base_url=settings.llm_base_url,
            headers={"Authorization": f"Bearer {key}"} if key else {},
            timeout=httpx.Timeout(settings.llm_retry_after or 180, connect=5),
            transport=transport,
            auth=auth,
        )

    def _send(self, body: dict) -> httpx.Response:
        """
        Send a request, and repeat it once if the model stays silent and this is configured.

        A hosted model sometimes hangs, although it answers the same request quickly
        the next time.
        """
        try:
            return self._http.post("chat/completions", json=body)
        except httpx.ReadTimeout:
            if not self._retry:
                raise
            logger.warning("The language model did not respond in time. Asking once more.")
            return self._http.post("chat/completions", json=body)

    def complete(self, system: str, user: str) -> str:
        """
        Return the model's reply, without the thoughts that some servers put before it.

        A reply that reached the length limit or was stopped by a content filter
        is an error, because a sentence that ends early can change the meaning
        of an answer.
        """
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        try:
            response = self._send({**self._options, "messages": messages})
            response.raise_for_status()
            choice = response.json()["choices"][0]
            text = re.sub(
                r"\A\s*<think>.*?</think>", "", choice["message"]["content"] or "", flags=re.S
            )
        except httpx.TimeoutException as error:
            raise LLMError("The language model took too long to respond.") from error
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            raise LLMError(f"The language model returned an error (HTTP {status}).") from error
        except httpx.HTTPError as error:
            raise LLMError("The language model could not be reached.") from error
        except (ValueError, LookupError, TypeError) as error:
            raise LLMError("The language model returned an unreadable reply.") from error
        if choice.get("finish_reason") == "length":
            raise LLMError("The answer exceeded the language model's length limit.")
        if choice.get("finish_reason") == "content_filter":
            raise LLMError("The answer was stopped by the language model's content filter.")
        text = text.strip()
        if not text:
            raise LLMError("The language model returned an empty reply.")
        return text
