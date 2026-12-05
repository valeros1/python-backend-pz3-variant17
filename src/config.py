"""Настройки HTTP-сервера и отдельного процесса обработки задач."""

import json
from dataclasses import dataclass
from pathlib import Path


MIN_POLL_INTERVAL = 0


@dataclass(frozen=True)
class Settings:
    username: str
    password: str
    test_mode: bool
    database: str = "build/app.sqlite3"
    poll_interval: float = 1.0


def load_settings(path: str | Path | None = None) -> Settings:
    """Прочитать личный config.json или пример конфигурации."""
    chosen = Path(path) if path else Path("config.json")
    if path is None and not chosen.exists():
        chosen = Path(__file__).resolve().parent.parent / "config.example.json"
    data = json.loads(chosen.read_text(encoding="utf-8"))
    interval = data["poll_interval"]
    if type(interval) not in (int, float) or interval <= MIN_POLL_INTERVAL:
        raise ValueError("poll_interval должен быть положительным числом")
    return Settings(data["username"], data["password"],
                    data["test_mode"], data["database"], float(interval))
