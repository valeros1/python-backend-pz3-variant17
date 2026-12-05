"""Проверки XML API, авторизации и связанных записей."""

import time

import pytest
from fastapi.testclient import TestClient

from src.client import ApiClient, ApiError
from src.config import Settings
from src.server import create_app
from src.sqlite_model import SQLiteModel


@pytest.fixture
def api():
    model = SQLiteModel(":memory:")
    settings = Settings("student", "secret", False)
    with TestClient(create_app(settings, model)) as transport:
        yield ApiClient("student", "secret", transport=transport), model
    model.close()


def test_xml_api_crud(api):
    client, model = api
    member = client.submit_member("127.0.0.1", "ru", "macOS", 1000)
    member_id = member["identifier"]
    assert client.collect_member({"locale": "ru"}) == [member]
    updated = client.adjust_member(member_id, {"locale": "en"})
    assert updated["locale"] == "en"
    query = client.submit_query(b"GIF89a", member_id, "first",
                                int(time.time()))
    query_id = query["identifier"]
    assert client.collect_query(member_id) == [query]
    changed = client.adjust_query(query_id, {"description": "second"})
    assert client.collect_query(
        member_id, {"description": "second"}) == [changed]
    result = model.finish_query(query_id, "WebM", "done", "", 1)
    assert (client.collect_response(query_id)[0]["identifier"]
            == result.identifier)
    assert client.collect_report()[0]["status"] == "done"
    assert client.discard_query(query_id)["identifier"] == query_id
    assert client.discard_member(member_id)["identifier"] == member_id
    assert client.collect_member() == []
    client.close()


def test_http_rejects_invalid_input(api):
    client, _model = api
    transport = client.transport
    endpoint = "/api/submit-member"
    wrong_auth = transport.post(endpoint, auth=("student", "wrong"))
    assert wrong_auth.status_code == 401
    malformed = transport.post(endpoint, auth=client.auth,
                               content=b"<member>")
    assert malformed.status_code == 400
    missing = transport.post(endpoint, auth=client.auth,
                             content=b"<member><ip>x</ip></member>")
    assert missing.status_code == 400
    member = client.submit_member("127.0.0.1", "ru", "macOS")
    with pytest.raises(ApiError, match="HTTP 400"):
        client.submit_query(b"GIF89a", 999, "unknown member")
    body = (b"<query><argument>bad!</argument><member>"
            + str(member["identifier"]).encode() +
            b"</member><description>x</description></query>")
    invalid_gif = transport.post("/api/submit-query", auth=client.auth,
                                 content=body)
    assert invalid_gif.status_code == 400
