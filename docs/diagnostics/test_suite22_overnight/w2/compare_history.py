"""Diagnostic equivalence run only. Real HTTP, replace only the random UUID source."""
import json
import resource
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import UUID

import pytest

from beta_engine.api import deps
from tests.api import test_saved_revision_history_api as history

# Reverse the ordinary module order and width order. Exercise cache hits on the other route.
NODES = [f"tests/api/test_calendar_followup_{module}_flow.py::{case}[{width}]"
         for module, case in (
             ("scored_knockout", "test_scored_later_knockout_authentic_points_save_and_recovery"),
             ("eight_knockout", "test_real_eight_knockout_save_replay_week_and_restore"),
         ) for width in (80, 52)]
REQUEST = history._request


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def timeless(value):
    # Retain presence and nulls. Ignore only the clock value, as in test_saved_v2_http.
    if isinstance(value, dict):
        output = {k: timeless(v) for k, v in value.items()}
        if output.get("created_at") is not None:
            datetime.fromisoformat(output["created_at"])
            output["created_at"] = "<insertion time>"
        return output
    if isinstance(value, list):
        return [timeless(v) for v in value]
    return value


class Trace:
    def __init__(self):
        self.prefix_counts = {}
        self.starts = {}
        self.boundaries = {}
        self.cases = {}
        self.details = {}
        self.phases = {}
        self.timings = {}

    def pytest_runtest_setup(self, item):
        self.width = item.callspec.params["width"]
        self.node = item.nodeid
        self.events = []
        self.timings[self.node] = []
        self.started = False
        self.server = 0
        self.w2_save_server = None
        self.views = []
        # The second consumer inherits the IDs already present in the shared W2.
        shared = "saved_followup_week_two" in item.fixturenames
        self.counter = self.prefix_counts.get(self.width, 0) if shared else 0
        self.starts[item.nodeid] = self.counter

    def next_id(self):
        self.counter += 1
        # Match the same W2 for both modules at each width, then give
        # independent continuation and Restore commands distinct IDs.
        key = self.node if self.started else f"W2-{self.width}"
        value = sha256(f"case/{key}/{self.counter}".encode()).digest()[:16]
        return UUID(bytes=value, version=4)

    def pytest_runtest_logreport(self, report):
        self.phases.setdefault(report.nodeid, []).append(
            [report.when, report.outcome, report.duration]
        )

    def timed_request(self, method, url, *args, **kwargs):
        # The server runs on a thread of this process. Measure both sides,
        # including transport and decoding, before diagnostic hashing.
        begin = time.perf_counter()
        cpu = time.process_time()
        status, response = REQUEST(method, url, *args, **kwargs)
        duration = time.perf_counter() - begin
        used = time.process_time() - cpu
        self.timings[self.node].append([
            "followup" if self.started else "setup",
            method, urlsplit(url).path, status, round(duration, 6), round(used, 6),
        ])
        return status, response

    def request(self, method, url, *args, **kwargs):
        endpoint = urlsplit(url)
        if not self.started and method == "POST" and "/knockouts/simulate" in endpoint.path:
            self.started = True
            assert self.counter > 0
            assert self.counter == self.prefix_counts.setdefault(self.width, self.counter)
            assert self.server > 0 and len(set(self.views)) == 1
            self.boundaries[self.node] = {
                "W2_save_server_in_this_case": self.w2_save_server,
                "server_at_first_post": self.server,
                "warm_post": self.w2_save_server == self.server,
                "W2_inspections": len(self.views),
            }
        status, response = self.timed_request(method, url, *args, **kwargs)
        if not self.started:
            if endpoint.path == "/health" and status == 200:
                self.server += 1
            elif endpoint.path.endswith("/calendar-continuation/save") and status == 201:
                self.w2_save_server = self.server
            elif (endpoint.path.endswith("/calendar-continuation") and status == 200
                  and response["sporting_week"]["week"] == 2 and response["saved"]):
                self.views.append(digest(response))
        if self.started:
            self.events.append([method, endpoint.path, endpoint.query, digest([args, kwargs]),
                                status, digest(timeless(response))])
        return status, response

    def pytest_runtest_teardown(self, item):
        if not self.started:
            return
        path, = item.funcargs["tmp_path"].glob("*.db")
        uri = path.resolve(strict=True).as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            cursor = db.execute("SELECT * FROM branch_saved_revisions ORDER BY run_id, branch_id, sequence")
            names = [col[0] for col in cursor.description]
            assert "created_at" in names and "payload_json" in names
            rows = [timeless(dict(zip(names, row, strict=True))) for row in cursor]
        assert [row["sequence"] for row in rows] == list(range(1, 10))
        assert [row["kind"] for row in rows] == [
            "initial_run_creation", "run_package_state", "initial_world", "calendar_standalone_match",
            "calendar_sporting_checkpoint", "calendar_sporting_checkpoint", "calendar_sporting_checkpoint",
            "branch_restore", "branch_restore",
        ]
        statuses = [event[4] for event in self.events]
        assert {422, 409, 200, 201} <= set(statuses)
        assert statuses[:2] == [422, 409]
        self.details[item.nodeid] = self.events
        self.cases[item.nodeid] = {
            "prefix_uuids": self.prefix_counts[self.width], "final_uuid": self.counter,
            "W2_inspection_sha256": self.views[-1],
            "http_operations": len(self.events), "http_sha256": digest(self.events),
            "http_statuses": statuses,
            "revisions": len(rows), "saved_rows_sha256": digest(rows),
            "payload_sha256": [sha256(row["payload_json"].encode()).hexdigest() for row in rows],
            "revision_ids_sha256": [digest(row["revision_id"]) for row in rows],
        }


if __name__ == "__main__":
    output = Path(sys.argv[1]).absolute()
    output.mkdir()
    trace = Trace()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    pins = json.loads(Path(__file__).with_name("contracts.json").read_text())["pins"]
    assert commit in (pins["control"], pins["final"])
    assert not subprocess.check_output(["git", "status", "--porcelain"])
    start = time.perf_counter()
    with patch.object(deps, "uuid4", trace.next_id), patch.object(history, "_request", trace.request):
        result = pytest.main(["-vv", "-s", "--durations=0", *NODES], plugins=[trace])
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report = {
        "commit": commit, "exit_code": int(result), "starting_uuid_offsets": trace.starts,
        "probe_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "server_boundaries": trace.boundaries, "phases": trace.phases,
        "cases": trace.cases, "wall_after_import_s": time.perf_counter() - start,
        "total_user_s": usage.ru_utime, "total_sys_s": usage.ru_stime,
        "maxrss_kib": usage.ru_maxrss, "inblock": usage.ru_inblock, "oublock": usage.ru_oublock,
    }
    (output / "timings.json").write_text(json.dumps(trace.timings, indent=2) + "\n")
    (output / "details.json").write_text(json.dumps(trace.details, indent=2) + "\n")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    assert result == 0 and list(trace.cases) == NODES
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == commit
    assert not subprocess.check_output(["git", "status", "--porcelain"])
    for node in NODES:
        assert [p[:2] for p in trace.phases[node]] == [
            [name, "passed"] for name in ("setup", "call", "teardown")
        ]
        assert trace.boundaries[node]["warm_post"] == (commit == pins["control"])
    for first, second in zip(NODES[:2], NODES[2:], strict=True):
        one, two = trace.cases[first], trace.cases[second]
        assert one["payload_sha256"][:5] == two["payload_sha256"][:5]
        assert one["revision_ids_sha256"][:5] == two["revision_ids_sha256"][:5]
        assert set(one["revision_ids_sha256"][5:]).isdisjoint(two["revision_ids_sha256"][5:])
    if len(sys.argv) > 2:
        reference = json.loads(Path(sys.argv[2]).read_text())
        assert reference["exit_code"] == 0 and reference["commit"] == pins["control"]
        assert reference["cases"] == trace.cases
