"""Real synthetic padded Q/Main proof of strict Saved batch semantics."""

import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read(path, run, pointer, revision, ids, *, mode):
    from tools.gen2_benchmark_memory import peak_rss_kib
    from beta_engine.experiment_gen2.internal import configure_internal_runtime
    configure_internal_runtime()
    from beta_engine.experiment_gen2.ledger import G2ConflictError
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
    with closing(L5Store(path, run_id=run)) as store:
        live = store.branch_head(run, pointer)
        selected = next(row for row in store.authenticated_lineage(run, pointer, expected_head=live)
                        if row[0] == revision)
        rid, root, header = selected
        selected_head = (rid, root)
        with closing(L5Runtime(store, run, header.get("sporting_branch_id", header["branch_id"]),
                               pointer=header["branch_id"])) as probe:
            probe._load_head(semantic=True, head=selected_head)
            before = probe.counters.as_dict()
            started, cpu = time.perf_counter(), time.process_time()
            if mode == "single":
                assert selected_head == live
                records = tuple(probe.match_detail(mid) for mid in ids)
            else:
                records = probe.match_details(ids, saved_revision=selected_head)
            elapsed, used = time.perf_counter() - started, time.process_time() - cpu
            after = probe.counters.as_dict()
            assert [record.match_id for record in records] == list(ids)
            assert all(record.result.rally_log.events and record.result.timeline_log and record.result.stamina_log
                       for record in records)
            exact = [hashlib.sha256(record.model_dump_json().encode()).hexdigest() for record in records]
            if mode == "check":
                with pytest.raises(G2ConflictError, match="does not match"):
                    probe.match_details(ids, saved_revision=("other", root))
            return {"full_record_sha256": exact, "wall_s": elapsed, "cpu_s": used,
                    "peak_rss_kib": peak_rss_kib(),
                    "counters": {k: after[k] - before[k] for k in before}}


def _cold(career, owner, revision, ids, mode):
    args = [sys.executable, "-m", "tests.api.test_gen2_archived_match_batch", str(career.database), career.run, owner, revision, mode, *ids]
    result = subprocess.run(args, check=False, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.smoke
@pytest.mark.skipif(
    sys.platform != "linux" or os.environ.get("SQUASH_GEN2_BATCH_ABBA") != "1",
    reason="Explicit local Linux cold ABBA and concurrent history proof",
)
def test_archived_match_batch_restart_concurrent_fork_and_restore(tmp_path):
    from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
    from tests.support.gen2_native_qmain import PaddedPairCase

    case = PaddedPairCase("synthetic-batch-history", population=128, play_week=4)
    career = case.create(tmp_path)
    with career.serve() as tour:
        _advance_to(tour, 0, 2)
        case.approve(tour)
        _advance_to(tour, 0, case.play_week)
        q = case.play(tour, last_slot=2)
        qualified = tour.save()["saved_head_revision_id"]
    with career.serve() as tour:
        slots = {**q, **case.play(tour, first_slot=3)}
        tour.save()
        for edition in case.edition_ids:
            tour.step("confirm-result", f"confirm-{edition}", edition_id=edition)
            tour.save()
        published = _advance_to(tour, 0, 5)["saved_head_revision_id"]
    assert career.audit()["head"] == published
    match_ids = [row["match_id"] for group in slots.values() for row in group]
    assert len(set(match_ids)) == 40
    _verify_case(career, published, qualified, match_ids)


def _verify_case(career, published, qualified, match_ids):
    frozen = _digest(career.database)
    trials = [_cold(career, career.source, published, match_ids, mode)
              for mode in ("single", "batch", "batch", "single")]
    exact = trials[0]["full_record_sha256"]
    assert all(trial["full_record_sha256"] == exact for trial in trials)
    logical_reads = [
        trial["counters"]["blobs_read"] + trial["counters"].get("blob_exact_reuses", 0)
        for trial in trials
    ]
    assert len(set(logical_reads)) == 1
    assert _digest(career.database) == frozen
    print(json.dumps({"players": 128, "matches": 40, "saved_sqlite_sha256": frozen,
                      "abba": [dict(trial, mode=mode) for trial, mode in
                               zip(trials, ("single", "batch", "batch", "single"), strict=True)]}))

    fork = "branch-archived-batch-proof"
    career.fork(branch=fork, revision="batch-fork-saved")
    with career.serve(branch=fork) as tour:
        tour.restore(qualified)
    assert career.audit(branch=fork)["head"] != published
    frozen = _digest(career.database)
    # Both processes have their own connection. Neither can publish partial or
    # mutable results into the other, even though they share immutable ancestry.
    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(_cold, career, career.source, published, match_ids, "check")
        b = pool.submit(_cold, career, fork, published, match_ids[::-1], "check")
        assert a.result()["full_record_sha256"] == exact
        assert b.result()["full_record_sha256"] == exact[::-1]
    result = subprocess.run(
        [sys.executable, "-m", "tests.api.test_gen2_archived_match_batch", str(career.database), career.run, fork, qualified, "check", match_ids[-1]],
        capture_output=True, text=True, timeout=120, check=False,
    )
    assert result.returncode != 0 and "KeyError" in result.stderr and match_ids[-1] in result.stderr
    result = _cold(career, fork, qualified, match_ids[:16], "check")
    assert result["full_record_sha256"] == exact[:16]
    assert _digest(career.database) == frozen


if __name__ == "__main__":
    path, run, pointer, revision, mode, *ids = sys.argv[1:]
    print(json.dumps(_read(path, run, pointer, revision, ids, mode=mode)))
