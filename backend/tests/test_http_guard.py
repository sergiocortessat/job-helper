"""The guard in conftest.py: no test sends a real HTTP request."""

import asyncio

import httpx
import pytest


def test_a_real_sync_request_fails() -> None:
    with pytest.raises(AssertionError, match="real HTTP request"):
        httpx.get("http://127.0.0.1:9/")


def test_a_real_async_request_fails() -> None:
    async def fetch() -> None:
        async with httpx.AsyncClient() as client:
            await client.get("http://127.0.0.1:9/")

    with pytest.raises(AssertionError, match="real HTTP request"):
        asyncio.run(fetch())


def test_a_mock_transport_still_answers() -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"ok": True}))
    with httpx.Client(transport=transport) as client:
        assert client.get("https://jobs.example.test/").json() == {"ok": True}
