"""One client protocol over the production Calendar Tour handlers of each generation.

Both generations publish the same five routes. ``direct`` calls the handler
functions in process, so it times the engine without a network or JSON
response. ``http`` sends the same requests to the same handlers via uvicorn.

The only replaced function is the source of new Saved revision *names*. Saved
heads are part of the checkpoint fingerprint, which seeds weekly development,
so versions with random names would not play the same sporting season.
"""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import json
import socket
import threading
import time
import types
from uuid import uuid4

from .workload import BRANCH, RUN

PREFIX = f"/admin/runs/{RUN}/branches/{BRANCH}/calendar-tour"
SAVED_PREFIX = "gen2-saved-"  # the Gen II route fixes this prefix; Gen I accepts any name


class SavedNames:
    """The same 1, 2, 3... Saved revision names for every version."""

    def __init__(self, used: int = 0):
        self.used = used

    def next_hex(self) -> str:
        self.used += 1
        return f"{self.used:032x}"

    def install_gen1(self):
        from beta_engine.api import deps

        def product_id(kind):
            return SAVED_PREFIX + self.next_hex() if kind == "saved-revision" else f"{kind}-{uuid4().hex}"
        deps._new_product_entity_id = product_id

    def install_gen2(self):
        from beta_engine.api import gen2_admin

        gen2_admin.uuid4 = lambda: types.SimpleNamespace(hex=self.next_hex())


class Rejected(RuntimeError):
    """An engine refused a reviewed command of the common workload."""


def _gen1_app(database):
    from beta_engine.main import create_app
    return create_app(database_url=f"sqlite:///{database.as_posix()}")


def _gen2_app(database):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime
    configure_internal_runtime()
    from beta_engine.api.gen2_admin import create_gen2_admin_app
    return create_gen2_admin_app(str(database), RUN, BRANCH)


def build_app(generation, database, names: SavedNames):
    if generation == "gen1":
        names.install_gen1()
        return _gen1_app(database)
    if generation == "gen2":
        names.install_gen2()
        return _gen2_app(database)
    raise ValueError(f"Unknown generation {generation}")


def _bare_request(suffix):
    from starlette.requests import Request
    return Request({"type": "http", "method": "POST", "path": PREFIX + suffix, "query_string": b"", "headers": []})


class DirectClient:
    """Call the route handlers without HTTP, inside the application lifespan."""

    def __init__(self, generation, database, names):
        self.app = build_app(generation, database, names)
        self.generation = generation
        self.loop = asyncio.new_event_loop()
        self.encoded = set()  # operations whose handler already returns response bytes

    def open(self):
        self._lifespan = self.app.router.lifespan_context(self.app)
        self.loop.run_until_complete(self._lifespan.__aenter__())
        from beta_engine.api.routers.admin_calendar_tour import TourSaveRequest
        from beta_engine.application.calendar_tour_service import CalendarTourCommand, CalendarTourCommit
        self._command, self._commit, self._save = CalendarTourCommand, CalendarTourCommit, TourSaveRequest
        if self.generation == "gen1":
            from beta_engine.api.deps import get_run_working_draft_service
            from beta_engine.api.routers import admin_calendar_tour as routes
            runtime = self.app.state.runtime
            drafts = get_run_working_draft_service(types.SimpleNamespace(app=self.app))
            self._routes = {
                "inspect": lambda: routes.inspect(RUN, BRANCH, runtime),
                "preview": lambda body: routes.preview(RUN, BRANCH, body, runtime),
                "execute": lambda body: routes.execute(RUN, BRANCH, body, runtime, False),
                "save": lambda body: routes.save(RUN, BRANCH, body, drafts),
            }
        else:
            found = {(method, route.path): route.endpoint for route in self.app.routes
                     for method in getattr(route, "methods", None) or ()}
            run = self.loop.run_until_complete

            def post(suffix, *extra):
                endpoint = found["POST", PREFIX + suffix]
                # Later versions also read optional headers; this client sends none.
                first = [_bare_request(suffix)] if "request" in inspect.signature(endpoint).parameters else []
                return lambda body: run(endpoint(*first, body, *extra))
            self._routes = {"inspect": lambda: run(found["GET", PREFIX]()), "preview": post("/preview"),
                            "execute": post("/execute", False), "save": post("/save")}

    def prepare(self, operation, body):
        """Validate the request model before the timer; HTTP does it in the server."""
        model = {"preview": self._command, "execute": self._commit, "save": self._save}[operation]
        return model.model_validate(body)

    def call(self, operation, body=None):
        from fastapi import HTTPException
        try:
            return self._routes[operation](*(() if body is None else (body,)))
        except HTTPException as exc:
            raise Rejected(f"{operation}: {exc.status_code} {exc.detail}") from exc

    def decoded(self, operation, value):
        """Read a ready-made response after the timer stopped; its encoding stays engine time."""
        if isinstance(getattr(value, "body", None), bytes):
            self.encoded.add(operation)
            return json.loads(value.body)
        return value

    def close(self):
        self.loop.run_until_complete(self._lifespan.__aexit__(None, None, None))
        self.loop.close()


class HttpClient:
    """The same handlers behind uvicorn on loopback, one connection per request."""

    PATHS = {"inspect": ("GET", ""), "preview": ("POST", "/preview"),
             "execute": ("POST", "/execute"), "save": ("POST", "/save")}

    def __init__(self, generation, database, names):
        self.app = build_app(generation, database, names)
        self.encoded = set()

    def open(self):
        import uvicorn
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.base = f"http://127.0.0.1:{port}"
        self.server = uvicorn.Server(uvicorn.Config(self.app, host="127.0.0.1", port=port, log_level="error"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        deadline = time.monotonic() + 600
        while not self.server.started:
            if not self.thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("The benchmark server did not start")
            time.sleep(0.01)

    def prepare(self, _operation, body):
        return json.dumps(body).encode()

    def call(self, operation, body=None):
        from urllib import error, request
        method, suffix = self.PATHS[operation]
        message = request.Request(self.base + PREFIX + suffix, data=body, method=method,
                                  headers={"content-type": "application/json"})
        try:
            with request.urlopen(message, timeout=1800) as response:
                return json.loads(response.read())
        except error.HTTPError as exc:
            raise Rejected(f"{operation}: {exc.code} {exc.read().decode()[:2000]}") from exc

    def decoded(self, _operation, value):
        return value

    def close(self):
        self.server.should_exit = True
        self.thread.join(timeout=60)
        if self.thread.is_alive():
            raise RuntimeError("The benchmark server did not stop")


CLIENTS = {"direct": DirectClient, "http": HttpClient}


@contextlib.contextmanager
def opened(generation, transport, database, names):
    client = CLIENTS[transport](generation, database, names)
    client.open()
    try:
        yield client
    finally:
        client.close()
        runtime = getattr(client.app.state, "runtime", None)
        if runtime is not None:  # release Gen I's pooled SQLite handles on Windows
            runtime.repository._engine.dispose()
