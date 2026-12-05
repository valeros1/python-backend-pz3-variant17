"""HTTP API для постановки задач преобразования в очередь SQLite."""

import asyncio
import base64
from collections.abc import Callable
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from src.config import Settings, load_settings
from src.model import InMemoryModel, ModelError
from src.sqlite_model import SQLiteModel
from src.xml_codec import XmlError, parse_fields, render_xml


def _xml(name: str, value) -> Response:
    return Response(render_xml(name, value), media_type="application/xml")


def _required(fields: dict, *names: str) -> dict:
    missing = set(names) - fields.keys()
    if missing:
        raise XmlError(f"Не хватает поля: {sorted(missing)[0]}")
    return {name: fields[name] for name in names}


def _make_authenticator(settings: Settings) -> Callable:
    security = HTTPBasic(auto_error=False)

    def authenticate(credentials: HTTPBasicCredentials | None =
                     Depends(security)) -> None:
        valid = (credentials is not None
                 and credentials.username == settings.username
                 and credentials.password == settings.password)
        if not valid:
            raise HTTPException(401, "Unauthorized",
                                headers={"WWW-Authenticate": "Basic"})

    return authenticate


def _register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ModelError)
    @app.exception_handler(XmlError)
    async def bad_input(_request: Request, error: Exception) -> Response:
        return Response(render_xml("error", {"message": str(error)}),
                        status_code=400, media_type="application/xml")


def _register_member_routes(app: FastAPI, model: InMemoryModel | SQLiteModel,
                            authenticate: Callable) -> None:
    @app.post("/api/submit-member", dependencies=[Depends(authenticate)])
    async def submit_member(request: Request) -> Response:
        fields = parse_fields(await request.body(), "member")
        values = _required(fields, "ip", "locale", "platform")
        values["datetime"] = fields.get("datetime")
        return _xml("member", model.submit_member(**values))

    @app.get("/api/discard-member", dependencies=[Depends(authenticate)])
    def discard_member(identifier: int) -> Response:
        return _xml("member", model.discard_member(identifier))

    @app.post("/api/collect-member", dependencies=[Depends(authenticate)])
    async def collect_member(request: Request) -> Response:
        fields = parse_fields(await request.body(), "filter")
        return _xml("members", model.collect_member(fields))

    @app.post("/api/adjust-member", dependencies=[Depends(authenticate)])
    async def adjust_member(request: Request) -> Response:
        fields = parse_fields(await request.body(), "member")
        identifier = _required(fields, "identifier")["identifier"]
        del fields["identifier"]
        return _xml("member", model.adjust_member(identifier, fields))


def _register_submit_query_route(app: FastAPI,
                                 model: InMemoryModel | SQLiteModel,
                                 authenticate: Callable) -> None:
    @app.post("/api/submit-query", dependencies=[Depends(authenticate)])
    async def submit_query(request: Request) -> Response:
        fields = parse_fields(await request.body(), "query")
        values = _required(fields, "argument", "member", "description")
        try:
            base64.b64decode(values["argument"], validate=True)
        except (ValueError, base64.binascii.Error) as error:
            raise XmlError("argument должен содержать GIF в Base64") from error
        query = model.submit_query(**values, datetime=fields.get("datetime"))
        return _xml("query", query)


def _register_query_events_route(app: FastAPI,
                                 model: InMemoryModel | SQLiteModel,
                                 authenticate: Callable,
                                 poll_interval: float) -> None:
    @app.get("/api/query-events/{identifier}",
             dependencies=[Depends(authenticate)])
    async def query_events(identifier: int, request: Request) -> Response:
        model.get_query(identifier)

        async def events():
            previous = None
            while not await request.is_disconnected():
                responses = model.collect_response(identifier)
                query = model.get_query(identifier)
                status = (responses[-1].status if responses else
                          "running" if query.executing else "pending")
                if status != previous:
                    yield f"data: {status}\n\n"
                    previous = status
                if responses:
                    return
                await asyncio.sleep(poll_interval)

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache"})


def _register_query_routes(app: FastAPI, model: InMemoryModel | SQLiteModel,
                           authenticate: Callable) -> None:
    @app.get("/api/discard-query", dependencies=[Depends(authenticate)])
    def discard_query(identifier: int) -> Response:
        return _xml("query", model.discard_query(identifier))

    @app.post("/api/collect-query/{member}",
              dependencies=[Depends(authenticate)])
    async def collect_query(member: int, request: Request) -> Response:
        fields = parse_fields(await request.body(), "filter")
        return _xml("queries", model.collect_query(member, fields))

    @app.post("/api/adjust-query", dependencies=[Depends(authenticate)])
    async def adjust_query(request: Request) -> Response:
        fields = parse_fields(await request.body(), "query")
        identifier = _required(fields, "identifier")["identifier"]
        del fields["identifier"]
        return _xml("query", model.adjust_query(identifier, fields))


def _register_result_routes(app: FastAPI,
                            model: InMemoryModel | SQLiteModel,
                            authenticate: Callable) -> None:
    @app.post("/api/collect-response/{query}",
              dependencies=[Depends(authenticate)])
    async def collect_response(query: int, request: Request) -> Response:
        fields = parse_fields(await request.body(), "filter")
        return _xml("responses", model.collect_response(query, fields))

    @app.post("/api/collect-report", dependencies=[Depends(authenticate)])
    def collect_report() -> Response:
        return _xml("report", model.collect_report())


def create_app(settings: Settings | None = None,
               model: InMemoryModel | SQLiteModel | None = None) -> FastAPI:
    """Создать независимый экземпляр API для сервера или теста."""
    settings = settings or load_settings()
    owns_model = model is None
    model = model if model is not None else SQLiteModel(settings.database)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        if owns_model:
            model.close()

    app = FastAPI(title="GIF to WebM API", lifespan=lifespan)
    app.state.model = model
    authenticate = _make_authenticator(settings)
    _register_error_handlers(app)
    _register_member_routes(app, model, authenticate)
    _register_submit_query_route(app, model, authenticate)
    _register_query_routes(app, model, authenticate)
    _register_query_events_route(app, model, authenticate,
                                 settings.poll_interval)
    _register_result_routes(app, model, authenticate)
    return app


app = create_app()
