"""Internal Gen II handoff from an ordinary Gen I native Run, over real HTTP and SQLite."""

from contextlib import contextmanager
import hashlib
import subprocess
import sys
import time

import pytest

from tests.api.test_calendar_global_slots import copy_database, ready
from tests.api.test_calendar_tour_flow import command, execute, inspect
from tests.api.test_saved_revision_history_api import ApiServer, _free_port, _request

pytestmark = pytest.mark.smoke
TOUR = "/admin/runs/run/branches/branch/calendar-tour"


def invoke(*args):
    return [sys.executable, "-m", "beta_engine.experiment_gen2.internal", *map(str, args)]


@contextmanager
def serve(database, *options):
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    child = subprocess.Popen(invoke("serve", database, "--port", port, *options))
    try:
        until = time.monotonic() + 40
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
        yield base, body
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def call(method, url, expected, body=None):
    status, result = _request(method, url, body)
    assert status == expected, (method, url, status, result)
    return result


def gen2_save(url, view):
    return call("POST", url + "/save", 201, {
        "expected_draft_version": view["draft_version"],
        "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
    })["saved_revision"]["revision_id"]


def test_internal_gen2_migration_play_replay_and_gen1_fallback(tmp_path):
    source, gen2, reference = (tmp_path / name for name in ("source.sqlite", "gen2.sqlite", "reference.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as server:
        ready(server)
        before = inspect(server)
        assert before["saved"] and len(before["players"]) == 8
    original = hashlib.sha256(source.read_bytes()).hexdigest()
    copy_database(source, reference)

    with ApiServer(database_url=f"sqlite:///{reference}") as stock:
        expected, _ = execute(stock, command(inspect(stock), "next-slot", name="same-first-slot"))
        stock_view = inspect(stock)
        skipped = tmp_path / "dirty.sqlite"
        failed = subprocess.run(invoke("migrate", reference, skipped, "--run", "run", "--branch",
                                      "branch", "--saved-head", before["saved_head_revision_id"]),
                                text=True, capture_output=True, timeout=60)
        assert failed.returncode and "exact clean Saved" in failed.stderr and not skipped.exists()

    subprocess.run(invoke("migrate", source, gen2, "--run", "run", "--branch", "branch",
                          "--saved-head", before["saved_head_revision_id"]), check=True, timeout=120)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == original
    refused = subprocess.run(invoke("serve", source, "--run", "run", "--branch", "branch"),
                             text=True, capture_output=True, timeout=40)
    assert refused.returncode and "separately migrated" in refused.stderr
    assert hashlib.sha256(source.read_bytes()).hexdigest() == original

    with serve(gen2, "--run", "run", "--branch", "branch") as (base, health):
        assert health["engine"] == "gen2"
        url = base + TOUR
        current = call("GET", url, 200)
        assert current["saved"] and current["saved_head_revision_id"] == before["saved_head_revision_id"]
        assert current["checkpoint_fingerprint"] == before["checkpoint_fingerprint"]
        cmd = command(current, "next-slot", name="same-first-slot")
        preview = call("POST", url + "/preview", 200, cmd)
        request = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                   "explicit_confirmation": True}
        call("POST", url + "/execute", 409, dict(request, expected_preview_fingerprint="0" * 64))
        assert call("GET", url, 200) == current
        result = call("POST", url + "/execute", 201, request)
        assert result == expected and result["impact"]["selected_match_ids"]
        assert call("POST", url + "/execute", 201, request) == result
        live = call("GET", url, 200)
        assert not live["saved"] and live["checkpoint_fingerprint"] == stock_view["checkpoint_fingerprint"]
        with serve(gen2, "--run", "run", "--branch", "branch") as (competing, _):
            competing_url = competing + TOUR
            recovered = call("GET", competing_url, 200)
            assert recovered["checkpoint_fingerprint"] == live["checkpoint_fingerprint"]
            assert not recovered["saved"]
            second = command(recovered, "next-slot", name="concurrent-second-slot")
            preview = call("POST", competing_url + "/preview", 200, second)
            second_request = {
                "command": second,
                "expected_preview_fingerprint": preview["preview_fingerprint"],
                "explicit_confirmation": True,
            }
            second_result = call("POST", competing_url + "/execute", 201, second_request)
            assert second_result["impact"]["selected_match_ids"]
            latest = call("GET", competing_url, 200)

            status, rejection = _request("POST", url + "/save", {
                "expected_draft_version": live["draft_version"],
                "expected_calendar_tour_fingerprint": live["tour_fingerprint"],
            })
            assert status == 409, "A stale writer must not erase the competing journal"
            assert "journal changed" in str(rejection)
            assert call("GET", competing_url, 200) == latest
            new_head = gen2_save(competing_url, latest)

        call("GET", base + TOUR.replace("/branch/", "/foreign/"), 404)

    with serve(gen2, "--run", "run", "--branch", "branch") as (base, _):
        url = base + TOUR
        saved = call("GET", url, 200)
        assert saved["saved"] and saved["saved_head_revision_id"] == new_head
        assert saved["checkpoint_fingerprint"] == latest["checkpoint_fingerprint"]
        assert call("POST", url + "/execute", 201, request) == expected
        assert call("POST", url + "/execute", 201, second_request) == second_result

    with serve(source, "--engine", "gen1") as (base, _):
        reference_view = call("GET", base + TOUR, 200)
        assert reference_view == before
    assert hashlib.sha256(source.read_bytes()).hexdigest() == original

    audit = subprocess.run(invoke("audit", gen2, "--run", "run", "--branch", "branch"),
                           check=True, capture_output=True, text=True, timeout=120)
    assert '"steps": 2' in audit.stdout
