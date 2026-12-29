"""Turns a follow-up question into one that can be searched on its own."""

from collections.abc import Sequence
from dataclasses import dataclass

from cairin.generation.base import LLMClient

# Older messages rarely matter to a follow-up, and a long answer adds little
# beyond its beginning. The limits also keep the request small.
MAX_TURNS = 3
MAX_ANSWER_CHARACTERS = 600

REWRITE_PROMPT = """Rewrite the user's last question so that it can be understood without the \
conversation.
- Replace words such as "it", "that", or "the second one" with what they refer to.
- If the question compares things, such as "which one is faster?", name all of them.
- Keep the meaning, names, and numbers of the question. Do not add new conditions.
- If the question can already be understood alone, or changes the subject, repeat it unchanged.
- Do not answer the question. Reply with the question only, on one line."""


@dataclass(frozen=True)
class Turn:
    """One earlier question with its answer."""

    question: str
    answer: str


def rewrite_question(question: str, history: Sequence[Turn], llm: LLMClient) -> str:
    """
    Return the question in a form that does not depend on earlier messages.

    Without history the question is returned unchanged and the model is not
    called. A reply that is empty, much longer than a question, or spread over
    several lines is not a rewritten question, so the original is used instead.
    Raises LLMError if the model fails.
    """
    if not history:
        return question
    conversation = "\n\n".join(
        f"User: {turn.question}\nAssistant: {turn.answer[:MAX_ANSWER_CHARACTERS]}"
        for turn in history[-MAX_TURNS:]
    )
    reply = llm.complete(
        REWRITE_PROMPT, f"Conversation:\n\n{conversation}\n\nLast question: {question}"
    ).strip()
    if not reply or "\n" in reply or len(reply) > len(question) + 300:
        return question
    return reply
