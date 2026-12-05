"""Отдельный процесс последовательно выполняет задачи из SQLite."""

import argparse
import base64
import logging
import subprocess
import sys
import time

from src.config import Settings, load_settings
from src.model import Query
from src.sqlite_model import SQLiteModel


LOGGER = logging.getLogger(__name__)
SUCCESS_EXIT_CODE = 0


def _execute(query: Query, test_mode: bool) -> tuple[str, str, str]:
    """Передать GIF консольной утилите и подготовить результат."""
    try:
        gif_bytes = base64.b64decode(query.argument, validate=True)
        if test_mode:
            LOGGER.info("Query #%s: тестовый режим", query.identifier)
            return "", "test", ""
        LOGGER.info("Query #%s: запуск src.converter", query.identifier)
        result = subprocess.run(
            [sys.executable, "-m", "src.converter"],
            input=gif_bytes, capture_output=True, check=False,
        )
        output = base64.b64encode(result.stdout).decode("ascii")
        error = result.stderr.decode("utf-8", errors="replace")
        status = ("done" if result.returncode == SUCCESS_EXIT_CODE
                  else "error")
        return output, status, error
    except (ValueError, base64.binascii.Error, OSError) as error:
        return "", "error", str(error)


def run_cycle(model: SQLiteModel, updated: int,
              test_mode: bool) -> tuple[int, int]:
    """Выполнить найденные задачи и вернуть время начала партии."""
    LOGGER.info("Поиск Query после updated=%s", updated)
    pending = model.pending_queries(after=updated)
    if not pending:
        pending = model.pending_queries()
    if not pending:
        LOGGER.info("Ожидающих задач нет")
        return updated, 0

    work_started = int(time.time())
    LOGGER.info("Найдено задач: %s; work_started=%s",
                len(pending), work_started)
    completed = 0
    for query in pending:
        if not model.claim_query(query.identifier):
            LOGGER.info("Query #%s уже недоступна", query.identifier)
            continue
        LOGGER.info("Query #%s: начало выполнения", query.identifier)
        started = time.monotonic()
        output, status, error = _execute(query, test_mode)
        duration = int(time.monotonic() - started)
        model.finish_query(query.identifier, output, status, error, duration)
        LOGGER.info("Query #%s: Response сохранена, status=%s",
                    query.identifier, status)
        completed += 1
    LOGGER.info("Партия завершена, updated=%s", work_started)
    return work_started, completed


def run_worker(settings: Settings, once: bool = False) -> None:
    """Опросить базу один раз или продолжать с интервалом N секунд."""
    model = SQLiteModel(settings.database)
    updated = 0
    try:
        while True:
            updated, completed = run_cycle(model, updated,
                                           settings.test_mode)
            if once:
                return
            if not completed:
                LOGGER.info("Ожидание N=%s секунд", settings.poll_interval)
                time.sleep(settings.poll_interval)
    finally:
        model.close()


def main(argv: list[str] | None = None) -> int:
    """Запустить worker как самостоятельную программу."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", help="путь к JSON-конфигурации")
    parser.add_argument("--once", action="store_true",
                        help="проверить базу один раз и завершиться")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, stream=sys.stdout,
                        format="%(asctime)s %(levelname)s %(message)s")
    settings = load_settings(args.config)
    LOGGER.info("Worker запущен, база=%s", settings.database)
    try:
        run_worker(settings, once=args.once)
    except KeyboardInterrupt:
        LOGGER.info("Worker остановлен")
    return SUCCESS_EXIT_CODE


if __name__ == "__main__":
    raise SystemExit(main())
