"""Cold and incremental projection reads after the actual paired sequence."""
import json
import sys
from contextlib import closing
from time import perf_counter

from beta_engine.experiment_gen2.internal import configure_internal_runtime

configure_internal_runtime()
from beta_engine.experiment_gen2.edition_inspection import EditionInspection
from beta_engine.experiment_gen2.l5audit import replay_audit
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store


with closing(L5Store(sys.argv[1], run_id="run")) as store:
    with closing(L5Runtime.open(store, "run", "branch")) as rt:
        assert not rt.pending and not rt.state.editions
        evidence = EditionInspection()
        before = store.branch_head("run", "branch")
        writes = store.db.total_changes
        ref = None
        for index in range(3):
            reads = store.counters.blobs_read
            size = store.counters.bytes_read
            started = perf_counter()
            result = evidence.attach(rt, {"edition_evidence": {}, "contributions": {}})
            elapsed = perf_counter() - started
            delta = store.counters.blobs_read - reads
            if index:
                assert result == ref and delta == 0
            else:
                assert delta > 0 and len(result["edition_evidence"]) == 2
                assert len(result["contributions"]) == 8
                ref = json.loads(json.dumps(result))
                result["edition_evidence"]["parallel-a"]["matches"].clear()
            print("EDITION_READ", index, "blobs", delta, "bytes", store.counters.bytes_read-size, "wall", elapsed)
            assert store.db.total_changes == writes
    rep = replay_audit(store, "run", "branch", from_anchor=False)
    assert rep["steps"] == rep["revisions"] == 7 and rep["head"] == before[0]
    assert before == store.branch_head("run", "branch")
    print("CLOSED_REPLAY", json.dumps(rep))
