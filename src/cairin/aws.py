"""
Starts the API on AWS.

The index comes from S3, and the key of the language model from the permissions
of the server. Everything else is the same as in `cairin serve`.
"""

import logging
import os
import time
from pathlib import Path
from typing import Any

import httpx

# The name is fixed, because __name__ is "__main__" when this module is started.
logger = logging.getLogger("cairin.aws")


def download_index(s3: Any, bucket: str, target: Path) -> None:
    """
    Copy all files of a bucket to the disk, unless an earlier start did so.

    The files first go to a temporary folder, so that an interrupted copy is
    never used. Raise FileNotFoundError if the bucket is empty.
    """
    if target.exists():
        return
    partial = target.with_name(target.name + ".partial")
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket):
        for item in page.get("Contents", []):
            path = partial / item["Key"]
            path.parent.mkdir(parents=True, exist_ok=True)
            s3.download_file(bucket, item["Key"], str(path))
    if not partial.exists():
        raise FileNotFoundError(f"The bucket {bucket} contains no index.")
    partial.rename(target)


def bedrock_auth(request: httpx.Request) -> httpx.Request:
    """
    Sign a request to Amazon Bedrock with a new short-term key.

    The key is calculated on this computer from the current AWS permissions, which
    takes no network request. No key has to be stored, and none can expire.
    """
    from aws_bedrock_token_generator import provide_token

    request.headers["Authorization"] = f"Bearer {provide_token()}"
    return request


def main() -> None:
    """Copy the index, load the models, and serve requests. Log how long the copy takes."""
    import boto3

    from cairin.cli import start_server
    from cairin.config import Settings
    from cairin.generation.base import OpenAICompatibleClient

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("cairin").setLevel(logging.INFO)
    settings = Settings()
    started = time.perf_counter()
    download_index(boto3.client("s3"), os.environ["CAIRIN_INDEX_BUCKET"], settings.index_dir)
    logger.info("The index was ready after %.1f s.", time.perf_counter() - started)
    # Users reach this address only through a private connection to the server.
    start_server(settings, OpenAICompatibleClient(settings, auth=bedrock_auth), "127.0.0.1", 8000)


if __name__ == "__main__":
    main()
