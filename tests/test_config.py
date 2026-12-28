"""Tests for the application settings."""

import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from cairin.config import Settings

ENV_EXAMPLE = Path(__file__).parents[1] / ".env.example"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """Remove the developer's own CAIRIN_ variables, so results do not depend on them."""
    for name in list(os.environ):
        if name.upper().startswith("CAIRIN_"):
            monkeypatch.delenv(name)


def test_env_example_matches_settings():
    """The template lists every setting, with the same values as the defaults."""
    lines = ENV_EXAMPLE.read_text().splitlines()
    names = {line.split("=")[0] for line in lines if line and not line.startswith("#")}

    assert names == {f"CAIRIN_{field.upper()}" for field in Settings.model_fields}
    assert Settings(_env_file=ENV_EXAMPLE) == Settings(_env_file=None)


def test_environment_overrides_env_file(monkeypatch):
    """An environment variable takes priority over the .env file."""
    monkeypatch.setenv("CAIRIN_CHUNK_SIZE", "300")
    assert Settings(_env_file=ENV_EXAMPLE).chunk_size == 300


def test_overlap_is_limited_to_half_of_the_chunk_size():
    """An overlap above half of the chunk size is rejected."""
    with pytest.raises(ValidationError, match="chunk_overlap"):
        Settings(_env_file=None, chunk_size=100, chunk_overlap=51)


def test_api_key_is_hidden_when_printed():
    """Printing the settings does not reveal the API key."""
    assert "secret-value" not in repr(Settings(_env_file=None, llm_api_key="secret-value"))
