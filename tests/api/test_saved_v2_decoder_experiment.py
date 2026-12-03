"""Experiment #1981, hypothesis B: real HTTP Save A/B/B/A, no timing gate.

Same immutable prepared database, seed, original index algorithm and cache
preconditioning for each run. Each writer and restart is a fresh Python process.
Only the boundary decoder varies. No workflow changes or artificial Save path.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.infrastructure.db import saved_v2_store as st
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from scripts.process_measurement import machine, memory_kib
from tests.api.test_calendar_global_slots import copy_database, ready
from tests.api.test_calendar_tour_flow import command, execute, inspect, tour_url
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.api.test_saved_v2_http import _deterministic_ids, _history, _rows, _without_wall_clock
from tests.api.test_saved_v2_index_experiment import _reference_match


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def file_sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verified_state(server, path):
    repo = server.app.state.runtime.repository
    rows = _rows(server)
    assert all(repo.verify_branch_saved_revision_hash(revision_id=row[0]) for row in rows)
    view = inspect(server)
    assert view["saved"]
    # Physical envelopes and exact node bodies, excluding SQLite wall-clock
    # metadata. Compare actual content, not raw database page layout.
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        formats = db.execute(
            "SELECT run_id,storage_format FROM run_saved_storage_formats ORDER BY run_id"
        ).fetchall()
        assert formats == [("run", st.FORMAT)]
        envelopes = db.execute(
            "SELECT revision_id,payload_json FROM branch_saved_revisions ORDER BY revision_id"
        ).fetchall()
        nodes = db.execute(
            "SELECT run_id,digest,body FROM saved_revision_nodes ORDER BY run_id,digest"
        ).fetchall()
    assert nodes and all(st.sha256_hex(body) == digest for _, digest, body in nodes)
    assert all(text.startswith(st.ENVELOPE_PREFIX) for _, text in envelopes)
    return dict(view=_without_wall_clock(view), history=_history(server, "branch"),
                rows=rows, formats=formats, envelopes=envelopes, nodes=nodes)


def _reference_add(self, run_id, digest, text, start, end):
    if end - start < st.THRESHOLD:
        return
    key = (run_id, digest)
    with self._lock:
        if key in self._entries:
            self._entries.move_to_end(key)
            return
    prefix = text[start:start + st.INDEX_PREFIX]
    tail = text[end - st.INDEX_TAIL:end]
    sha = hashlib.sha256(text[start:end].encode("utf-8")).digest()
    with self._lock:
        self._entries[key] = (prefix, end - start, tail, sha)
        self._by_prefix.setdefault((run_id, prefix), {})[digest] = (end - start, tail, sha)
        while len(self._entries) > self._max:
            (old_run, old_digest), (old_prefix, *_rest) = self._entries.popitem(last=False)
            bucket = self._by_prefix.get((old_run, old_prefix))
            if bucket is not None:
                bucket.pop(old_digest, None)
                if not bucket:
                    del self._by_prefix[(old_run, old_prefix)]



def select_decoder(mode):
    # The unproven SHA-dedup direction is deliberately excluded from both arms.
    st.KnownValueIndex.match = _reference_match
    if mode == "plain":
        st._decoder = json.JSONDecoder()
    else:
        # Use the actual candidate decoder from the production module. Fail
        # rather than silently benchmark an implementation that is not present.
        assert st._decoder.object_hook is not None
        assert st._decoder.raw_decode('{"x":1}')[0] is None


def worker(mode, phase, path, output, hypothesis="decoder"):
    import beta_engine.api.deps as deps

    # Unique, deterministic ID range beyond IDs in the immutable prepared Run.
    counter = itertools.count(10**9)
    deps.uuid4 = lambda: SimpleNamespace(hex=f"{next(counter):032x}")
    if hypothesis == "decoder":
        # Hypothesis C is excluded from historical B reproduction.
        st.KnownValueIndex.add = _reference_add
        select_decoder(mode)
    else:
        assert hypothesis == "chunked"
        st.KnownValueIndex.match = _reference_match
        st._decoder = json.JSONDecoder()
        if mode == "plain":
            st.KnownValueIndex.add = _reference_add
    before_start = time.perf_counter()
    before = file_sha(path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        view = inspect(server)
        report = {"mode": mode, "phase": phase, "input_sha256": before,
                  "startup_inspect_wall_s": time.perf_counter() - before_start}
        if phase == "save":
            assert view["saved"]
            old_head = view["saved_head_revision_id"]
            wall, cpu = time.perf_counter(), time.process_time()
            execute(server, command(view, "next-match", name="decoder-experiment-match"))
            report["execute_wall_s"] = time.perf_counter() - wall
            report["execute_cpu_s"] = time.process_time() - cpu
            draft = inspect(server)
            assert not draft["saved"]
            save_input = {
                "expected_draft_version": draft["draft_version"],
                "expected_calendar_tour_fingerprint": draft["tour_fingerprint"],
            }
            report["before_save_memory"] = memory_kib()
            report["before_save_index_entries"] = len(st.KNOWN._entries)
            report["draft_identity"] = dict(
                head=old_head, version=draft["draft_version"],
                tour=draft["tour_fingerprint"], checkpoint=draft["checkpoint_fingerprint"],
            )
            wall, cpu = time.perf_counter(), time.process_time()
            status, receipt = _request("POST", tour_url(server) + "/save", save_input)
            report["save_wall_s"] = time.perf_counter() - wall
            report["save_cpu_s"] = time.process_time() - cpu
            report["after_save_memory"] = memory_kib()
            report["large_index_entries_after_save"] = sum(
                length > 1024 * 1024 for _, length, _, _ in st.KNOWN._entries.values()
            )
            assert status == 201, receipt
            assert receipt["saved_revision"]["revision_id"] != old_head
            report["receipt"] = _without_wall_clock(receipt)
        state = canonical(verified_state(server, path))
        report["verified_state_sha256"] = hashlib.sha256(state).hexdigest()
        report["verified_state_bytes"] = len(state)
        report["after_verification_memory"] = memory_kib()
        output.write_bytes(state)
    print("DECODER_WORKER " + json.dumps(report, sort_keys=True), flush=True)


# The B gate was already executed twice in Fast CI. Keep reproducible as
# smoke, and use the new C gate in focused PR CI to avoid redundant long runs.
@pytest.mark.smoke
def test_boundary_decoder_real_save_paired_restart(tmp_path, monkeypatch, request):
    _paired_save(tmp_path, monkeypatch, request, "decoder")


@pytest.mark.pr_critical
@pytest.mark.smoke
def test_chunked_index_real_save_paired_restart(tmp_path, monkeypatch, request):
    _paired_save(tmp_path, monkeypatch, request, "chunked")


def _paired_save(tmp_path, monkeypatch, request, hypothesis):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    monkeypatch.setenv("BETA_ENGINE_MATCH_WORKERS", "0")
    _deterministic_ids(monkeypatch)
    prepared = tmp_path / "prepared.db"
    with ApiServer(database_url=f"sqlite:///{prepared}") as server:
        ready(server, 6, population=8)
        assert inspect(server)["saved"]
    prepared_sha = file_sha(prepared)
    root = Path(__file__).resolve().parents[2]
    env = dict(os.environ, PYTHONHASHSEED="0", BETA_ENGINE_MATCH_WORKERS="0")
    env[ENVIRONMENT_VARIABLE] = "saved_v2"
    env["PYTHONPATH"] = os.pathsep.join(map(str, (root / "src", root, root / "tests" / "api")))

    def invoke(mode, phase, path, output):
        proc = subprocess.run(
            [sys.executable, "-m", "tests.api.test_saved_v2_decoder_experiment",
             mode, phase, str(path), str(output), hypothesis],
            cwd=root, env=env, text=True, capture_output=True, timeout=110,
        )
        assert proc.returncode == 0, proc.stdout[-6000:] + "\n" + proc.stderr[-6000:]
        lines = [line for line in proc.stdout.splitlines() if line.startswith("DECODER_WORKER ")]
        assert len(lines) == 1, proc.stdout[-6000:]
        return json.loads(lines[0].removeprefix("DECODER_WORKER "))

    reports = []
    first_output = None
    for i, mode in enumerate(("plain", "candidate", "candidate", "plain")):
        path = tmp_path / f"case-{i}.db"
        copy_database(prepared, path)
        output = tmp_path / f"case-{i}.json"
        restarted = tmp_path / f"restart-{i}.json"
        write = invoke(mode, "save", path, output)
        # Separate interpreter, no inherited writer process cache or app state.
        restart = invoke(mode, "restart", path, restarted)
        assert output.read_bytes() == restarted.read_bytes()
        if first_output is None:
            first_output = output
        assert output.read_bytes() == first_output.read_bytes()
        reports.append(dict(write=write, restart=restart))
    assert file_sha(prepared) == prepared_sha
    writes = [r["write"] for r in reports]
    assert len({r["input_sha256"] for r in writes}) == 1
    assert all(r["draft_identity"] == writes[0]["draft_identity"] for r in writes)
    assert all(r["receipt"] == writes[0]["receipt"] for r in writes)
    assert len({r["before_save_index_entries"] for r in writes}) == 1
    result = {
        "fixture": "W6, 8 players, two four-player Editions; next-match and explicit Save",
        "machine": machine(), "prepared_sha256": prepared_sha, "runs": reports,
        "exact_history_and_physical_nodes_equal": True, "fresh_process_restarts_equal": True,
    }
    # Keep each line short: the connector omitted the previous large JSON
    # line from the completed job log, although the correctness test passed.
    reporter = request.config.pluginmanager.get_plugin("terminalreporter")

    def emit(tag, value):
        line = tag + " " + json.dumps(value, sort_keys=True, separators=(",", ":"))
        if reporter is not None:
            reporter.write_line(line)
        else:
            print(line, flush=True)

    tag = "EXPERIMENT_1981_" + hypothesis.upper()
    emit(tag + "_META", {
        "fixture": result["fixture"], "machine": result["machine"],
        "prepared_sha256": prepared_sha,
    })
    for i, pair in enumerate(reports):
        write = pair["write"]
        restart = pair["restart"]
        emit(tag + "_CASE", {
            "case": i + 1, "mode": write["mode"], "input_sha256": write["input_sha256"],
            "execute_wall_s": write["execute_wall_s"], "execute_cpu_s": write["execute_cpu_s"],
            "save_wall_s": write["save_wall_s"], "save_cpu_s": write["save_cpu_s"],
            "before_save_memory": write["before_save_memory"],
            "after_save_memory": write["after_save_memory"],
            "before_save_index_entries": write["before_save_index_entries"],
            "large_index_entries_after_save": write["large_index_entries_after_save"],
            "verified_state_sha256": write["verified_state_sha256"],
            "verified_state_bytes": write["verified_state_bytes"],
            "restart_sha256": restart["verified_state_sha256"],
            "restart_startup_inspect_wall_s": restart["startup_inspect_wall_s"],
        })
    if hypothesis == "chunked":
        assert len({r["large_index_entries_after_save"] for r in writes}) == 1
    emit(tag + "_EQUAL", {
        "exact_history_and_physical_nodes_equal": True,
        "fresh_process_restarts_equal": True,
        "identical_prepared_input": True, "identical_draft_and_receipt": True,
    })


if __name__ == "__main__":
    mode, phase, path, output, hypothesis = sys.argv[1:]
    assert mode in ("plain", "candidate") and phase in ("save", "restart")
    worker(mode, phase, Path(path), Path(output), hypothesis)
