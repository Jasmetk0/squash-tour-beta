"""L5 result lookup on a migrated Run, including same-process Restore."""

from contextlib import closing
import subprocess
import sys

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import inspect
from tests.api.test_gen2_closed_editions import _publish
from tests.api.test_gen2_internal import invoke
from tests.api.test_saved_revision_history_api import ApiServer


def _exercise(path, first):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with closing(L5Store(path, run_id="run")) as store:
        with closing(L5Runtime.open(store, "run", "branch")) as rt:
            edition = rt.history_edition("parallel-a")
            assert edition.result_confirmed
            seq = rt.closed["tour.receipts"]
            receipts = seq.element_digests(rt.sink)
            command = next(store.get_json(d)["command_id"] for d in receipts
                           if store.get_json(d)["request"]["command"]["action"] == "confirm-result")
            assert rt.history_receipt(command).command_id == command
            events = rt.closed["cp.events"].element_digests(rt.sink)
            slots = [d for d in events if store.get_json(d).get("accepted")]
            assert len(slots) == 2
            match = store.get_json(slots[-1])["accepted"][-1]["match_id"]
            assert rt.match_detail(match).match_id == match
            db = store.db
            db.execute("DELETE FROM l5_index")
            assert rt.match_detail(match).match_id == match
            store.index_put([("match", match, seq.tail[-1], 0)])
            assert rt.match_detail(match).match_id == match
            for digest, lookup in (
                (slots[0], lambda: rt.match_detail(match)),
                (seq.tail[-1], lambda: rt.history_receipt(command)),
                (rt.closed["tour.editions"].element_digests(rt.sink)[0],
                 lambda: rt.history_edition("parallel-b")),
            ):
                db.execute("SAVEPOINT damage")
                try:
                    db.execute("UPDATE l5_blobs SET body=zeroblob(4) WHERE digest=?", (digest,))
                    with pytest.raises(G2IntegrityError):
                        lookup()
                finally:
                    db.execute("ROLLBACK TO damage")
                    db.execute("RELEASE damage")
                assert lookup() is not None
            rt.restore(first, "restore-opening")
            assert rt.history_receipt(command) is None
            assert not rt.history_edition("parallel-a").result_confirmed
            with pytest.raises(KeyError):
                rt.match_detail(match)
        with closing(L5Runtime.open(store, "run", "branch")) as reopened:
            assert reopened.history_receipt(command) is None
        checked = replay_audit(store, "run", "branch", from_anchor=False)
        assert checked["anchor"] == "not-used" and checked["head"] == "restore-opening"


@pytest.mark.smoke
def test_restored_runtime_does_not_expose_future_receipts(prepared_slots, tmp_path):
    source, target = tmp_path / "source.sqlite", tmp_path / "internal.sqlite"
    copy_database(prepared_slots, source)
    with ApiServer(database_url=f"sqlite:///{source}") as admin:
        head = inspect(admin)["saved_head_revision_id"]
    subprocess.run(invoke("migrate", source, target, "--run", "run", "--branch", "branch",
                          "--saved-head", head), check=True, timeout=120)
    _publish(target)
    subprocess.run([sys.executable, "-m", "tests.api.test_gen2_history_restore", str(target), head],
                   check=True, timeout=120)


if __name__ == "__main__":
    _exercise(*sys.argv[1:])
