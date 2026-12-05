"""Проверки очереди, отдельного исполнителя и результата конвертации."""

import base64
import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from examples.demo import SAMPLES, _check_webm, make_gif
from src.client import ApiClient
from src.config import Settings
from src.server import create_app
from src.sqlite_model import SQLiteModel
from src.worker import run_cycle


WEBM_HEADER = bytes.fromhex("1a45dfa3")


def test_http_queues_two_gifs_for_separate_worker(tmp_path):
    database = tmp_path / "tasks.sqlite3"
    settings = Settings("student", "secret", False, str(database), 0.01)
    with TestClient(create_app(settings)) as transport:
        client = ApiClient("student", "secret", transport=transport)
        member = client.submit_member("127.0.0.1", "ru", "macOS")
        queries = [client.submit_query(make_gif(sample),
                                       member["identifier"], sample.name)
                   for sample in (SAMPLES[1], SAMPLES[4])]
        for query in queries:
            assert query["executing"] == 0
            assert client.collect_response(query["identifier"]) == []

    config = tmp_path / "config.json"
    config.write_text(json.dumps({
        "username": "student", "password": "secret",
        "test_mode": False, "database": str(database),
        "poll_interval": 0.01,
    }), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "src.worker", "--once",
         "--config", str(config)],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True, text=True, check=True,
    )
    assert result.stdout.count("Response сохранена") == len(queries)

    model = SQLiteModel(database)
    for query, sample in zip(queries, (SAMPLES[1], SAMPLES[4])):
        responses = model.collect_response(query["identifier"])
        assert len(responses) == 1
        assert responses[0].status == "done"
        webm = base64.b64decode(responses[0].output)
        assert webm.startswith(WEBM_HEADER)
        _check_webm(webm, len(sample.colors))
    model.close()


def test_worker_recovers_old_pending_query_without_duplicate(tmp_path):
    model = SQLiteModel(tmp_path / "tasks.sqlite3")
    member = model.submit_member("127.0.0.1", "ru", "macOS", 1000)
    query = model.submit_query("R0lGODlh", member.identifier, "old", 1000)
    updated, count = run_cycle(model, updated=2000, test_mode=True)
    assert count == 1
    assert model.collect_response(query.identifier)[0].status == "test"
    assert run_cycle(model, updated, test_mode=True)[1] == 0
    assert len(model.collect_response(query.identifier)) == 1
    model.close()


def test_invalid_gif_is_saved_as_error(tmp_path):
    model = SQLiteModel(tmp_path / "tasks.sqlite3")
    member = model.submit_member("127.0.0.1", "ru", "macOS")
    argument = base64.b64encode(b"not a GIF").decode("ascii")
    query = model.submit_query(argument, member.identifier, "bad")
    assert run_cycle(model, updated=0, test_mode=False)[1] == 1
    response = model.collect_response(query.identifier)[0]
    assert response.status == "error"
    assert response.exception
    model.close()
