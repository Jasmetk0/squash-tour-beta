"""Experiment 04: count FIFO activity in the unchanged HTTP/SQLite slot test.

Only the experimental OrderedDict constructor is instrumented, in a disposable
test process. No production verifier is bypassed. Linux only (RSS units).
"""
from collections import OrderedDict
from contextlib import contextmanager
import json
import os
from pathlib import Path
import resource
import sys
from threading import Lock
import time

BUCKETS = ("identity", "composite", "checked")


class Telemetry:
    def __init__(self, module):
        self.module = module
        self.lock = Lock()
        self.rows = []
        self.phase = "setup"

    @contextmanager
    def installed(self):
        module = self.module
        original = module.OrderedDict
        telemetry = self
        assert original is OrderedDict

        class ObservedDict(original):
            def __init__(self):
                super().__init__()
                caller = sys._getframe(1).f_code.co_name
                bucket = {
                    "replay_value_scope": "identity",
                    "identity_values": "composite",
                    "already_checked": "checked",
                    "remember_checked": "checked",
                }[caller]
                with telemetry.lock:
                    if bucket == "identity":
                        scope = len(telemetry.rows)
                    else:
                        scope = module.active_memo()["identity"].row["scope"]
                    self.row = dict(scope=scope, bucket=bucket, phase=telemetry.phase,
                                    reads=0, writes=0, peak_entries=0, evictions=0)
                    telemetry.rows.append(self.row)

            def get(self, key, default=None):
                with telemetry.lock:
                    self.row["reads"] += 1
                return super().get(key, default)

            def __setitem__(self, key, value):
                super().__setitem__(key, value)
                with telemetry.lock:
                    # The ordinary code immediately evicts a transient cap+1.
                    self.row["writes"] += 1
                    self.row["peak_entries"] = max(
                        self.row["peak_entries"], min(len(self), module.MAX_IDENTITY_VALUES))

            def popitem(self, last=True):
                value = super().popitem(last=last)
                assert last is False
                with telemetry.lock:
                    self.row["evictions"] += 1
                return value

        module.OrderedDict = ObservedDict
        try:
            yield
        finally:
            module.OrderedDict = original

    def summary(self, phase):
        rows = [r for r in self.rows if r["phase"] == phase]
        buckets = {}
        for name in BUCKETS:
            matching = [r for r in rows if r["bucket"] == name]
            buckets[name] = dict(
                buckets=len(matching),
                calls=sum(r["reads"] + (r["writes"] if name == "checked" else 0)
                          for r in matching),
                writes=sum(r["writes"] for r in matching),
                evictions=sum(r["evictions"] for r in matching),
                peak_entries=max((r["peak_entries"] for r in matching), default=0),
                scopes_with_evictions=sum(r["evictions"] > 0 for r in matching),
                top_scope=max(matching, key=lambda r: (r["evictions"], r["peak_entries"]))
                          if matching else None,
            )
        return dict(scopes=sum(r["bucket"] == "identity" for r in rows), buckets=buckets)


def self_test(module):
    telemetry = Telemetry(module)
    old = module.MAX_IDENTITY_VALUES
    module.MAX_IDENTITY_VALUES = 4
    try:
        with telemetry.installed():
            for _ in range(2):
                with module.replay_value_scope():
                    for i in range(10):
                        obj = object()
                        assert not module.already_checked("c", (obj,))
                        assert module.identity_value(obj, "v", lambda: i) == i
                        assert module.identity_values("v", (obj,), lambda: i) == i
                        module.remember_checked("c", (obj,))
                        assert module.already_checked("c", (obj,))
        assert module.active_memo() is None
        result = telemetry.summary("setup")
        assert result["scopes"] == 2
        for bucket, calls in (("identity", 20), ("composite", 20), ("checked", 60)):
            row = result["buckets"][bucket]
            assert (row["buckets"], row["calls"], row["writes"], row["peak_entries"],
                    row["evictions"], row["scopes_with_evictions"]) == (2, calls, 20, 4, 12, 2)
        assert module.OrderedDict is OrderedDict
    finally:
        module.MAX_IDENTITY_VALUES = old
    return result


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "src"), str(root)]
    import pytest
    from beta_engine.domain import replay_scope as module

    self_test(module)
    telemetry = Telemetry(module)
    times = {}

    class Plugin:
        @pytest.hookimpl(hookwrapper=True, tryfirst=True)
        def pytest_runtest_setup(self, item):
            telemetry.phase = "setup"
            start = time.perf_counter(), time.process_time()
            yield
            times["setup"] = [time.perf_counter()-start[0], time.process_time()-start[1]]

        @pytest.hookimpl(hookwrapper=True, tryfirst=True)
        def pytest_runtest_call(self, item):
            telemetry.phase = "call"
            start = time.perf_counter(), time.process_time()
            yield
            times["call"] = [time.perf_counter()-start[0], time.process_time()-start[1]]

        @pytest.hookimpl(tryfirst=True)
        def pytest_runtest_teardown(self, item, nextitem):
            telemetry.phase = "teardown"

    # Explicit case; bypass repository changed-test selection only in this child.
    os.environ["GITHUB_EVENT_NAME"] = "experiment04_global_slots_acceptance"
    os.environ["GLOBAL_SLOT_CALENDAR"] = "52"
    os.environ.pop("GLOBAL_SLOT_PREPARED_DATABASE", None)
    with telemetry.installed():
        status = pytest.main([
            "-q", "-s", "--maxfail=1",
            str(root / "tests/api/test_calendar_global_slots.py") +
            "::test_real_overlapping_slots_save_restart_and_points",
        ], plugins=[Plugin()])
    report = dict(status=int(status), cap=module.MAX_IDENTITY_VALUES, times=times,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  phases={p: telemetry.summary(p) for p in ("setup", "call", "teardown")})
    print("EXPERIMENT04_GLOBAL_SLOTS " + json.dumps(report, sort_keys=True), flush=True)
    if status != 0:
        raise SystemExit(int(status))
    assert report["phases"]["call"]["scopes"] > 0
    assert sum(r["calls"] for r in report["phases"]["call"]["buckets"].values()) > 0


if __name__ == "__main__":
    main()
