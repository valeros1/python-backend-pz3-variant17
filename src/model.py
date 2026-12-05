"""Типы записей для SQLite-модели варианта 17."""

from typing import NamedTuple


class ModelError(ValueError):
    """Операция не согласуется с текущими данными."""


class Member(NamedTuple):
    identifier: int
    datetime: int
    ip: str
    locale: str
    platform: str


class Query(NamedTuple):
    identifier: int
    datetime: int
    argument: str
    member: int
    description: str
    executing: int


class Response(NamedTuple):
    identifier: int
    datetime: int
    output: str
    status: str
    exception: str
    query: int
    cache_hit: int
    duration: int


class ReportRow(NamedTuple):
    argument: str | None
    cache_hit: int
    status: str
