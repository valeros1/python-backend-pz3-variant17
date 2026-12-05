"""Проверки консольного входа и выхода конвертера."""

import io
import runpy
import sys
import tempfile
from pathlib import Path

from examples.demo import SAMPLES, make_gif
from src import converter


def test_converter_entrypoint_reads_gif_and_writes_webm(monkeypatch):
    with (tempfile.TemporaryFile() as source,
          tempfile.TemporaryFile() as output,
          tempfile.TemporaryFile() as errors):
        source.write(make_gif(SAMPLES[1]))
        source.seek(0)
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(source))
        monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(output))
        monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(errors))
        path = Path(converter.__file__)
        try:
            runpy.run_path(str(path), run_name="__main__")
        except SystemExit as error:
            assert error.code == 0
        output.seek(0)
        assert output.read().startswith(bytes.fromhex("1a45dfa3"))


def test_converter_reports_missing_ffmpeg(monkeypatch):
    def missing():
        raise RuntimeError("ffmpeg unavailable")

    monkeypatch.setattr(converter, "get_ffmpeg_exe", missing)
    assert converter.main() == 1
