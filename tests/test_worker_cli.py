"""Проверки ошибок и режима ожидания отдельного worker."""

import json
import runpy
import sys
from pathlib import Path

import pytest

from src import worker
from src.config import Settings
from src.sqlite_model import SQLiteModel


def test_worker_records_invalid_base64(tmp_path):
    model = SQLiteModel(tmp_path / "tasks.sqlite3")
    member = model.submit_member("ip", "ru", "macOS")
    query = model.submit_query("invalid!", member.identifier, "bad")
    assert worker.run_cycle(model, 0, False)[1] == 1
    assert model.collect_response(query.identifier)[0].status == "error"
    model.close()


def test_worker_skips_unavailable_query(tmp_path, monkeypatch):
    model = SQLiteModel(tmp_path / "tasks.sqlite3")
    member = model.submit_member("ip", "ru", "macOS")
    query = model.submit_query("R0lGODlh", member.identifier, "demo")
    monkeypatch.setattr(model, "claim_query", lambda _identifier: False)
    assert worker.run_cycle(model, 0, True)[1] == 0
    assert model.collect_response(query.identifier) == []
    model.close()


def test_worker_waits_when_queue_is_empty(tmp_path, monkeypatch):
    settings = Settings("user", "pass", True,
                        str(tmp_path / "tasks.sqlite3"), 0.01)
    results = iter([(1, 1), (1, 0)])
    monkeypatch.setattr(worker, "run_cycle", lambda *_args: next(results))

    def stop_wait(_interval):
        raise KeyboardInterrupt

    monkeypatch.setattr(worker.time, "sleep", stop_wait)
    with pytest.raises(KeyboardInterrupt):
        worker.run_worker(settings)


def test_worker_entrypoint_and_interrupt(tmp_path, monkeypatch):
    config = tmp_path / "config.json"
    config.write_text(json.dumps({
        "username": "user", "password": "pass", "test_mode": True,
        "database": str(tmp_path / "tasks.sqlite3"),
        "poll_interval": 0.01,
    }), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [
        "worker", "--once", "--config", str(config),
    ])
    with pytest.raises(SystemExit) as ended:
        runpy.run_path(str(Path(worker.__file__)), run_name="__main__")
    assert ended.value.code == 0

    def interrupted(*_args, **_kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(worker, "run_worker", interrupted)
    assert worker.main(["--config", str(config)]) == 0
