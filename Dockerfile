# Backend image: the API and both search models. The index and all settings,
# including the key of the language model, are supplied when a container starts.

FROM ghcr.io/astral-sh/uv:0.14.0 AS uv

# Passes requests from AWS Lambda to the API. It does nothing outside of Lambda.
FROM public.ecr.aws/awsguru/aws-lambda-adapter:1.1.0 AS adapter

FROM python:3.14-slim
COPY --from=adapter /lambda-adapter /opt/extensions/lambda-adapter
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app

# Compiled modules start faster, and cannot be written later on a read-only disk.
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never

# The dependencies form their own layer, so a change in the code does not reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra aws --no-install-project

COPY README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev --extra aws --no-editable
ENV PATH=/app/.venv/bin:$PATH

# Load the default models once to store them. Later starts do not need the internet.
# The build stops if a model has changed, because its vectors might not match the index.
ENV HF_HOME=/opt/models
RUN python -c "from cairin import cli; s = cli.Settings(); \
cli.LocalEmbedder(s.embedding_model); cli.open_reranker(s)" \
    && test -d /opt/models/hub/models--BAAI--bge-small-en-v1.5/snapshots/5c38ec7c405ec4b44b94cc5a9bb96e735b38267a \
    && test -d /opt/models/hub/models--cross-encoder--ms-marco-MiniLM-L6-v2/snapshots/233902d25c440f23af6f7d6e94d2946bac0bee0a \
    && chmod -R a+rX /opt/models
ENV HF_HUB_OFFLINE=1

# Chroma must be able to write to its index, and only /tmp is writable on AWS Lambda.
ENV CAIRIN_INDEX_DIR=/tmp/indexes HOME=/tmp

# PyTorch starts one thread for each processor that it can see, which may be more than the
# container may use. The search is then several times slower. Three suit 4 GB on AWS Lambda.
ENV OMP_NUM_THREADS=3

USER 1000
EXPOSE 8000
CMD ["cairin", "serve", "--host", "0.0.0.0"]
