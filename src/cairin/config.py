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

    # Address of a PostgreSQL database with a published index. Searches use it instead of
    # the local index. Empty: the local index is used.
    database_url: SecretStr = SecretStr("")

    # Measured in tokens. The embedder ignores input beyond 512 tokens, so the
    # default leaves room for the special tokens that it adds.
    chunk_size: int = Field(default=450, gt=0)
    chunk_overlap: int = Field(default=60, ge=0)

    embedding_model: str = "BAAI/bge-small-en-v1.5"
    # Placed before each question, as the authors of the default model recommend.
    # Another model may need a different text, or none.
    query_instruction: str = "Represent this sentence for searching relevant passages:"

    vector_top_k: int = Field(default=20, gt=0)
    bm25_top_k: int = Field(default=20, gt=0)
    final_top_k: int = Field(default=6, gt=0)
    # Sorts the candidates of both searches again. Leave it empty to skip this step.
    rerank_model: str = "cross-encoder/ms-marco-MiniLM-L6-v2"

    llm_base_url: str = "https://api.openai.com/v1"
    # SecretStr hides the key when settings are printed or logged.
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""
    # Sent only when set, because some models reject this option.
    llm_reasoning_effort: str = ""
    # Seconds after which a silent model is asked once more. 0 waits up to 180 s, once.
    llm_retry_after: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def check_overlap(self) -> Self:
        """
        Limit the overlap to half of the chunk size.

        A larger overlap would leave little or no room for new text in a chunk
        that also contains the heading breadcrumb.
        """
        if self.chunk_overlap * 2 > self.chunk_size:
            raise ValueError("chunk_overlap must be at most half of chunk_size")
        return self
