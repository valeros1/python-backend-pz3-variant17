"""Ошибочные XML-поля и ограничения записей SQLite."""

import pytest

from src.model import ModelError
from src.sqlite_model import SQLiteModel
from src.xml_codec import XmlError, parse_fields


@pytest.mark.parametrize("document", [
    b"<wrong />",
    b"<member id='1' />",
    b"<member><ip id='1'>x</ip></member>",
    b"<member><ip><value>x</value></ip></member>",
    b"<member><ip>x</ip><ip>y</ip></member>",
    b"<member><identifier>abc</identifier></member>",
])
def test_xml_rejects_bad_fields(document):
    with pytest.raises(XmlError):
        parse_fields(document, "member")


def test_sqlite_validates_fields_and_identifiers(tmp_path):
    model = SQLiteModel(tmp_path / "tasks.sqlite3")
    member = model.submit_member("127.0.0.1", "ru", "macOS")
    with pytest.raises(ModelError, match="datetime"):
        model.submit_member("ip", "ru", "macOS", datetime=True)
    with pytest.raises(ModelError, match="изменяемые"):
        model.adjust_member(member.identifier, {})
    with pytest.raises(ModelError, match="неизвестное"):
        model.adjust_member(member.identifier, {"other": "x"})
    with pytest.raises(ModelError, match="целое"):
        model.adjust_member(member.identifier, {"datetime": True})
    with pytest.raises(ModelError, match="строка"):
        model.adjust_member(member.identifier, {"ip": 123})
    with pytest.raises(ModelError, match="фильтра"):
        model.collect_member({"other": "x"})
    with pytest.raises(ModelError, match="identifier"):
        model.get_query("bad")
    with pytest.raises(ModelError, match="не найден"):
        model.get_query(999)
    model.close()


def test_sqlite_adjusts_query_member(tmp_path):
    model = SQLiteModel(tmp_path / "tasks.sqlite3")
    first = model.submit_member("ip1", "ru", "macOS")
    second = model.submit_member("ip2", "ru", "macOS")
    query = model.submit_query("GIF", first.identifier, "demo")
    changed = model.adjust_query(query.identifier,
                                 {"member": second.identifier})
    assert changed.member == second.identifier
    assert model.collect_query(second.identifier) == [changed]
    with pytest.raises(ModelError, match="не найден"):
        model.adjust_query(query.identifier, {"member": 999})
    model.close()
