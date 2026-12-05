"""Проверки закрытия клиентов и ошибок SSE-протокола."""

import asyncio

import httpx
import pytest

from src.client import ApiClient, ApiError, AsyncApiClient


def test_owned_clients_close():
    client = ApiClient("student", "secret")
    client.close()
    async_client = AsyncApiClient("student", "secret")
    asyncio.run(async_client.close())


@pytest.mark.parametrize("case", ["http_error", "early_close",
                                  "no_result", "done"])
def test_async_client_handles_sse_responses(case):
    def handler(request):
        path = request.url.path
        if path == "/api/submit-query":
            return httpx.Response(200, content=(
                b"<query><identifier>1</identifier></query>"))
        if path == "/api/query-events/1":
            if case == "http_error":
                return httpx.Response(403)
            body = b"data: pending\n\n" if case == "early_close" else (
                b"data: done\n\n")
            return httpx.Response(200, content=body)
        body = (b"<responses />" if case == "no_result" else
                b"<responses><item><status>done</status></item></responses>")
        return httpx.Response(200, content=body)

    async def scenario():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test",
        ) as http:
            client = AsyncApiClient("student", "secret", transport=http)
            if case == "done":
                assert (await client.submit_and_wait(
                    b"GIF89a", 1, "demo"))["status"] == "done"
            else:
                with pytest.raises(ApiError):
                    await client.submit_and_wait(b"GIF89a", 1, "demo")
            await client.close()

    asyncio.run(scenario())
