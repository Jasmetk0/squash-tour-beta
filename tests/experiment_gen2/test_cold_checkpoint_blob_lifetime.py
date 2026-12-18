"""One-use checkpoint hydration keeps exact native history and fail-closed reads."""

import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from tests.support.gen2_native import NativeCareer, NativeScenario


def test_stream_plan_preserves_other_and_multi_reference_blob_dedup():
    from beta_engine.experiment_gen2.runtime_l5 import _checkpoint_streams

    assert _checkpoint_streams(
        ["a", "b", "c", "a", "b", "d", "root", "root"],
        ["b", "c", "a", "b", "root"],
    ) == {"c"}


def test_cold_native_one_use_checkpoint_digest_is_read_once_and_fail_closed(tmp_path):
    career = NativeScenario().create(tmp_path / "synthetic.sqlite")
    with career.serve() as tour:
        tour.step("transition", "streamed-event-w2")
        view = tour.save()
    subprocess.run(
        [sys.executable, "-m", "tests.experiment_gen2.test_cold_checkpoint_blob_lifetime",
         str(career.database), career.run, career.source, career.root,
         view["checkpoint_fingerprint"], view["tour_fingerprint"]], check=True, timeout=60,
    )


def _exercise(path, run, branch, genesis, checkpoint, tour_fingerprint):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l2 import CP_KEY
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    career = NativeCareer(Path(path), {"run_id": run, "branch_id": branch, "revision_id": genesis})
    with closing(L5Store(career.database, run_id=career.run)) as store:
        head = store.branch_head(career.run, career.source)
        header = store.read_header(career.run, *head)
        record = store.get_json(header["components"][CP_KEY])
        (event,) = record["seqs"]["cp.events"]["window"]
        group, single = store.get_blobs, store.get_blob
        calls = []

        def observe_group(digests):
            ids = list(digests)
            assert event not in ids
            return group(ids)

        def observe_single(digest):
            if digest == event:
                calls.append(digest)
            return single(digest)

        store.get_blobs = observe_group
        store.get_blob = observe_single
        with closing(L5Runtime.open(store, career.run, career.source)) as reopened:
            assert reopened.cp_fp == checkpoint
            assert reopened.tour_fingerprint == tour_fingerprint
            assert not reopened.pending
        assert calls == [event]

        store.db.execute("SAVEPOINT damage")
        try:
            store.db.execute("UPDATE l5_blobs SET body=zeroblob(4) WHERE digest=?", (event,))
            with pytest.raises(G2IntegrityError, match="does not inflate"):
                L5Runtime.open(store, career.run, career.source)
            store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (event,))
            with pytest.raises(G2IntegrityError, match="is missing"):
                L5Runtime.open(store, career.run, career.source)
        finally:
            store.db.execute("ROLLBACK TO damage")
            store.db.execute("RELEASE damage")
        assert store.branch_head(career.run, career.source) == head


if __name__ == "__main__":
    _exercise(*sys.argv[1:])
