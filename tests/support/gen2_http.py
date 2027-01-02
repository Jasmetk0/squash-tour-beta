"""Loopback HTTP and CLI support for the real internal Gen II server."""

import argparse
from contextlib import contextmanager
import json
import os
import subprocess
import sys
import time


def invoke(*args):
    return [sys.executable, "-m", "beta_engine.experiment_gen2.internal", *map(str, args)]


def launch_loopback_python(argv, *, env=None):
    """Make the Popen handle own the server, including Windows venvs."""
    if sys.platform == "win32" and sys._base_executable != sys.executable:
        # A Windows venv launcher spawns a second process. Start the real
        # interpreter with the same venv marker so terminate() targets Uvicorn.
        env = dict(os.environ if env is None else env, __PYVENV_LAUNCHER__=sys.executable)
        argv = [sys._base_executable, *argv[1:]]
    return subprocess.Popen(argv, env=env)


def run_cli(*args):
    return json.loads(
        subprocess.run(invoke(*args), check=True, stdout=subprocess.PIPE, text=True, timeout=120).stdout
    )


@contextmanager
def serve_process(database, *options, env=None, crash_at=None, startup_timeout=40):
    """Expose the owned test process for verified failpoint exit and restart."""
    from tests.api.test_saved_revision_history_api import _free_port, _request

    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    if crash_at is None:
        argv = invoke("serve", database, "--port", port, *options)
    else:
        argv = [sys.executable, "-m", __name__, str(database), str(port), crash_at, *map(str, options)]
    child = launch_loopback_python(argv, env=env)
    try:
        until = time.monotonic() + startup_timeout
        while time.monotonic() < until and child.poll() is None:
            try:
                status, body = _request("GET", base + "/health")
            except OSError:
                time.sleep(0.1)
            else:
                assert status == 200 and body["status"] == "ok"
                break
        else:
            raise RuntimeError(f"Internal engine failed to start (exit {child.poll()})")
        yield base, body, child
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


@contextmanager
def serve(database, *options):
    with serve_process(database, *options) as (base, health, _):
        yield base, health


def call(method, url, expected, body=None):
    from tests.api.test_saved_revision_history_api import _request

    status, result = _request(method, url, body)
    assert status == expected, (method, url, status, result)
    return result


def with_history(view, read):
    """The overview with the finished tournaments that the server only lists, each season opened as in the Admin.

    ``read(query)`` asks ``/closed-history`` of the same server. Without reading
    on demand the overview holds all of them itself and stays as it is.
    """
    if "deferred_history" not in view:
        return view
    evidence, contributions = {}, {}
    for season in view["deferred_history"]["seasons"]:
        part = read(f"season_index={season['season_index']}")
        for key in ("saved_head_revision_id", "draft_version", "checkpoint_fingerprint", "tour_fingerprint"):
            assert part[key] == view[key], key
        listed = [row["edition_id"] for row in season["editions"]]
        assert part["editions"] == season["editions"] and sorted(part["edition_evidence"]) == sorted(listed)
        assert not evidence.keys() & part["edition_evidence"].keys()
        evidence.update(part["edition_evidence"])
        for player, rows in part["contributions"].items():
            contributions.setdefault(player, []).extend(rows)
    assert not evidence.keys() & view["edition_evidence"].keys()
    for player, rows in view["contributions"].items():
        contributions.setdefault(player, []).extend(rows)
    return {**view, "edition_evidence": {**evidence, **view["edition_evidence"]}, "contributions": contributions}


def full_view(url, *, overview=None):
    """Resolve closed results against this exact overview, or fetch the current one."""
    if overview is None:
        overview = call("GET", url, 200)
    return with_history(overview, lambda query: call("GET", f"{url}/closed-history?{query}", 200))


def save_request(view):
    return {
        "expected_draft_version": view["draft_version"],
        "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
    }


def gen2_save(url, view):
    return call("POST", url + "/save", 201, save_request(view))["saved_revision"]["revision_id"]


def _crash_server():
    """Test child only; the ordinary Gen II entrypoint clears fault injection."""
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    parser = argparse.ArgumentParser(description=_crash_server.__doc__)
    parser.add_argument("database")
    parser.add_argument("port", type=int)
    parser.add_argument("phase", choices=("save_before_commit",))
    parser.add_argument("--run", required=True)
    parser.add_argument("--branch", required=True)
    args = parser.parse_args()
    configure_internal_runtime()

    import uvicorn

    from beta_engine.api.gen2_admin import create_gen2_admin_app

    app = create_gen2_admin_app(args.database, args.run, args.branch)
    os.environ["G2_CRASH"] = args.phase
    uvicorn.run(app, host="127.0.0.1", port=args.port, workers=1, proxy_headers=False)


if __name__ == "__main__":
    _crash_server()
