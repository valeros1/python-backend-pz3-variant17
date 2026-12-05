"""Проверка ожидания результата через SSE-клиент."""

import asyncio
import base64

import httpx
import pytest

from examples.demo import SAMPLES, _check_webm, make_gif
from src.client import AsyncApiClient
from src.config import Settings
from src.server import create_app
from src.sqlite_model import SQLiteModel
from src.worker import run_cycle


def test_async_client_waits_for_worker(tmp_path):
    database = tmp_path / "tasks.sqlite3"
    server_model = SQLiteModel(database)
    worker_model = SQLiteModel(database)
    member = server_model.submit_member("127.0.0.1", "ru", "macOS")
    settings = Settings("student", "secret", True, str(database), 0.01)
    app = create_app(settings, server_model)

    async def scenario():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test", timeout=None,
        ) as http:
            client = AsyncApiClient("student", "secret", transport=http)
            statuses = []

            async def finish_job():
                while not worker_model.pending_queries():
                    await asyncio.sleep(0.01)
                await asyncio.to_thread(run_cycle, worker_model, 0, True)

            worker = asyncio.create_task(finish_job())
            async with asyncio.timeout(5):
                response = await client.submit_and_wait(
                    b"GIF89a", member.identifier, "demo", statuses.append,
                )
            await worker
            assert response["status"] == "test"
            assert statuses[-1] == "test"

    try:
        asyncio.run(scenario())
    finally:
        server_model.close()
        worker_model.close()


@pytest.mark.parametrize("gif, expected", [
    (make_gif(SAMPLES[1]), "done"),
    (b"not a GIF", "error"),
])
def test_async_client_and_converter(tmp_path, gif, expected):
    database = tmp_path / "tasks.sqlite3"
    server_model = SQLiteModel(database)
    worker_model = SQLiteModel(database)
    member = server_model.submit_member("127.0.0.1", "ru", "macOS")
    settings = Settings("student", "secret", False, str(database), 0.01)

    async def scenario():
        transport = httpx.ASGITransport(app=create_app(settings, server_model))
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test", timeout=None,
        ) as http:
            client = AsyncApiClient("student", "secret", transport=http)
            statuses = []

            async def work():
                while not worker_model.pending_queries():
                    await asyncio.sleep(0.01)
                await asyncio.to_thread(run_cycle, worker_model, 0, False)

            worker = asyncio.create_task(work())
            async with asyncio.timeout(10):
                response = await client.submit_and_wait(
                    gif, member.identifier, "integration", statuses.append,
                )
            await worker
            assert response["status"] == expected
            assert statuses[-1] == expected
            if expected == "done":
                _check_webm(base64.b64decode(response["output"]),
                            len(SAMPLES[1].colors))
            else:
                assert response["exception"]

    try:
        asyncio.run(scenario())
    finally:
        server_model.close()
        worker_model.close()
