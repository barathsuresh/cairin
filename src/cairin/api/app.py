"""FastAPI service with the /health and /query endpoints."""

import logging
from time import perf_counter
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, BeforeValidator, Field, StringConstraints

from cairin.generation.answer import write_answer
from cairin.generation.base import LLMClient, LLMError
from cairin.models import SearchResult
from cairin.retrieval.hybrid import HybridRetriever
from cairin.retrieval.rewrite import Turn, rewrite_question
from cairin.store.base import WordSearch

logger = logging.getLogger(__name__)

# Browsers allow only these pages to call the API: the local chat UI.
UI_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]


def replace_invalid(value: object) -> object:
    """
    Replace halves of character pairs, which JSON can contain but UTF-8 cannot.

    This runs before the validation. FastAPI repeats rejected text in its reply,
    and it would fail to encode the same characters there.
    """
    return value.encode(errors="replace").decode() if isinstance(value, str) else value


Text = Annotated[str, BeforeValidator(replace_invalid)]


class Guide(BaseModel):
    """An indexed guide, offered as a search filter."""

    tier: str
    source: str


class Health(BaseModel):
    """The service state. An empty list of guides means that nothing is indexed."""

    status: str
    guides: list[Guide]


class Message(BaseModel):
    """An earlier question of the conversation, with its answer."""

    question: Text = Field(max_length=2000)
    answer: Text = Field(max_length=20_000)


class QueryRequest(BaseModel):
    """
    A question, and the guides to search. An empty list searches all guides.

    `history` holds the earlier messages, oldest first, so that a follow-up
    question can be understood. The service itself does not store conversations.
    """

    question: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=2000),
        BeforeValidator(replace_invalid),
    ]
    sources: list[Text] = Field(default=[], max_length=100)
    history: list[Message] = Field(default=[], max_length=20)


class SourceCard(BaseModel):
    """A cited chunk, with the details shown on its card."""

    source: str
    tier: str
    file_path: str
    heading: str
    text: str
    score: float

    @classmethod
    def from_result(cls, result: SearchResult) -> "SourceCard":
        """Copy the visible fields, without repeating the heading in the text."""
        chunk = result.chunk
        return cls(
            source=chunk.source,
            tier=chunk.tier,
            file_path=chunk.file_path,
            heading=chunk.heading,
            text=chunk.text.removeprefix(chunk.heading).strip(),
            score=result.score,
        )


class QueryResponse(BaseModel):
    """
    An answer and its sources.

    The citation [n] in the text refers to the nth source. The list is empty
    when the documents do not contain the answer. `question` is the question that
    was searched, which differs from the original for a follow-up. `unsupported`
    lists names and numbers that no cited passage contains.
    """

    question: str
    text: str
    sources: list[SourceCard]
    unsupported: list[str]


def create_app(retriever: HybridRetriever, lexical: WordSearch, llm: LLMClient) -> FastAPI:
    """
    Build the service around components that are already open.

    The endpoints are ordinary functions, so FastAPI runs them in worker threads
    and a slow answer does not block other requests.
    """
    app = FastAPI(title="Cairin")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=UI_ORIGINS,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.get("/health")
    def health() -> Health:
        """Report that the service is running, and list the indexed guides."""
        guides = [Guide(tier=tier, source=source) for tier, source in lexical.guides()]
        return Health(status="ok", guides=guides)

    @app.post("/query")
    def query(request: QueryRequest) -> QueryResponse:
        """
        Answer a question. Return HTTP 502 if the language model fails.

        Any other failure is logged and reported as HTTP 500 from here, because
        a browser cannot read the reply that the framework would send instead.
        """
        start = perf_counter()
        try:
            history = [Turn(message.question, message.answer) for message in request.history]
            question = rewrite_question(request.question, history, llm)
            rewritten = perf_counter()
            results = retriever.search(question, request.sources)
            found = perf_counter()
            answer = write_answer(question, results, llm)
        except LLMError as error:
            seconds = perf_counter() - start
            logger.warning("%s Failed after %.1f s. Cause: %r", error, seconds, error.__cause__)
            raise HTTPException(502, str(error)) from error
        except Exception as error:
            logger.exception("The question could not be processed.")
            raise HTTPException(
                500, "The question could not be processed. The server log contains the cause."
            ) from error
        end = perf_counter()
        logger.info(
            "Answered in %.1f s: rewriting %.1f s, search %.1f s, model %.1f s",
            *(end - start, rewritten - start, found - rewritten, end - found),
        )
        return QueryResponse(
            question=question,
            text=answer.text,
            sources=[SourceCard.from_result(result) for result in answer.sources],
            unsupported=answer.unsupported,
        )

    return app
