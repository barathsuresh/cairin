"""Tests for rewriting follow-up questions."""

import pytest

from cairin.retrieval.rewrite import MAX_ANSWER_CHARACTERS, Turn, rewrite_question


class FakeLLM:
    """Returns a fixed reply and records the message."""

    message = ""

    def __init__(self, reply):
        """Keep the reply."""
        self.reply = reply

    def complete(self, system, user):
        """Return the reply."""
        self.message = user
        return self.reply


def test_first_question_is_not_changed():
    """The model is not called when there is no earlier message."""
    llm = FakeLLM("other")
    assert rewrite_question("Why?", [], llm) == "Why?"
    assert not llm.message


def test_recent_messages_are_sent_and_long_answers_are_shortened():
    """Only the last three messages are included, with the question at the end."""
    llm = FakeLLM(" Why does S3 fail? ")
    turns = [Turn(f"q{number}", "x" * 5000) for number in range(5)]
    assert rewrite_question("Why?", turns, llm) == "Why does S3 fail?"
    assert "q1" not in llm.message and "q2" in llm.message
    assert llm.message.count("x") == 3 * MAX_ANSWER_CHARACTERS
    assert llm.message.endswith("Last question: Why?")


@pytest.mark.parametrize("reply", ["", "Line one\nLine two", "x" * 400])
def test_unusable_reply_keeps_the_original_question(reply):
    """A reply that does not look like a question is not searched."""
    assert rewrite_question("Why?", [Turn("q", "a")], FakeLLM(reply)) == "Why?"
