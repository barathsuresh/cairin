"""
Starts the API on AWS.

The key of the language model comes from the permissions of the server. Everything
else is the same as in `cairin serve`.
"""

import httpx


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
    """Load the models, connect to the database, and serve requests."""
    from cairin.cli import start_server
    from cairin.config import Settings
    from cairin.generation.base import OpenAICompatibleClient

    settings = Settings()
    # The network rules of the server allow connections only from the load balancer.
    start_server(settings, OpenAICompatibleClient(settings, auth=bedrock_auth), "0.0.0.0", 8000)


if __name__ == "__main__":
    main()
