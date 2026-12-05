"""Отправить два GIF в API и позднее забрать готовые WebM."""

import argparse
import base64
import json
from pathlib import Path

from src.client import ApiClient
from src.config import load_settings


INPUT_DIR = Path("build/examples")
STATE_FILE = Path("build/worker-demo.json")
SAMPLE_NAMES = ("two_frames", "eight_frames")


def submit(client: ApiClient) -> None:
    """Создать участника и две ожидающие задачи."""
    member = client.submit_member("127.0.0.1", "ru", "macOS")
    identifiers = {}
    for name in SAMPLE_NAMES:
        gif_bytes = (INPUT_DIR / f"{name}.gif").read_bytes()
        query = client.submit_query(gif_bytes, member["identifier"], name)
        identifier = query["identifier"]
        identifiers[name] = identifier
        responses = client.collect_response(identifier)
        print(f"{name}: Query #{identifier}, executing="
              f"{query['executing']}, Response={responses}")
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(identifiers), encoding="utf-8")


def results(client: ApiClient) -> None:
    """Получить результаты и сохранить их в build/examples."""
    identifiers = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    for name, identifier in identifiers.items():
        responses = client.collect_response(identifier)
        if not responses:
            print(f"{name}: Query #{identifier} ещё ожидает выполнения")
            continue
        response = responses[0]
        print(f"{name}: status={response['status']}, "
              f"duration={response['duration']} с")
        if response["status"] == "done":
            path = INPUT_DIR / f"worker-{name}.webm"
            path.write_bytes(base64.b64decode(response["output"]))
            print(f"Сохранён {path}")
        elif response["exception"]:
            print(response["exception"])


def main() -> None:
    """Выбрать отправку задач или чтение результата."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("submit", "results"))
    args = parser.parse_args()
    settings = load_settings()
    client = ApiClient(settings.username, settings.password)
    try:
        if args.action == "submit":
            submit(client)
        else:
            results(client)
    finally:
        client.close()


if __name__ == "__main__":
    main()
