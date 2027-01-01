"""Tests for the load test, with a simulated server."""

import asyncio
import importlib.util
from pathlib import Path

import httpx

SCRIPT = Path(__file__).parent.parent / "scripts" / "load_test.py"
spec = importlib.util.spec_from_file_location("load_test", SCRIPT)
load_test = importlib.util.module_from_spec(spec)
spec.loader.exec_module(load_test)


def test_users_ask_at_the_same_time_and_failures_are_counted():
    """A failed request must lower the result, not stop the test or count as a fast answer."""
    active = most = calls = 0

    async def handler(request):
        """Answer slowly. Every third request fails, in turn by status and by connection."""
        nonlocal active, most, calls
        calls += 1
        number = calls
        active += 1
        most = max(most, active)
        await asyncio.sleep(0.01)
        active -= 1
        if number % 6 == 0:
            raise httpx.ConnectError("no connection")
        return httpx.Response(503 if number % 3 == 0 else 200, json={})

    times, failures = asyncio.run(
        load_test.run("http://test", ["a", "b"], 4, 0.2, httpx.MockTransport(handler))
    )
    assert most == 4
    assert len(times) + failures == calls
    assert failures == calls // 3
    assert min(times) >= 0.01


def test_summary_shows_typical_and_slow_answers():
    """The 95th percentile shows the slow answers that a median hides."""
    line = load_test.summary(5, 10, [1.0] * 90 + [9.0] * 10, 2)
    assert line == "|     5 |     100 |    2 |       10.00 |    1.0 s |    9.0 s |"
    assert "-" in load_test.summary(5, 10, [], 3)
