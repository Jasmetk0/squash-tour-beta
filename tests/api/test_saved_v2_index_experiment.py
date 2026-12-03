"""Experiment #1981: one actual native Tour Save, shadow A/B of index lookups.

Diagnostic only; no timing threshold. No change to production instrumentation,
no special workflow. The actual Save uses only the candidate's return value.
The reference is the exact KnownValueIndex.match body from be945627.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import Counter

import pytest

from beta_engine.infrastructure.db import saved_v2_store as st
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from scripts.process_measurement import peak_rss_kib
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, execute, inspect, tour_url
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.api.test_saved_v2_http import _deterministic_ids, _history, _rows


def _reference_match(self, run_id, text, start):
    """Baseline be945627247998984b065050d9f473dd9bd172cd (unmodified logic)."""
    with self._lock:
        bucket = self._by_prefix.get((run_id, text[start:start + st.INDEX_PREFIX]))
        candidates = sorted(bucket.items(), key=lambda item: -item[1][0]) if bucket else ()
    size = len(text)
    for digest, (length, tail, sha) in candidates:
        end = start + length
        if end > size or text[end - st.INDEX_TAIL:end] != tail:
            continue
        if end < size and text[end] not in ",]}":
            continue
        if st.hashlib.sha256(text[start:end].encode("utf-8")).digest() == sha:
            return end, digest
    return False if candidates else None


class HashProbe:
    """Observe SHA input size/time only on the active lookup's own thread."""

    def __init__(self):
        self.local = threading.local()

    def __getattr__(self, name):
        return getattr(hashlib, name)

    def sha256(self, data=b"", *args, **kwargs):
        observation = getattr(self.local, "observation", None)
        if observation is None:
            return hashlib.sha256(data, *args, **kwargs)
        t = time.thread_time_ns()
        value = hashlib.sha256(data, *args, **kwargs)
        observation["hash_cpu_ns"] += time.thread_time_ns() - t
        observation["sizes"][len(data)] += 1
        return value

    def measure(self, method, index, run_id, text, start):
        assert getattr(self.local, "observation", None) is None
        observation = {"hash_cpu_ns": 0, "sizes": Counter()}
        self.local.observation = observation
        wall, cpu = time.perf_counter_ns(), time.thread_time_ns()
        try:
            result = method(index, run_id, text, start)
        finally:
            elapsed_cpu = time.thread_time_ns() - cpu
            elapsed_wall = time.perf_counter_ns() - wall
            self.local.observation = None
        sizes = observation["sizes"]
        # For a fixed string and start, UTF-8 byte length strictly increases
        # with end offset. Equal lengths within one lookup are identical slices.
        calls = sum(sizes.values())
        return result, dict(
            match_wall_ns=elapsed_wall, match_cpu_ns=elapsed_cpu,
            hash_cpu_ns=observation["hash_cpu_ns"],
            sha_calls=calls, sha_bytes=sum(n * count for n, count in sizes.items()),
            unique_slice_lengths=len(sizes),
            repeated_sha_calls=calls - len(sizes),
            repeated_sha_bytes=sum(n * (count - 1) for n, count in sizes.items()),
        )


def _clear_process_hints():
    st.KNOWN.clear()
    st.BODIES.clear()
    st.TEXT_DIGESTS.clear()


@pytest.mark.pr_critical
@pytest.mark.smoke
def test_actual_native_save_index_collision_profile(tmp_path, monkeypatch, request):
    _deterministic_ids(monkeypatch)
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    path = tmp_path / "index-experiment.db"
    _clear_process_hints()
    totals = {"baseline": Counter(), "candidate": Counter()}
    counts = Counter()
    candidate = st.KnownValueIndex.match
    probe = HashProbe()

    def observed(index, run_id, text, start):
        # Both algorithms see the same index, same input, same candidate order.
        # Neither match mutates the index. Alternate order to reduce bias.
        variants = [("baseline", _reference_match), ("candidate", candidate)]
        if counts["lookups"] % 2:
            variants.reverse()
        results = {}
        for label, method in variants:
            result, sample = probe.measure(method, index, run_id, text, start)
            results[label] = result
            totals[label].update(sample)
        assert results["baseline"] == results["candidate"]
        counts["lookups"] += 1
        result = results["candidate"]
        counts["hit" if result else "changed" if result is False else "no_prefix"] += 1
        return result

    try:
        with ApiServer(database_url=f"sqlite:///{path}") as server:
            # Authentic short scenario: eight players, W6, two parallel
            # four-player Editions, normal preparation and confirmed commands.
            repo = ready(server, 6, population=8)
            execute(server, command(inspect(server), "next-match", name="index-experiment-match"))
            view = inspect(server)
            assert not view["saved"]
            old_head = view["saved_head_revision_id"]
            save_input = {
                "expected_draft_version": view["draft_version"],
                "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
            }
            index_entries_before = len(st.KNOWN._entries)
            with monkeypatch.context() as m:
                m.setattr(st, "hashlib", probe)
                m.setattr(st.KnownValueIndex, "match", observed)
                wall, cpu = time.perf_counter(), time.process_time()
                status, receipt = _request("POST", tour_url(server) + "/save", save_input)
                save_wall, save_cpu = time.perf_counter() - wall, time.process_time() - cpu
            assert status == 201, receipt
            assert receipt["saved_revision"]["revision_id"] != old_head
            assert counts["lookups"] > 0
            assert totals["candidate"]["repeated_sha_calls"] == 0
            assert totals["baseline"]["unique_slice_lengths"] == totals["candidate"]["sha_calls"]
            expected = inspect(server)
            assert expected["saved"]
            history = _history(server, "branch")
            rows = _rows(server)
            assert all(repo.verify_branch_saved_revision_hash(revision_id=row[0]) for row in rows)
            save_peak = peak_rss_kib()

        # Real SQLite reopen through a new application/server, with Saved v2
        # process hints explicitly cleared. Not a fresh OS process.
        _clear_process_hints()
        with ApiServer(database_url=f"sqlite:///{path}") as restarted:
            assert inspect(restarted) == expected
            assert _history(restarted, "branch") == history
            assert _rows(restarted) == rows
            repo = restarted.app.state.runtime.repository
            assert all(repo.verify_branch_saved_revision_hash(revision_id=row[0]) for row in rows)

        report = {
            "fixture": "W6, 8 players, two four-player Editions; one next-match then explicit Save",
            "instrumented_save_wall_s": save_wall,
            "instrumented_save_cpu_s": save_cpu,
            "peak_rss_kib_after_verification": save_peak,
            "index_entries_before_save": index_entries_before,
            "lookups": dict(counts),
            "baseline": dict(totals["baseline"]),
            "candidate": dict(totals["candidate"]),
            "saved_revisions": len(rows),
            "saved_rows_sha256": hashlib.sha256(json.dumps(rows, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest(),
            "equal_after_sqlite_reopen_with_hints_cleared": True,
        }
        line = "EXPERIMENT_1981_REAL_SAVE " + json.dumps(report, sort_keys=True)
        reporter = request.config.pluginmanager.get_plugin("terminalreporter")
        if reporter is not None:
            reporter.write_line(line)
        else:
            print(line)
    finally:
        _clear_process_hints()
