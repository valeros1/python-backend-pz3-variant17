"""Проверки выбора и чтения конфигурации."""

import json

import pytest

from src.config import load_settings


def test_local_config_and_default(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert load_settings().poll_interval > 0
    config = tmp_path / "config.json"
    config.write_text(json.dumps({
        "username": "user", "password": "pass", "test_mode": True,
        "database": "tasks.sqlite3", "poll_interval": 2,
    }), encoding="utf-8")
    assert load_settings().username == "user"
    assert load_settings(config).poll_interval == 2


@pytest.mark.parametrize("interval", [0, -1, True, "1"])
def test_rejects_bad_poll_interval(tmp_path, interval):
    config = tmp_path / "config.json"
    config.write_text(json.dumps({
        "username": "user", "password": "pass", "test_mode": True,
        "database": "tasks.sqlite3", "poll_interval": interval,
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="положительным"):
        load_settings(config)
