"""Loopback support for the explicit managed Gen II Admin entry point."""

import json
import os
import subprocess
import time
from contextlib import contextmanager
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from tests.api.test_saved_revision_history_api import _free_port
from tests.support.gen2_http import invoke, launch_loopback_python


class WireResponse:
    def __init__(self, response):
        self.status_code = response.status
        self.headers = response.headers
        self.text = response.read().decode("utf-8")

    def json(self):
        return json.loads(self.text)


class LoopbackClient:
    def __init__(self, base):
        self.base_url = base
        self.opener = build_opener(ProxyHandler({}))

    def request(self, method, path, *, headers=None, json_data=None):
        headers = dict(headers or {})
        data = None
        if json_data is not None:
            data = json.dumps(json_data).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(self.base_url + path, method=method, headers=headers, data=data)
        try:
            response = self.opener.open(request, timeout=120)
        except HTTPError as exc:
            with exc:
                return WireResponse(exc)
        with response:
            return WireResponse(response)

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, *, json_data):
        return self.request("POST", path, json_data=json_data)


@contextmanager
def serve_managed(root, *, web=False, port=None):
    port = port or _free_port()
    base = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    for flag in ("SQUASH_GEN1_DATABASE_URL", "SQUASH_GEN2_READ_V2", "G2_FAULT", "G2_CRASH"):
        env.pop(flag, None)
    args = () if web else ("--api-only",)
    process = launch_loopback_python(invoke("serve-managed", root, "--port", port, *args), env=env)
    try:
        until = time.monotonic() + 40
        client = LoopbackClient(base)
        while time.monotonic() < until and process.poll() is None:
            try:
                health = client.get("/health")
            except URLError:
                time.sleep(0.1)
            else:
                if health.status_code == 200 and health.json()["engine"] == "gen2-managed":
                    break
                raise AssertionError(f"Wrong managed process: {health.status_code}")
        else:
            raise RuntimeError(f"Managed Admin failed to start (exit {process.poll()})")
        yield client, base, process
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def call(client, method, path, status, *, data=None, snapshot=None):
    headers = {"Accept": "application/json"}
    if data is not None:
        headers.update({"Origin": str(client.base_url).rstrip("/"),
                        "X-Squash-Gen2-Intent": "managed-v1"})
    if snapshot is not None:
        headers["X-Gen2-Managed-Snapshot"] = snapshot
    result = client.request(method, path, headers=headers, json_data=data)
    assert result.status_code == status, (method, path, result.status_code, result.text[:900])
    return result


def played_evidence(client, url, view, edition):
    """A finished tournament from the overview, or opened on demand when the server only lists it."""
    if edition in view["edition_evidence"]:
        return view["edition_evidence"][edition]
    assert "deferred_history" in view
    part = call(client, "GET", f"{url}/closed-history?edition_id={edition}", 200).json()
    for key in ("saved_head_revision_id", "draft_version", "checkpoint_fingerprint", "tour_fingerprint"):
        assert part[key] == view[key], key
    assert [row["edition_id"] for row in part["editions"]] == [edition]
    assert set(part["edition_evidence"]) == {edition}
    return part["edition_evidence"][edition]


def create(client, name, profile, command):
    initial = {"display_name": name, "profile_id": profile}
    reviewed = call(client, "POST", "/admin/gen2/runs/preview", 200, data=initial).json()
    committed = {**reviewed, "command_id": command}
    run = call(client, "POST", "/admin/gen2/runs/confirm", 201, data=committed).json()
    assert run == call(client, "POST", "/admin/gen2/runs/confirm", 201, data=committed).json()
    return run


def route(run, suffix):
    return f"/admin/gen2/runs/{run['run_id']}/branches/{run['branch_id']}/{suffix}"
