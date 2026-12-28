"""Application settings, read from environment variables and the .env file."""

from pathlib import Path
from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    All configurable values, with defaults suited to local development.

    Each field is set by a variable with the CAIRIN_ prefix, for example
    CAIRIN_CHUNK_SIZE. Environment variables take priority over the .env file.
    Invalid values raise an error at startup rather than during a later step.
    """

    model_config = SettingsConfigDict(env_prefix="CAIRIN_", env_file=".env", extra="ignore")

    data_dir: Path = Path("./data")
    index_dir: Path = Path("./data/indexes")

    # Measured in tokens. The embedder ignores input beyond 512 tokens, so the
    # default leaves room for the special tokens that it adds.
    chunk_size: int = Field(default=450, gt=0)
    chunk_overlap: int = Field(default=60, ge=0)

    embedding_model: str = "BAAI/bge-small-en-v1.5"

    vector_top_k: int = Field(default=20, gt=0)
    bm25_top_k: int = Field(default=20, gt=0)
    final_top_k: int = Field(default=6, gt=0)

    llm_base_url: str = "https://api.openai.com/v1"
    # SecretStr hides the key when settings are printed or logged.
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""

    @model_validator(mode="after")
    def check_overlap(self) -> Self:
        """
        Require the overlap to be smaller than the chunk size.

        Otherwise each chunk would only repeat the previous one, and splitting a
        document would never finish.
        """
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        return self
