"""Exercise active restore, external write and cold rejection on the same closed prefix."""
from contextlib import closing
from unittest.mock import patch
import subprocess

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import inspect
from tests.api.test_gen2_closed_editions import _corrupt_closed_edition, _publish
from tests.api.test_gen2_internal import TOUR, call, invoke, serve
from tests.api.test_saved_revision_history_api import ApiServer


def _evidence(reader, rt):
    return reader.attach(rt, {"edition_evidence": {}, "contributions": {}})


def _round_trip(store, saved):
    from beta_engine.experiment_gen2 import edition_inspection as history
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(L5Runtime.open(store, "run", "branch", semantic=True)) as rt:
        original = rt.head_id, rt.head_root
        first = rt.ancestors()[-1][0]
        reader = history.EditionInspection()
        with patch.object(history, "_project_tail", wraps=history._project_tail) as projections:
            before = _evidence(reader, rt)
            for key, value in before.items():
                assert value == saved[key]
            assert before["edition_evidence"] and before["contributions"]
            assert _evidence(reader, rt) == before and projections.call_count == 1
            with pytest.raises(ValueError, match="authenticated ancestor"):
                rt.restore("foreign", "bad-restore")
            assert original == store.branch_head("run", "branch")
            rt.restore(first, "restore-opening")
            assert not rt.closed["tour.editions"].base
            assert _evidence(reader, rt) == {"edition_evidence": {}, "contributions": {}}
            rt.restore(original[0], "restore-complete")
            assert _evidence(reader, rt) == before and projections.call_count == 2
            assert store.branch_head("run", "branch") == (rt.head_id, rt.head_root)
            assert rt.head_id == "restore-complete" and not rt.pending


def test_restore_prefix_and_foreign_writer(prepared_slots, tmp_path, monkeypatch):
    monkeypatch.setenv("SQUASH_GEN2_READ_V2", "1")
    from beta_engine.experiment_gen2.internal import configure_internal_runtime
    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.l5audit import replay_audit

    source, target = tmp_path / "source.db", tmp_path / "restore.db"
    copy_database(prepared_slots, source)
    with ApiServer(database_url=f"sqlite:///{source}") as admin:
        head = inspect(admin)["saved_head_revision_id"]
    subprocess.run(invoke("migrate", source, target, "--run", "run", "--branch", "branch",
                          "--saved-head", head), check=True, timeout=120)
    saved = _publish(target)
    with closing(L5Store(target, run_id="run")) as store:
        _round_trip(store, saved)
        audit = replay_audit(store, "run", "branch", from_anchor=False)
        assert audit["anchor"] == "not-used" and audit["head"] == "restore-complete"
        print("RESTORE_REPLAY", audit)
    with serve(target, "--run", "run", "--branch", "branch") as (base, _):
        reopened = call("GET", base + TOUR, 200)
        assert reopened["saved_head_revision_id"] == "restore-complete"
        active = call("GET", base + TOUR + "/v2/active", 200)
        assert active["saved_head_revision_id"] == "restore-complete"
        full = call("GET", base + TOUR + "/v2/verified?snapshot=" + active["snapshot"], 200)
        assert full["complete_edition_history"] and full["data"] == reopened
        for key in ("edition_evidence", "contributions", "checkpoint_fingerprint"):
            assert reopened[key] == saved[key]
        _corrupt_closed_edition(target)
        assert "does not inflate" in str(call("GET", base + TOUR, 409))
    with serve(target, "--run", "run", "--branch", "branch") as (base, _):
        assert "does not inflate" in str(call("GET", base + TOUR, 409))
