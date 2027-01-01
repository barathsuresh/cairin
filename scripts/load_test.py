"""
Measures how the API behaves when several people ask questions at the same time.

Each simulated person sends a question, waits for the answer, and sends the next one.
The questions come from the evaluation set. Every answer uses the configured language
model, which may cost money.

    uv run python scripts/load_test.py http://localhost:8000 --users 1 5 10 20 --seconds 60
"""

import argparse
import asyncio
import json
import statistics
import time
from itertools import cycle
from pathlib import Path

import httpx

QUESTIONS = Path(__file__).parent.parent / "data" / "eval" / "golden.jsonl"


async def run(
    url: str,
    questions: list[str],
    users: int,
    seconds: float,
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[list[float], int]:
    """
    Ask questions for the given time, and return the answer times and the failures.

    Requests that are under way at the end are completed, so that slow answers are
    not missing from the result. `transport` replaces the network in tests.
    """
    times: list[float] = []
    failures = 0
    upcoming = cycle(questions)
    end = time.perf_counter() + seconds

    async def person(client: httpx.AsyncClient) -> None:
        """Ask one question after the other until the time is over."""
        nonlocal failures
        while time.perf_counter() < end:
            start = time.perf_counter()
            try:
                reply = await client.post("/query", json={"question": next(upcoming)})
                reply.raise_for_status()
            except httpx.HTTPError:
                failures += 1
                await asyncio.sleep(0.01)  # A server that is down must not be flooded.
            else:
                times.append(time.perf_counter() - start)

    # Without this limit, httpx would let only 100 people connect at the same time.
    limits = httpx.Limits(max_connections=users)
    async with httpx.AsyncClient(
        base_url=url, timeout=120, limits=limits, transport=transport
    ) as client:
        await asyncio.gather(*(person(client) for _ in range(users)))
    return times, failures


def summary(users: int, seconds: float, times: list[float], failures: int) -> str:
    """Return one table row with the counts, the rate, the median, and the 95th percentile."""
    median = p95 = "-"
    if times:
        median = f"{statistics.median(times):.1f} s"
        p95 = f"{statistics.quantiles([*times, *times], n=20, method='inclusive')[-1]:.1f} s"
    rate = len(times) / seconds
    return f"| {users:5} | {len(times):7} | {failures:4} | {rate:11.2f} | {median:>8} | {p95:>8} |"


def main() -> None:
    """Run the test once for each number of people, and print a table."""
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("url", help="Address of the API")
    parser.add_argument("--users", type=int, nargs="+", default=[1, 5, 10, 20])
    parser.add_argument("--seconds", type=float, default=60)
    arguments = parser.parse_args()
    lines = QUESTIONS.read_text(encoding="utf-8").splitlines()
    questions = [json.loads(line)["question"] for line in lines]

    print("| Users | Answers | Fail | Answers / s |   Median |      95% |")
    print("|------:|--------:|-----:|------------:|---------:|---------:|")
    for users in arguments.users:
        start = time.perf_counter()
        times, failures = asyncio.run(run(arguments.url, questions, users, arguments.seconds))
        print(summary(users, time.perf_counter() - start, times, failures), flush=True)


if __name__ == "__main__":
    main()
