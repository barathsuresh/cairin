"""Tests for the commands, with real indexes, a fake embedder, and a fake language model."""

import json

import pytest
from typer.testing import CliRunner

from cairin import cli
from cairin.generation.base import LLMError


class FakeLLM:
    """Answers from the question alone, and records the questions."""

    def __init__(self):
        """Start without recorded questions."""
        self.asked = []

    def complete(self, system, user):
        """Rewrite a follow-up, fail, decline, or cite the first source."""
        question = user.rpartition("uestion: ")[2]
        self.asked.append(question)
        if "Conversation:" in user:
            return "banana?"
        if "broken" in question:
            raise LLMError("The language model could not be reached.")
        return "I could not find this in the documents." if "moon" in question else "Fruit [1]."


@pytest.fixture
def run(workspace, monkeypatch, tmp_path):
    """Return a function that runs a command on the small corpus."""
    monkeypatch.chdir(tmp_path)  # Without this, the real .env file would be read.
    llm = FakeLLM()
    monkeypatch.setattr(cli, "open_components", lambda settings: workspace.components)
    monkeypatch.setattr(cli, "open_reranker", lambda settings: None)
    monkeypatch.setattr(cli, "open_llm", lambda settings: llm)

    def run(*arguments, questions=None):
        """Run the command, after writing the questions to a file if there are any."""
        if questions is not None:
            path = tmp_path / "questions.jsonl"
            path.write_text("\n".join(map(json.dumps, questions)))
            arguments = (*arguments, "--dataset", str(path))
        return CliRunner().invoke(cli.app, arguments)

    run.llm = llm
    return run


def item(question, page=None, **values):
    """Create an evaluation question that is answered by one page, or by none."""
    heading = {"one.md": "One", "two.md": "Two"}.get(page)
    section = {"source": "guide", "file_path": page, "heading": heading}
    return {"question": question, "expected": [section] if page else [], **values}


def summary(output, label):
    """Return the value that the summary shows for a label."""
    lines = [line for line in output.splitlines() if line.strip().startswith(label)]
    assert len(lines) == 1, output
    return lines[0].strip().removeprefix(label).strip()


def test_evaluation_counts_every_outcome_once(run):
    """A correct, a wrong, a declined, and a failed answer each appear in the right total."""
    result = run(
        "eval",
        questions=[
            item("apple", "one.md", answer="fruit"),
            item("xxx apple", "one.md", answer="fruit"),
            item("banana", "two.md", answer="vegetable"),
            item("moon apple", "one.md", answer="fruit"),
            item("broken apple", "one.md", answer="fruit"),
            item("moon"),
            item("sun"),
        ],
    )
    assert result.exit_code == 0, result.output
    assert summary(result.output, "Hit rate") == "1.000"
    assert summary(result.output, "Correct") == "2 / 5"
    assert summary(result.output, "Declined, although answerable") == "2 / 5"
    assert summary(result.output, "Declined, as it should") == "1 / 2"
    assert summary(result.output, "Model failures") == "1"


def test_evaluation_rewrites_a_follow_up_before_the_search(run):
    """The page about bananas is found although the follow-up does not name it."""
    history = [{"question": "banana", "answer": "Fruit."}]
    follow_up = item("And that one?", "two.md", answer="fruit", history=history)
    result = run("eval", questions=[follow_up])
    assert "searched as: banana?" in result.output
    assert "search: correct at 1" in result.output
    assert run.llm.asked == ["And that one?", "banana?"]


def test_search_only_evaluation_skips_follow_ups(run):
    """A follow-up needs the model. Searching for it as it is would give a false score."""
    history = [{"question": "banana", "answer": "Fruit."}]
    result = run(
        "eval",
        "--retrieval-only",
        questions=[item("apple", "one.md"), item("And that one?", "two.md", history=history)],
    )
    assert "Search, 1 questions" in result.output
    assert run.llm.asked == []


def test_query_prints_the_answer_with_its_citation(run):
    """The number in the answer is explained by the full reference."""
    result = run("query", "apple")
    assert "Fruit [1]." in result.output
    assert "[1] [guide/one.md#One]" in result.output


def test_query_reports_a_model_failure(run):
    """Scripts can detect the failure, and the user sees the reason instead of a traceback."""
    result = run("query", "broken")
    assert result.exit_code == 1
    assert "could not be reached" in result.output


def test_search_only_query_does_not_call_the_model(run):
    """The search can be inspected without a language model."""
    assert "[guide/two.md#Two]" in run("query", "banana", "--retrieval-only").output
    assert run.llm.asked == []


def test_missing_dataset_is_explained(run):
    """The user sees which file is missing."""
    result = run("eval", "--dataset", "missing.jsonl")
    assert result.exit_code == 2
    assert "missing.jsonl" in result.output


def test_server_accepts_connections_only_from_this_computer(run, monkeypatch):
    """The API has no login, so it must not be reachable from the network."""
    served = {}
    monkeypatch.setattr("uvicorn.run", lambda app, **options: served.update(options))
    assert run("serve", "--port", "9000").exit_code == 0
    assert served == {"host": "127.0.0.1", "port": 9000}


def test_server_can_accept_connections_from_outside_a_container(run, monkeypatch):
    """Inside a container, requests come from outside, so the address must be selectable."""
    served = {}
    monkeypatch.setattr("uvicorn.run", lambda app, **options: served.update(options))
    assert run("serve", "--host", "0.0.0.0").exit_code == 0
    assert served == {"host": "0.0.0.0", "port": 8000}
