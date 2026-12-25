"""Launcher boundary tests; the frozen Windows acceptance is a separate gate."""
from __future__ import annotations

import contextlib
import functools
import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
import threading
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from tools.desktop import acceptance_http

REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "desktop_launcher", Path(__file__).parents[1] / "desktop/launcher.py")
launcher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(launcher)
ACCEPTANCE_SPEC = importlib.util.spec_from_file_location(
    "desktop_acceptance", Path(__file__).parents[1] / "desktop/acceptance.py")
acceptance = importlib.util.module_from_spec(ACCEPTANCE_SPEC)
ACCEPTANCE_SPEC.loader.exec_module(acceptance)


@pytest.fixture
def bundle(tmp_path):
    root = tmp_path / "program"
    (root / "config").mkdir(parents=True)
    (root / "config/seed.txt").write_text("original", encoding="utf-8")
    (root / "web/dist/assets").mkdir(parents=True)
    (root / "web/dist/index.html").write_text("<html>compiled UI</html>", encoding="utf-8")
    (root / "web/dist/assets/main.js").write_text("console.log('app');", encoding="utf-8")
    build = {"format": "squash-desktop-preview.v1", "source_commit": "a" * 40}
    (root / "build-info.json").write_text(json.dumps(build), encoding="utf-8")
    return root, build


def test_same_build_restart_preserves_world_and_edited_packages(bundle, tmp_path):
    root, build = bundle
    data = tmp_path / "data"
    with launcher.DataLock(data):
        launcher.prepare_data(root, data, build)
    (data / "config/seed.txt").write_text("user edited", encoding="utf-8")
    (data / "beta_engine.db").write_bytes(b"saved world sentinel")
    with launcher.DataLock(data):
        launcher.prepare_data(root, data, build)
    assert (data / "config/seed.txt").read_text() == "user edited"
    assert (data / "beta_engine.db").read_bytes() == b"saved world sentinel"
    assert (root / "config/seed.txt").read_text() == "original"


def test_acceptance_environment_uses_canonical_windows_keys_and_removes_host_tools(monkeypatch):
    monkeypatch.setenv("SYSTEMROOT", "C:/Windows")
    monkeypatch.setenv("PATH", "C:/Python;C:/Git;C:/Node")
    monkeypatch.setenv("PYTHONPATH", "host modules")
    monkeypatch.setenv("PYTHONHOME", "host Python")
    child = acceptance.child_env()
    assert "System32" in child["PATH"]
    assert not any(tool in child["PATH"] for tool in ("Python", "Git", "Node"))
    assert "PYTHONPATH" not in child
    assert "PYTHONHOME" not in child


def test_foreign_build_and_unknown_data_fail_closed(bundle, tmp_path):
    root, build = bundle
    data = tmp_path / "data"
    with launcher.DataLock(data):
        launcher.prepare_data(root, data, build)
    before = (data / "preview-owner.json").read_bytes()
    with launcher.DataLock(data), pytest.raises(launcher.LaunchError, match="another build"):
        launcher.prepare_data(root, data, {**build, "source_commit": "b" * 40})
    assert (data / "preview-owner.json").read_bytes() == before
    unknown = tmp_path / "existing"
    unknown.mkdir()
    (unknown / "beta_engine.db").write_bytes(b"do not overwrite")
    with launcher.DataLock(unknown), pytest.raises(launcher.LaunchError, match="Unrecognized"):
        launcher.prepare_data(root, unknown, build)
    assert (unknown / "beta_engine.db").read_bytes() == b"do not overwrite"
    assert not (unknown / "config").exists()


def test_interrupted_seed_copy_never_publishes_identity(bundle, tmp_path, monkeypatch):
    root, build = bundle
    data = tmp_path / "data"

    def disk_full(source, target):
        target.mkdir()
        (target / "partial").write_bytes(b"partial")
        raise OSError("disk full")

    monkeypatch.setattr(launcher.shutil, "copytree", disk_full)
    with launcher.DataLock(data), pytest.raises(OSError, match="disk full"):
        launcher.prepare_data(root, data, build)
    assert not (data / "preview-owner.json").exists()
    assert not (data / "config").exists()
    assert list(data.iterdir()) == [data / ".preview.lock"]


def test_os_lock_prevents_second_writer_and_can_be_reacquired(tmp_path):
    with (launcher.DataLock(tmp_path),
          pytest.raises(launcher.LaunchError, match="already in use"),
          launcher.DataLock(tmp_path)):
        pytest.fail("second writer acquired the lock")
    with launcher.DataLock(tmp_path):
        pass


@pytest.mark.parametrize("port", [5173, 8000])
def test_occupied_ports_reject_before_creating_data(bundle, tmp_path, port):
    root, _ = bundle
    with socket.socket() as foreign:
        foreign.bind(("127.0.0.1", port))
        foreign.listen(1)
        data = tmp_path / "untouched"
        with pytest.raises(launcher.LaunchError, match=f"Port {port}"):
            launcher.host(root, data, threading.Event(), open_browser=False)
        assert not data.exists()
        assert foreign.getsockname()[1] == port


@pytest.mark.parametrize("source", ["pipe", pytest.param("console", marks=pytest.mark.skipif(
    os.name != "nt", reason="A separate Windows console"))])
def test_helper_process_starts_while_the_launcher_waits_for_enter(source):
    # The engine reads long histories in helper processes. None of them may touch
    # the input that the launcher is reading, or Windows holds its start.
    program = """if True:
        import multiprocessing, os, sys, threading, time
        from concurrent.futures import ProcessPoolExecutor
        from tools.desktop import launcher
        if sys.argv[1] == "console":
            os.dup2(os.open("CONIN$", os.O_RDWR), 0)
            sys.stdin = open("CONIN$")
        stop = threading.Event()
        launcher.stop_on_enter(stop)
        time.sleep(1)
        with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn")) as pool:
            print("helper", pool.submit(os.getpid).result(), flush=True)
        print("stopped", stop.wait(30), flush=True)
    """
    console = subprocess.CREATE_NEW_CONSOLE if source == "console" else 0
    with subprocess.Popen([sys.executable, "-u", "-c", program, source], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True, creationflags=console) as process:
        watchdog = threading.Timer(60, process.kill)
        watchdog.start()
        try:
            assert process.stdout.readline().startswith("helper "), "The helper process did not start"
            if source == "console":
                return  # nobody can press ENTER there
            process.stdin.write("\n")
            process.stdin.flush()
            assert process.stdout.readline() == "stopped True\n"
        finally:
            watchdog.cancel()
            process.kill()


@pytest.mark.parametrize("ending, code, shown", [
    ("return 3", 3, ["thread ended", "handler ran"]),
    ("raise SystemExit(4)", 4, ["thread ended", "handler ran", "career freed"]),
])
def test_a_finished_launcher_ends_without_freeing_the_career(ending, code, shown):
    """Threads, exit handlers and logs still finish. Only the memory is left to the system."""
    program = f"""
import atexit, runpy, sys, threading, time

class Career:
    def __del__(self):
        print("career freed", flush=True)

def work():
    time.sleep(0.3)
    print("thread ended")

def main():
    global career
    career = Career()
    atexit.register(print, "handler ran")
    threading.Thread(target=work).start()
    {ending}

run = runpy.run_path(sys.argv[1])["run"]
run.__globals__["main"] = main
run()
"""
    done = subprocess.run([sys.executable, "-c", program, str(REPO / "tools/desktop/launcher.py")],
                          capture_output=True, text=True, timeout=60, check=False)
    assert (done.returncode, done.stdout.split("\n")[:-1]) == (code, shown), done.stderr


def test_frontend_queues_all_connections_of_a_page():
    with launcher.FrontendServer(("127.0.0.1", 0), launcher.FrontendHandler) as server, contextlib.ExitStack() as opened:
        # Nothing accepts yet, as when the server is busy for a moment.
        for _ in range(40):
            opened.enter_context(socket.create_connection(server.server_address, timeout=3))


def test_frontend_deep_links_assets_and_private_file_boundaries(bundle, tmp_path, monkeypatch):
    root, _ = bundle
    (root / "web/secret.txt").write_text("PRIVATE SENTINEL", encoding="utf-8")
    server = launcher.FrontendServer(("127.0.0.1", 0), functools.partial(
        launcher.FrontendHandler, files=launcher.compiled_files(root / "web/dist")))
    worker = threading.Thread(target=server.serve_forever)
    worker.start()

    def no_request_paths(*args, **kwargs):
        pytest.fail("An HTTP request must never construct or resolve a filesystem path")

    monkeypatch.setattr(launcher, "Path", no_request_paths)
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        for route in ("/", "/admin", "/admin/runs/test?tab=calendar", "/viewer/run"):
            with urlopen(base + route) as response:
                assert b"compiled UI" in response.read()
                assert response.headers["Cache-Control"] == "no-store"
        with urlopen(base + "/assets/main.js") as response:
            assert "javascript" in response.headers["Content-Type"]
            assert b"console.log" in response.read()
        for route in ("/assets/", "/config/seed.txt", "/beta_engine.db",
                      "/../secret.txt", "/%2e%2e/secret.txt", "/admin/../../secret.txt",
                      "/%5c..%5csecret.txt", "/%5c%5cremote-host%5cshare%5csecret",
                      "/assets/missing.js"):
            with pytest.raises(HTTPError) as error:
                urlopen(base + route)
            assert error.value.code == 404
    finally:
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


def test_build_identity_requires_complete_package(bundle, monkeypatch):
    root, build = bundle
    assert launcher.read_build(root) == build
    monkeypatch.setenv("LOCALAPPDATA", str(root / "appdata"))
    first = launcher.default_data_dir(build)
    assert first != launcher.default_data_dir({**build, "source_commit": "b" * 40})
    (root / "web/dist/index.html").unlink()
    with pytest.raises(launcher.LaunchError, match="Incomplete"):
        launcher.read_build(root)


def test_shutdown_retains_data_lock_until_late_worker_has_stopped(bundle, tmp_path, monkeypatch):
    import asyncio

    import uvicorn

    import beta_engine.main

    root, _ = bundle
    data = tmp_path / "data"
    release = threading.Event()
    waiting = threading.Event()
    started = threading.Event()
    stop = threading.Event()
    worker = threading.Thread(target=release.wait)
    worker.start()
    app = SimpleNamespace(state=SimpleNamespace(
        full_simulation_worker=SimpleNamespace(thread=worker)))
    monkeypatch.setattr(beta_engine.main, "create_app", lambda **kwargs: app)
    monkeypatch.setattr(launcher.logging, "basicConfig", lambda **kwargs: None)

    class FakeServer:
        def __init__(self, config):
            self.started = False
            self.should_exit = False

        def run(self, sockets):
            self.started = True
            started.set()
            while not self.should_exit:
                stop.wait(0.01)

        async def serve(self, sockets):
            assert isinstance(asyncio.get_running_loop(), asyncio.SelectorEventLoop)
            self.run(sockets)

    original_wait = launcher.wait_for_thread

    def observe_wait(thread, label):
        if label == "simulation worker":
            waiting.set()
        original_wait(thread, label)

    monkeypatch.setattr(uvicorn, "Server", FakeServer)
    monkeypatch.setattr(launcher, "wait_for_thread", observe_wait)
    failures = []

    def run():
        try:
            launcher.host(root, data, stop, open_browser=False)
        except Exception as exc:  # noqa: BLE001 - report the test thread's failure on the main thread
            failures.append(exc)

    host_thread = threading.Thread(target=run)
    host_thread.start()
    try:
        assert started.wait(10)
        stop.set()
        assert waiting.wait(10)
        with pytest.raises(launcher.LaunchError, match="already in use"), launcher.DataLock(data):
            pytest.fail("data lock released before worker stopped")
    finally:
        stop.set()
        release.set()
        host_thread.join(10)
        worker.join(10)
    assert not host_thread.is_alive()
    assert not failures
    with launcher.DataLock(data):
        pass


@pytest.fixture
def no_acceptance_connection(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("An invalid request reached the transport")

    monkeypatch.setattr(acceptance_http, "HTTPConnection", forbidden)


@pytest.mark.parametrize("value", [
    "", ".", "..", "first/second", r"first\second", "id?key=value", "id#suffix",
    "%2E", "%252F", "a" * 129, "id\n", None,
])
def test_bad_identity_stops_before_any_http_connection(value, no_acceptance_connection):
    with pytest.raises(ValueError, match="segment"):
        acceptance.get_json("run-containers", "run-1", "branches", value)
    with pytest.raises(ValueError, match="segment"):
        acceptance_http.write_json("POST", "run-containers", value, "branches", body={})


def test_portable_created_run_url_is_local_and_names_one_run():
    prefix = "http://127.0.0.1:5173/admin/runs/"
    assert acceptance.created_run_id(prefix + "run_1-A?branch=t") == "run_1-A"
    for url in (
        prefix + "first/second",
        prefix + "%2F",
        prefix.replace("5173", "8000") + "id",
        prefix.replace("/runs/", "/other/") + "id",
    ):
        with pytest.raises(ValueError):
            acceptance.created_run_id(url)


def test_acceptance_rejects_missing_route_and_unsupported_write(no_acceptance_connection):
    with pytest.raises(ValueError, match="path"):
        acceptance_http.read_json()
    with pytest.raises(ValueError, match="write"):
        acceptance_http.write_json("GET", "run-containers", body={})


@pytest.fixture
def acceptance_loopback(monkeypatch):
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            seen.append((self.command, self.path, json.loads(raw) if raw else None))
            if self.path == "/redirect":
                self.send_response(302)
                self.send_header("Location", "/other")
            else:
                self.send_response(404 if self.path == "/missing" else 200)
            self.end_headers()
            self.wfile.write(b'{"received":true}')

        do_POST = do_PUT = do_GET

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        calls = []

        def local(host, port, *, timeout):
            assert host == "127.0.0.1"
            calls.append((port, timeout))
            return HTTPConnection(host, server.server_port, timeout=timeout)

        monkeypatch.setattr(acceptance_http, "HTTPConnection", local)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        try:
            yield seen, calls
        finally:
            server.shutdown()
            thread.join(5)
            assert not thread.is_alive()


def test_loopback_api_preserves_methods_query_and_timeouts(acceptance_loopback):
    seen, calls = acceptance_loopback
    data = {"received": True}
    body = {"display_name": "A / B"}
    for method in ("POST", "PUT"):
        assert acceptance_http.write_json(method, "run-containers", "run-1", body=body) == (200, data)
    assert acceptance.get_json("run-branches", query={"run_id": "id&branch=one"}, timeout=180) == data
    assert acceptance.frontend_ready()
    assert seen == [
        ("POST", "/run-containers/run-1", body),
        ("PUT", "/run-containers/run-1", body),
        ("GET", "/run-branches?run_id=id%26branch%3Done", None),
        ("GET", "/admin", None),
    ]
    assert calls == [(8000, 60), (8000, 60), (8000, 180), (5173, 2)]


def test_loopback_json_errors_are_visible_and_redirects_never_followed(acceptance_loopback):
    seen, calls = acceptance_loopback
    assert acceptance_http.read_json("missing") == (404, {"received": True})
    with pytest.raises(ConnectionError, match="404"):
        acceptance.get_json("missing")
    with pytest.raises(ValueError, match="redirect"):
        acceptance.get_json("redirect")
    assert [path for _, path, _ in seen] == ["/missing", "/missing", "/redirect"]
    assert calls == [(8000, 60), (8000, 30), (8000, 30)]


@pytest.mark.parametrize("gen2", [False, True])
def test_gen2_careers_never_share_the_ordinary_data_folder(bundle, monkeypatch, gen2):
    _, build = bundle
    monkeypatch.setenv("LOCALAPPDATA", "base")
    folder = launcher.default_data_dir(build, gen2=gen2)
    assert folder.parts[-2:] == ("PreviewGen2" if gen2 else "Preview", build["source_commit"])


def test_gen2_host_rejects_an_occupied_port_before_creating_data(bundle, tmp_path):
    root, _ = bundle
    with socket.socket() as foreign:
        if os.name != "nt":
            foreign.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # Closed connections may linger.
        foreign.bind(("127.0.0.1", 8000))
        foreign.listen(1)
        with pytest.raises(launcher.LaunchError, match="Port 8000"):
            launcher.host_gen2(root, tmp_path / "untouched", threading.Event(), open_browser=False)
        assert not (tmp_path / "untouched").exists()


def test_gen2_host_serves_the_fax_season_and_page_on_one_port(bundle, tmp_path):
    """The real managed Admin in its own process: the runtime format is chosen once per process."""
    root, _ = bundle
    data = tmp_path / "gen2 data"
    code = (
        "import pathlib, sys, threading, urllib.request, json\n"
        "from tools.desktop import launcher\n"
        "stop, seen = threading.Event(), {}\n"
        "def look():\n"
        "    try:\n"
        "        for name in ('admin/gen2/capabilities', 'admin/runs/new'):\n"
        "            for _ in range(600):\n"
        "                try:\n"
        "                    seen[name] = urllib.request.urlopen('http://127.0.0.1:8000/' + name).read().decode()\n"
        "                    break\n"
        "                except OSError:\n"
        "                    stop.wait(0.1)\n"
        "    finally:\n"
        "        stop.set()\n"
        "threading.Thread(target=look).start()\n"
        "launcher.host_gen2(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), stop, open_browser=False)\n"
        "print(json.dumps(seen))\n"
    )
    result = subprocess.run([sys.executable, "-c", code, str(root), str(data)], cwd=REPO, check=True,
                            capture_output=True, text=True, timeout=120,
                            env={**os.environ, "PYTHONPATH": os.pathsep.join([str(REPO / "src"), str(REPO)])})
    assert re.search("^Gen II: (native module in use|Python only)", result.stdout, re.MULTILINE), result.stdout
    seen = json.loads(result.stdout.splitlines()[-1])
    assert "compiled UI" in seen["admin/runs/new"]
    fax = json.loads(seen["admin/gen2/capabilities"])["profiles"][-1]
    assert (fax["id"], len(fax["edition_portfolio"])) == ("fax-reference-v03-season-v1", 76)
    assert (data / "gen2-careers/catalogue.sqlite").is_file()
    assert not (data / "beta_engine.db").exists()
    with pytest.raises(launcher.LaunchError, match="copy the whole folder"):
        launcher.offline_backup(root, data, tmp_path / "gen2.zip")
    assert not (tmp_path / "gen2.zip").exists()


@pytest.mark.parametrize("option, environment, chosen", [
    (None, None, "fast"),
    (None, "", "fast"),
    (None, "off", "off"),
    (None, "fast-verify", "fast-verify"),
    ("off", None, "off"),
    ("off", "fast", "off"),
    ("fast", "off", "fast"),
])
def test_gen2_careers_start_fast_unless_another_profile_is_chosen(
        bundle, monkeypatch, tmp_path, option, environment, chosen):
    environ, seen = _started_with(bundle, monkeypatch, environment)
    assert launcher.main(["--gen2", "--data-dir", str(tmp_path / "data"),
                          *(["--profile", option] if option else [])]) == 0
    assert seen == [("host_gen2", chosen)]
    # One switch named by the user stays as it is, the engine lets it win over the profile.
    assert environ["SQUASH_GEN2_MATCH_WORKERS"] == "0"


@pytest.mark.parametrize("requested, fallback", [
    (None, None), ("off", "off"), ("fast", "fast"), ("fast-verify", "fast"),
])
def test_gen2_acceptance_without_module_preserves_supported_modes(requested, fallback):
    from tools.desktop.acceptance_gen2 import without_module_profile

    assert without_module_profile(requested) == fallback


def test_a_profile_belongs_to_gen2_careers_only(bundle, monkeypatch, tmp_path, capsys):
    environ, seen = _started_with(bundle, monkeypatch, None)
    data = ["--data-dir", str(tmp_path / "data")]
    assert launcher.main([*data, "--profile", "off"]) == 1
    assert "--profile requires --gen2" in capsys.readouterr().err
    assert launcher.main(data) == 0
    assert seen == [("host", None)] and "SQUASH_GEN2_PROFILE" not in environ


def _started_with(bundle, monkeypatch, profile):
    """Replace the environment and both hosts; return what they would have started with."""
    environ, seen = {"SQUASH_GEN2_MATCH_WORKERS": "0"}, []
    if profile is not None:
        environ["SQUASH_GEN2_PROFILE"] = profile
    monkeypatch.setattr(launcher.os, "environ", environ)
    monkeypatch.setattr(launcher, "resource_root", lambda: bundle[0])
    monkeypatch.setattr(launcher, "stop_on_enter", lambda stop: None)
    monkeypatch.setattr(launcher.signal, "signal", lambda *_: None)
    for name in ("host", "host_gen2"):
        monkeypatch.setattr(launcher, name, lambda *_, name=name, **__: seen.append(
            (name, environ.get("SQUASH_GEN2_PROFILE"))))
    return environ, seen


def test_a_wrong_gen2_setting_stops_the_start_with_an_explanation(bundle, tmp_path):
    root, _ = bundle
    code = ("import pathlib, sys, threading\n"
            "from tools.desktop import launcher\n"
            "try:\n"
            "    launcher.host_gen2(*map(pathlib.Path, sys.argv[1:]), threading.Event(), open_browser=False)\n"
            "except launcher.LaunchError as error:\n"
            "    print(error)\n")
    result = subprocess.run([sys.executable, "-c", code, str(root), str(tmp_path / "data")], cwd=REPO, check=True,
                            capture_output=True, text=True, timeout=120,
                            env={**os.environ, "SQUASH_GEN2_PROFILE": "quick",
                                 "PYTHONPATH": os.pathsep.join([str(REPO / "src"), str(REPO)])})
    assert "Wrong Gen II settings: SQUASH_GEN2_PROFILE must be one of" in result.stdout
    assert "start with --profile off" in result.stdout
