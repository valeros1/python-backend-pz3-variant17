"""Отправить GIF и дождаться WebM через SSE."""

import argparse
import asyncio
import base64
from pathlib import Path

from src.client import ApiClient, AsyncApiClient
from src.config import load_settings


async def convert(gif_path: Path, member: int) -> None:
    settings = load_settings()
    client = AsyncApiClient(settings.username, settings.password)
    try:
        response = await client.submit_and_wait(
            gif_path.read_bytes(), member, gif_path.name,
            on_status=lambda status: print(f"SSE: {status}"),
        )
    finally:
        await client.close()
    print(f"Response: status={response['status']}")
    if response["status"] == "done":
        output = Path("build/examples") / f"async-{gif_path.stem}.webm"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(base64.b64decode(response["output"]))
        print(f"WebM сохранён: {output}")
    elif response["exception"]:
        print(response["exception"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gif", type=Path, help="путь к GIF-файлу")
    args = parser.parse_args()
    settings = load_settings()
    client = ApiClient(settings.username, settings.password)
    try:
        member = client.submit_member("127.0.0.1", "ru", "macOS")
    finally:
        client.close()
    asyncio.run(convert(args.gif, member["identifier"]))


if __name__ == "__main__":
    main()
