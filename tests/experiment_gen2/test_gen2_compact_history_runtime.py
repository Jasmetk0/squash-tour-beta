"""Compaction inside real L5 processes: equal Saves, a fault after the journal, parallel readers."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from tests.experiment_gen2.test_gen2_hybrid_handoff import _copy, _execute, _migrate

READERS = 4


@pytest.fixture(scope="module")
def career(tmp_path_factory):
    """One migrated career with two playable slots. A platform job must build the extension first."""
    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    return _migrate(tmp_path_factory.mktemp("compact"))


def _child(database, action, mode="1"):
    env = {**os.environ, "SQUASH_GEN2_CPP_CANONICAL": "on", "SQUASH_GEN2_SERIAL_RESULT_BYTES": "1",
           "SQUASH_GEN2_COMPACT_HISTORY": mode}
    result = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(database), action],
                            capture_output=True, text=True, timeout=180, env=env)
    assert result.returncode == 0, (result.stderr, result.stdout)
    proof = json.loads(result.stdout.splitlines()[-1])
    assert proof.pop("compacting") == (mode != "0")
    return proof


def test_draft_recovery_save_and_replay_are_equal_in_every_mode(career, tmp_path):
    proofs = []
    for mode in ("0", "1", "verify"):
        target = tmp_path / f"{mode}.sqlite"
        _copy(career, target)
        draft = _child(target, "draft", mode)
        saved = _child(target, "save", mode)
        assert saved["recovered_cp"] == draft["cp"]
        assert _child(target, "audit", mode)["root"] == saved["root"]
        # The other format of memory reads and replays the same Save.
        assert _child(target, "audit", "1" if mode == "0" else "0")["root"] == saved["root"]
        proofs.append((draft, saved))
    assert proofs[0] == proofs[1] == proofs[2]


@pytest.mark.parametrize("fault", ("memory", "changed-content"))
@pytest.mark.parametrize("earlier", (0, 1))
def test_fault_after_the_journal_blocks_the_runtime_and_reopening_recovers(career, tmp_path, fault, earlier):
    """The step is durable, its adoption is not: that runtime may neither repeat nor Save it."""
    broken, clean = tmp_path / "broken.sqlite", tmp_path / "clean.sqlite"
    _copy(career, broken)
    _copy(career, clean)
    refused = _child(broken, f"fault-{fault}-{earlier}")
    assert refused == {"journaled": earlier + 1, "head_unchanged": True}
    # A fresh process recovers exactly the journaled steps and continues like an undisturbed one.
    assert _child(broken, f"finish-{earlier + 1}") == _child(clean, "finish-0")
    assert _child(broken, "audit", "0") == _child(clean, "audit", "0")


def test_fault_before_the_journal_changes_nothing_and_the_same_runtime_continues(career, tmp_path):
    broken, clean = tmp_path / "broken.sqlite", tmp_path / "clean.sqlite"
    _copy(career, broken)
    _copy(career, clean)
    assert _child(broken, "fault-early") == _child(clean, "finish-0")
    assert _child(broken, "audit", "0") == _child(clean, "audit", "0")


def test_parallel_readers_see_the_same_career_while_a_writer_saves(career, tmp_path):
    target = tmp_path / "readers.sqlite"
    _copy(career, target)
    proof = _child(target, "readers")
    assert proof["readers"] == READERS and proof["distinct_before"] == proof["distinct_after"] == 1
    assert proof["compacted"]


def _fault(rt, store, kind, earlier):
    from beta_engine.experiment_gen2.compact_history import CompactHistory
    from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError

    head = store.branch_head("run", "branch")
    for index in range(earlier):
        _execute(rt, f"step-{index}")
    share, requests = CompactHistory.share, []

    def failing(self, event):
        share(self, event)
        if kind == "memory":
            raise MemoryError("injected after the journal")
        raise G2IntegrityError("Compacting changed the content of an event")

    execute = rt.execute

    def capture(request, **options):
        requests.append(request)
        return execute(request, **options)

    rt.execute, CompactHistory.share = capture, failing
    try:
        _execute(rt, f"step-{earlier}")
    except (MemoryError, G2IntegrityError) as error:
        assert "injected" in str(error) or "Compacting changed" in str(error)
    else:
        raise AssertionError("The injected fault was not reached")
    finally:
        rt.execute, CompactHistory.share = execute, share
    journaled = store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0]
    before = list(store.db.iterdump())
    # No repetition, other step, Save, Restore or Admin read may build on the half-adopted runtime.
    for attempt in (lambda: rt.execute(requests[0]), lambda: _execute(rt, "another"), lambda: rt.save("wrong"),
                    lambda: rt.restore("run-root", "wrong"), rt._check_head):
        try:
            attempt()
        except G2ConflictError as error:
            assert "reopen the career" in str(error)
        else:
            raise AssertionError("A half-adopted runtime accepted more work")
    assert list(store.db.iterdump()) == before
    return {"journaled": journaled, "head_unchanged": store.branch_head("run", "branch") == head}


def _fault_early(path):
    """The compaction fails while a career is opened, and then before a step is journaled."""
    from unittest.mock import patch

    from beta_engine.experiment_gen2.compact_history import CompactHistory
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(L5Store(path, run_id="run")) as store:
        with closing(L5Runtime.open(store, "run", "branch")) as rt:
            _execute(rt, "step-0")
            before = list(store.db.iterdump())
            with patch.object(CompactHistory, "require_unchanged", side_effect=MemoryError("injected early")):
                try:
                    _execute(rt, "step-1")
                except MemoryError:
                    pass
                else:
                    raise AssertionError("The injected fault was not reached")
            assert list(store.db.iterdump()) == before and len(rt.pending) == 1
            _execute(rt, "step-1")
            rt.save("switch-save")
            proof = {"root": rt.head_root, "cp": rt.cp_fp, "tour": rt.tour_fingerprint}
        before = list(store.db.iterdump())
        with patch.object(CompactHistory, "share", side_effect=MemoryError("injected on load")):
            try:
                L5Runtime.open(store, "run", "branch")
            except MemoryError:
                pass
            else:
                raise AssertionError("A career opened with a failed compaction")
        assert list(store.db.iterdump()) == before
        with closing(L5Runtime.open(store, "run", "branch")) as rt:
            assert (rt.head_root, rt.cp_fp) == (proof["root"], proof["cp"])
    return proof


def _finish(rt, recovered):
    assert len(rt.pending) == recovered
    assert rt.recovery == ({"status": "recovered", "entries": recovered} if recovered else None)
    for index in range(recovered, 2):
        _execute(rt, f"step-{index}")
    rt.save("switch-save")
    return {"root": rt.head_root, "cp": rt.cp_fp, "tour": rt.tour_fingerprint}


def _readers(path):
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    def read(_):
        with closing(L5Store(path, run_id="run")) as store, closing(L5Runtime.open(store, "run", "branch")) as rt:
            assert rt._field_sets is not None
            text = json.dumps(rt.cp.model_dump(mode="json"), sort_keys=True)
            return rt.head_root, rt.cp_fp, hashlib.sha256(text.encode()).hexdigest()

    with closing(L5Store(path, run_id="run")) as store, closing(L5Runtime.open(store, "run", "branch")) as rt:
        _execute(rt, "step-0")
        rt.save("first")
    with (closing(L5Store(path, run_id="run")) as store, closing(L5Runtime.open(store, "run", "branch")) as rt,
          ThreadPoolExecutor(READERS) as pool):
        reading = [pool.submit(read, index) for index in range(READERS)]
        _execute(rt, "step-1")  # A draft is invisible to nobody's Saved head.
        before = {proof.result() for proof in reading}
        rt.save("second")
        after = set(pool.map(read, range(READERS)))
        assert rt._field_sets.compacted
    assert before != after
    return {"readers": READERS, "distinct_before": len({row[0] for row in before}), "distinct_after": len(after),
            "compacted": True}


def _main():
    path, action = Path(sys.argv[1]), sys.argv[2]
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.compact_history import CompactHistory, configured_history
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _audit, _play

    if action == "readers":
        proof = _readers(path)
    elif action == "fault-early":
        proof = _fault_early(path)
    else:
        with closing(L5Store(path, run_id="run")) as store:
            if action == "audit":
                proof = _audit(store, action)
            elif action in {"draft", "save"}:
                proof = _play(store, action)
            else:
                with closing(L5Runtime.open(store, "run", "branch")) as rt:
                    if action.startswith("finish-"):
                        proof = _finish(rt, int(action[-1]))
                    else:
                        proof = _fault(rt, store, action[len("fault-"):-2], int(action[-1]))
    print(json.dumps({**proof, "compacting": isinstance(configured_history(), CompactHistory)}))


if __name__ == "__main__":
    _main()
