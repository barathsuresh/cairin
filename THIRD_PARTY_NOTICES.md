# Third-Party Notices

Cairin uses the following work of others. Each item keeps its own license, and the [MIT License](LICENSE) of Cairin does not apply to it. This repository contains no copies of these items; they are downloaded during installation or on first use.

The tables list the direct dependencies. The licenses were read from the installed packages and the model pages on 2027-01-01. `uv.lock` and `frontend/package-lock.json` list every package with its exact version.

## Python packages

| Package | License |
|---|---|
| [Chroma](https://github.com/chroma-core/chroma) | Apache-2.0 |
| [FastAPI](https://github.com/fastapi/fastapi) | MIT |
| [HTTPX](https://github.com/encode/httpx) | BSD-3-Clause |
| [Hugging Face Hub](https://github.com/huggingface/huggingface_hub) | Apache-2.0 |
| [NumPy](https://github.com/numpy/numpy) | BSD-3-Clause, with parts under other permissive licenses |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | MIT |
| [pydantic-settings](https://github.com/pydantic/pydantic-settings) | MIT |
| [PyTorch](https://github.com/pytorch/pytorch) | BSD-3-Clause, with parts under other permissive licenses |
| [Sentence Transformers](https://github.com/huggingface/sentence-transformers) | Apache-2.0 |
| [Tokenizers](https://github.com/huggingface/tokenizers) | Apache-2.0 |
| [Typer](https://github.com/fastapi/typer) | MIT |
| [Uvicorn](https://github.com/encode/uvicorn) | BSD-3-Clause |
| [AWS Bedrock Token Generator](https://github.com/aws/aws-bedrock-token-generator-python) (only for AWS) | Apache-2.0 |
| [Psycopg](https://github.com/psycopg/psycopg) (only for PostgreSQL) | LGPL-3.0-only |
| [pytest](https://github.com/pytest-dev/pytest) (development) | MIT |
| [Ruff](https://github.com/astral-sh/ruff) (development) | MIT |

Some packages that these require use other licenses, among them the Mozilla Public License 2.0 (`certifi`, `orjson`, `tqdm`). Psycopg is used as an unmodified library.

## JavaScript packages

| Package | License |
|---|---|
| [React and React DOM](https://github.com/facebook/react) | MIT |
| [react-markdown](https://github.com/remarkjs/react-markdown) | MIT |
| [remark-gfm](https://github.com/remarkjs/remark-gfm) | MIT |
| [Vite](https://github.com/vitejs/vite) and its [React plugin](https://github.com/vitejs/vite-plugin-react) (development) | MIT |
| [TypeScript](https://github.com/microsoft/TypeScript) (development) | Apache-2.0 |
| [Type definitions for React](https://github.com/DefinitelyTyped/DefinitelyTyped) (development) | MIT |

## Font

| Font | License |
|---|---|
| [Atkinson Hyperlegible Next](https://www.brailleinstitute.org/freefont/), through Fontsource | SIL Open Font License 1.1 |

The build of the chat interface copies the font files into `frontend/dist`.

## Models

| Model | Use | License |
|---|---|---|
| [BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) | Search by meaning | MIT |
| [cross-encoder/ms-marco-MiniLM-L6-v2](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2) | Reranking | Apache-2.0 |

The container image includes both models. The language model is selected by the user and is subject to the terms of its provider.

## Documents

The AWS documentation belongs to Amazon Web Services, Inc. or its affiliates. It is not part of this repository. "AWS" and the names of its services are trademarks of their owner and are used only to identify them.
