"""Compaction inside real L5 processes: equal Saves, a fault after the journal, parallel readers."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from tests.experiment_gen2.test_gen2_hybrid_handoff import _copy, _execute, _migrate
from tests.experiment_gen2.test_grouped_finals_match_history import archive  # noqa: F401

READERS = 4


@pytest.fixture(scope="module")
def career(tmp_path_factory):
    """One migrated career with two playable slots. A platform job must build the extension first."""
    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    return _migrate(tmp_path_factory.mktemp("compact"))


def test_archived_match_read_keeps_full_logs_and_does_not_share_returned_models(
    career, tmp_path, archive, monkeypatch,  # noqa: F811
):
    """A real played slot in the isolated SQLite directory used by grouped read tests."""
    from beta_engine.domain.canonical_records import canonical_bytes
    from beta_engine.domain.players.calendar_continuation_match import (
        _result_observer,
        observe_validated_results,
    )
    from beta_engine.experiment_gen2 import (
        history_lookup,
        runtime_l5,
        shared_field_sets,
    )
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.portable.runtime_env import (
        configured_l5_verification_env,
    )

    path = tmp_path / "slot.sqlite"
    _copy(career, path)
    with (
        configured_l5_verification_env(),
        closing(L5Store(path, run_id="run")) as store,
        closing(runtime_l5.L5Runtime.open(store, "run", "branch")) as rt,
    ):
        _execute(rt, "step-0")
        event = next(e for e in rt.cp.events if len(getattr(e, "accepted", ()) or ()) > 1)

    reader, _ = archive
    seq = reader.closed["cp.events"]
    digest = reader.store.put_blob(canonical_bytes(event.model_dump(mode="json")).decode())
    keys = ["match:" + m.match_id for m in event.accepted]
    seq.append(reader.store, [digest], keys, start=0)
    first, *others = event.accepted
    seen = []
    real = shared_field_sets.FieldSets.share

    def read():
        return history_lookup.grouped_matches(reader, (first.match_id,), runtime_l5._event_model)[0]

    def share(names, result):
        seen.append(result.match_id)
        return real(names, result)

    monkeypatch.setattr(shared_field_sets.FieldSets, "share", share)
    for mode in ("0", "1", "verify"):
        monkeypatch.setenv(shared_field_sets.FLAG, mode)
        seen.clear()
        found = read()
        assert canonical_bytes(found.model_dump(mode="json")) == canonical_bytes(first.model_dump(mode="json"))
        assert found.result.rally_log.events and found.result.timeline_log.events
        assert found.result.stamina_log.transitions
        assert seen == ([] if mode == "0" else [match.match_id for match in others])
        assert _result_observer.get() is None

    # An existing slot observer retains its original coverage.
    seen.clear()
    observed = []
    with observe_validated_results(observed.append):
        assert read() == first
    assert [r.match_id for r in observed] == [m.match_id for m in event.accepted]
    assert not seen

    # A nested public read during compaction must not inherit the outer
    # selection. Its caller gets an ordinary independent model graph.
    nested = []

    def reenter(names, result):
        if not nested:
            nested.append(history_lookup.closed_match(reader, result.match_id, runtime_l5._event_model))
        return real(names, result)

    monkeypatch.setattr(shared_field_sets.FieldSets, "share", reenter)
    assert read() == first and nested == [others[0]]
    fields = [model.model_fields_set for model in shared_field_sets._models(nested[0].result)]
    assert len(fields) == len({id(names) for names in fields}) > 1

    def fail(names, result):
        raise MemoryError("interrupted sharing")

    monkeypatch.setattr(shared_field_sets.FieldSets, "share", fail)
    with pytest.raises(MemoryError, match="interrupted sharing"):
        read()
    monkeypatch.setattr(shared_field_sets.FieldSets, "share", real)
    assert _result_observer.get() is None and read() == first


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


@pytest.mark.parametrize("fault", ("memory", "changed-content", "interrupt"))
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


@pytest.mark.parametrize("fault", ("save", "restore"))
def test_fault_after_a_save_or_restore_commit_blocks_the_runtime(career, tmp_path, fault):
    """Before this guard such a runtime wrote a further Save that no Replay could rebuild."""
    broken, clean = tmp_path / "broken.sqlite", tmp_path / "clean.sqlite"
    _copy(career, broken)
    _copy(career, clean)
    assert _child(broken, f"stop-{fault}") == _child(clean, f"pass-{fault}")
    assert _child(broken, f"last-{fault}") == _child(clean, f"last-{fault}")
    replayed = _child(broken, "replay", "0")
    assert replayed == _child(clean, "replay", "0") and replayed["revisions"] == (2 if fault == "save" else 3)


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


class _Commit:
    """The store's connection, except that its next COMMIT ends in ``error``."""

    def __init__(self, store, error, *, committed):
        self.store, self.db, self.error, self.committed = store, store.db, error, committed
        store.db = self

    def __getattr__(self, name):
        return getattr(self.db, name)

    def execute(self, sql, *arguments):
        if sql != "COMMIT":
            return self.db.execute(sql, *arguments)
        self.store.db = self.db
        # SQLite itself rolls a transaction back when, for example, the disk is full.
        self.db.execute("COMMIT" if self.committed else "ROLLBACK")
        raise self.error


def _fault(rt, store, kind, earlier):
    from beta_engine.experiment_gen2.compact_history import CompactHistory
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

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

    rt.execute = capture
    if kind == "interrupt":
        _Commit(store, KeyboardInterrupt("injected after COMMIT"), committed=True)
    else:
        CompactHistory.share = failing
    try:
        _execute(rt, f"step-{earlier}")
    except (MemoryError, G2IntegrityError, KeyboardInterrupt) as error:
        assert "injected" in str(error) or "Compacting changed" in str(error)
    else:
        raise AssertionError("The injected fault was not reached")
    finally:
        rt.execute, CompactHistory.share = execute, share
    journaled = store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0]
    _refuses_everything(rt, store, lambda: rt.execute(requests[0]))
    return {"journaled": journaled, "head_unchanged": store.branch_head("run", "branch") == head}


def _refuses_everything(rt, store, *more):
    """No repetition, other step, Save, Restore or Admin read may build on a half-adopted runtime."""
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    before = list(store.db.iterdump())
    for attempt in (lambda: _execute(rt, "another"), lambda: rt.save("wrong"),
                    lambda: rt.restore("run-root", "wrong"), rt._check_head, *more):
        try:
            attempt()
        except G2ConflictError as error:
            assert "reopen the career" in str(error)
        else:
            raise AssertionError("A half-adopted runtime accepted more work")
    assert list(store.db.iterdump()) == before


def _after_commit(rt, store, kind, *, fail):
    """Save one step and maybe Restore the opening; ``fail`` breaks the adoption after that COMMIT."""
    from unittest.mock import patch

    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    opening = rt.head_id
    _execute(rt, "step-0")
    if kind == "restore":
        rt.save("first")
    # Both faults hit after the runtime took the new head and before it took the rest of the state.
    real = L5Runtime._validate_tour

    def failing(self, *args):
        if self is rt:
            raise MemoryError("injected after COMMIT")
        return real(self, *args)

    class Unreadable(list):
        def __iter__(self):
            raise MemoryError("injected after COMMIT")

    try:
        if kind == "save":
            if fail:
                rt._draft_health = Unreadable()
            rt.save("first")
        else:
            with patch.object(L5Runtime, "_validate_tour", failing if fail else real):
                rt.restore(opening, "back")
    except MemoryError:
        assert fail
        rt._draft_health = []
        _refuses_everything(rt, store)
    else:
        assert not fail
    return {"head": store.branch_head("run", "branch")}


def _last(rt, kind):
    assert rt.recovery is None and not rt.pending
    for index in range(1 if kind == "save" else 0, 2):
        _execute(rt, f"step-{index}")
    rt.save("last")
    return {"root": rt.head_root, "cp": rt.cp_fp, "tour": rt.tour_fingerprint}


def _fault_early(path):
    """The compaction fails while a career is opened, and then before a step is journaled."""
    from unittest.mock import patch

    from beta_engine.domain.matches.models import MatchResult
    from beta_engine.domain.players.calendar_continuation_match import _result_observer
    from beta_engine.experiment_gen2.compact_history import CompactHistory
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from beta_engine.experiment_gen2.shared_field_sets import FieldSets

    original = FieldSets.share

    def fail_result(names, value):
        original(names, value)
        if isinstance(value, MatchResult):
            raise MemoryError("injected during result sharing")

    with closing(L5Store(path, run_id="run")) as store:
        with closing(L5Runtime.open(store, "run", "branch")) as rt:
            before = list(store.db.iterdump())
            with patch.object(FieldSets, "share", fail_result):
                with pytest.raises(MemoryError, match="during result sharing"):
                    _execute(rt, "step-0")
            assert _result_observer.get() is None
            assert list(store.db.iterdump()) == before and not rt.pending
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
            _Commit(store, sqlite3.OperationalError("injected disk error"), committed=False)
            try:
                _execute(rt, "step-1")
            except sqlite3.OperationalError as error:
                assert "injected disk error" in str(error)  # Not a masking ROLLBACK error.
            else:
                raise AssertionError("The refused COMMIT was not reached")
            assert list(store.db.iterdump()) == before and len(rt.pending) == 1
            _execute(rt, "step-1")
            rt.save("switch-save")
            proof = {"root": rt.head_root, "cp": rt.cp_fp, "tour": rt.tour_fingerprint}
        before = list(store.db.iterdump())
        with patch.object(FieldSets, "share", fail_result):
            with pytest.raises(MemoryError, match="during result sharing"):
                L5Runtime.open(store, "run", "branch")
        assert _result_observer.get() is None
        assert list(store.db.iterdump()) == before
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
            if action == "replay":
                from beta_engine.experiment_gen2.l5audit import replay_audit

                report = replay_audit(store, "run", "branch", from_anchor=False)
                proof = {name: report[name] for name in ("head", "revisions", "steps")}
            elif action == "audit":
                proof = _audit(store, action)
            elif action in {"draft", "save"}:
                proof = _play(store, action)
            else:
                with closing(L5Runtime.open(store, "run", "branch")) as rt:
                    if action.startswith("finish-"):
                        proof = _finish(rt, int(action[-1]))
                    elif action.startswith("last-"):
                        proof = _last(rt, action[5:])
                    elif action.startswith(("stop-", "pass-")):
                        proof = _after_commit(rt, store, action[5:], fail=action.startswith("stop-"))
                    else:
                        proof = _fault(rt, store, action[len("fault-"):-2], int(action[-1]))
    print(json.dumps({**proof, "compacting": isinstance(configured_history(), CompactHistory)}))


if __name__ == "__main__":
    _main()
