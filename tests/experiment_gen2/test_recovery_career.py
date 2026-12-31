"""Real, disposable multi-season Native Saved recovery. Run in an isolated interpreter."""

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _check_archive_children(rt):
    """Real children validate real archived slots, and the event of a match is read without its others."""
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.experiment_gen2 import (
        archive_workers,
        history_lookup,
        load_readers,
    )
    from beta_engine.experiment_gen2.runtime_l5 import _event_model

    digests, wanted = [], None
    for digest in rt.closed["cp.events"].element_digests(rt.sink):
        event = history_lookup.decode_event(history_lookup.read(rt.sink, digest), _event_model)
        if type(event) is GlobalSlot and event.accepted:
            digests.append(digest)
            wanted = event.accepted[0].match_id
        if len(digests) == 4:
            break
    assert len(digests) == 4
    source = archive_workers._Archive(
        rt.store.path, rt.run_id, rt.branch_id, rt.store.file_identity
    )
    with archive_workers._Verdicts(source, [(tuple(digests), {wanted})], 2) as absent:
        assert [absent(0, index) is not None for index in range(4)] == [True, True, True, False]
        assert absent.pool is not None

    readers = load_readers._LoadReaders(source, dict.fromkeys(digests, "s"), {"s": {"none"}}, 1)
    try:
        def validate(digest):
            return archive_workers.validated_row(source, digest)

        answers = [readers.answer(digest, validate) for digest in digests]
        assert [answer[:2] for answer in answers] == [validate(digest) for digest in digests]
        for digest, answer in zip(digests, answers, strict=True):  # a child adds the Editions, this process does not
            assert answer[2:] in ((), (history_lookup.slot_editions(history_lookup.read(rt.sink, digest)),))
        assert wanted in answers[-1][0] and readers.pool is not None
    finally:
        readers.stop()
    text, whole = history_lookup._validated_event(rt, digests[-1], {wanted})
    alone = history_lookup.decode_event(text, _event_model)
    assert not whole and alone.accepted == (event.accepted[0],)


SWITCHES = {  # archive facts, direct events, verified heads, archive readers
    "off": ("0", "0", "0"), "facts": ("1", "0", "0"), "direct": ("0", "1", "0"), "both": ("1", "1", "0"),
    "verify": ("verify", "verify", "verify"),
    "process": ("1", "0", "process"), "stored": ("1", "1", "stored"),
    "load": ("1", "0", "0", "load"), "load-process": ("1", "0", "process", "load"),
}


def exercise_switches(source, work, names, *, replay=False):
    """The same Restores, Forks, failures and restarts give the same result with each switch."""
    from beta_engine.experiment_gen2 import archive_workers, load_readers

    results = {}
    for name in names:
        folder = work / name
        folder.mkdir()
        facts, direct, heads, children = (*SWITCHES[name], "0")[:4]
        with patch.dict(os.environ, SQUASH_GEN2_ARCHIVE_FACTS=facts, SQUASH_GEN2_FINALS_DIRECT_EVENTS=direct,
                        SQUASH_GEN2_VERIFIED_HEADS=heads, SQUASH_GEN2_ARCHIVE_READERS=children), \
                patch.object(load_readers._LoadReaders, "__init__", autospec=True,
                             side_effect=load_readers._LoadReaders.__init__) as started, \
                patch.object(archive_workers, "MIN_EVENTS", 1 if children == "load" else archive_workers.MIN_EVENTS):
            results[name] = exercise(source, folder, replay=replay)
        assert (started.call_count > 1) == (children == "load")  # one is started by the check itself
        assert results[name] == results[names[0]]
    return results[names[0]]


def _copy(source, target):
    """A career with the stored proofs of its verified heads, if there are any."""
    shutil.copyfile(source, target)
    if Path(str(source) + ".verified").exists():
        shutil.copyfile(str(source) + ".verified", str(target) + ".verified")


def exercise(source, work, *, replay=False):
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    from beta_engine.api.gen2_admin import _restore_review
    from beta_engine.experiment_gen2 import (
        history_lookup,
        l5audit,
        native_entry_portfolio,
    )
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
    from beta_engine.experiment_gen2.runtime_l5 import CP_KEY, L5Runtime

    initial = _digest(source)
    assert not any(
        Path(str(source) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")
    )
    db = work / "isolated.sqlite"
    shutil.copyfile(source, db)
    with closing(sqlite3.connect(db)) as conn:
        run = conn.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()[0]
        [(branch,)] = conn.execute("SELECT branch_id FROM l5_branches")

    @contextmanager
    def opened(path):
        with (
            closing(L5Store(path, run_id=run)) as store,
            closing(L5Runtime.open(store, run, branch)) as rt,
        ):
            assert not rt.pending
            yield rt

    def position(rt):
        return [
            rt.head_id,
            rt.head_root,
            rt.cp_fp,
            rt.tour_fingerprint,
            rt.ranking_at(rt.state.week.ordinal).fingerprint,
            bench.canonical_hash(rt.summary["facts"]),
        ]

    def continued(rt):
        due = native_entry_portfolio.pending(rt)
        assert due["stage"] == "finals-admission"
        reads, original = [], history_lookup.grouped_matches

        def observed(*args, named_only=False):
            reads.append(named_only)
            return original(*args, named_only=named_only)

        with patch.object(history_lookup, "grouped_matches", observed):
            bench._exec_and_save(
                rt,
                "resolve-live-entry",
                due["command_id"],
                data=due["data"],
                save_id="continued",
                timers={},
            )
        assert reads and not any(reads)  # a new decision reads its sources completely
        return position(rt)

    with pytest.raises(G2IntegrityError, match="another Run"):
        L5Store(db, run_id="foreign")
    with opened(db) as rt:
        original = rt.ancestors()
        specs = rt.native_qmain.all_finals
        summaries = [bench._saved_finals_summary(rt, spec=s) for s in specs]
        confirmed = [i for i, row in enumerate(summaries) if row["confirmed"]]
        assert len(confirmed) >= 2
        old, recent = confirmed[0], confirmed[-1]
        rankings = {
            i: rt.ranking_at(specs[i].cutoff_week.ordinal).fingerprint
            for i in (old, recent)
        }
        target = summaries[recent]["source_saved_head"]
        rt.fork("sibling", "other-head")
        with pytest.raises(ValueError, match="authenticated ancestor"):
            rt.restore("other-head", "wrong")
        _, version = _restore_review(rt, target)
        with closing(L5Store(db, run_id=run)) as writer:
            writer.put_blob("unrelated-write")
        with pytest.raises(G2ConflictError, match="since Restore"):
            rt.restore(target, "stale", expected_data_version=version)

        # Abort after insertion, before the pointer moves. Both must roll back.
        rt.store.db.execute(
            "CREATE TEMP TRIGGER stop BEFORE UPDATE ON l5_branches BEGIN SELECT RAISE(ABORT,'rollback test'); END"
        )
        with pytest.raises(sqlite3.IntegrityError, match="rollback test"):
            rt.restore(target, "rejected")
        assert not rt.store.db.in_transaction and rt.ancestors() == original
        assert (
            rt.store.db.execute(
                "SELECT 1 FROM l5_revisions WHERE revision_id='rejected'"
            ).fetchone()
            is None
        )
        rt.store.db.execute("DROP TRIGGER stop")
        _check_archive_children(rt)
        corrupt = [rt.header["components"][CP_KEY], rt.header["summary"]]
        for name in ("tour.receipts", "tour.transitions", "cp.events"):
            corrupt.append(rt.closed[name].element_digests(rt.sink)[-1])

    # Commit the damage on disposable copies so the optimized clean path executes.
    for index, digest in enumerate(corrupt):
        damaged = work / f"bad-{index}.sqlite"
        _copy(db, damaged)
        with closing(L5Store(damaged, run_id=run)) as store:
            store.db.execute(
                "UPDATE l5_blobs SET body=zeroblob(4) WHERE digest=?", (digest,)
            )
            if index == len(corrupt) - 1:
                with pytest.raises(G2IntegrityError):
                    l5audit.audit_checkpoint(store, run, *original[0])
            else:
                with pytest.raises(G2IntegrityError):
                    L5Runtime.open(store, run, branch)
            assert store.branch_head(run, branch) == original[0]

    results = {}
    for selected in (old, recent):
        cutoff = specs[selected].cutoff_week
        target = summaries[selected]["source_saved_head"]

        def verify(rt, sibling, selected=selected, target=target, cutoff=cutoff):
            assert (
                not rt.pending
                and rt.state.week == cutoff
                and rt.ancestors()[1:] == original
            )
            assert rt.header["change_summary"]["target_saved_revision_id"] == target
            bound = rt.store.read_header(run, target, dict(original)[target])
            for key in (
                "summary",
                "components",
                "tour_fingerprint",
                "checkpoint_fingerprint",
            ):
                assert rt.header[key] == bound[key]
            assert rt.summary["facts"] == rt.store.get_json(bound["summary"])["facts"]
            ranking = rt.ranking_at(cutoff.ordinal)
            assert ranking.fingerprint == rankings[selected]
            assert rt.ranking_at(cutoff.ordinal + 1) is None
            assert rt.store.branch_head(run, "sibling") == sibling
            hidden = kept = 0
            for spec, row in zip(specs, summaries, strict=True):
                saved = bench._saved_finals_summary(rt, spec=spec)
                if spec.cutoff_week.ordinal < cutoff.ordinal:
                    assert saved == row
                    kept += len(row["played_match_ids"])
                    continue
                assert saved["status"] in ("reserved", "planned")
                assert (
                    not saved["admission_fingerprint"] and not saved["played_match_ids"]
                )
                assert all(
                    result.edition_id != spec.edition_id
                    for player in ranking.rows
                    for result in player.counted_results
                )
                for mid in row["played_match_ids"]:
                    with pytest.raises(KeyError) as exc:
                        rt.match_detail(mid)
                    assert exc.value.args == (mid,)
                    hidden += 1
            assert hidden and (selected == old or kept)
            return {"restored": position(rt), "hidden": hidden, "kept": kept}

        # Same commands on two independent copies. Restart only one before admission.
        for restart in (False, True):
            path = work / f"{selected}-{restart}.sqlite"
            _copy(db, path)
            with opened(path) as rt:
                sibling = rt.store.branch_head(run, "sibling")
                rt.restore(target, "restored")
                restored = verify(rt, sibling)
                if not restart:
                    uninterrupted = continued(rt)
                    expected = restored
                    continue
                assert restored == expected
            with opened(path) as rt:
                assert verify(rt, sibling) == expected
                assert continued(rt) == uninterrupted
            with opened(path) as rt:
                assert position(rt) == uninterrupted and rt.ancestors()[2:] == original
                assert rt.store.branch_head(run, "sibling") == sibling
                if replay and selected == recent:
                    audit = l5audit.replay_audit(
                        rt.store, run, branch, from_anchor=False
                    )
                    assert (
                        audit["anchor"] == "not-used"
                        and audit["started_at"] == original[-1][0]
                    )
                    assert (
                        audit["head"] == rt.head_id
                        and audit["revisions"] == len(original) + 1
                    )
                    results["replay"] = audit
            results[str(selected)] = dict(
                target=target, **restored, continued=uninterrupted
            )
    assert _digest(source) == initial
    return {"source": initial, "head": original[0], "results": results}


@pytest.mark.smoke
def test_native_recovery_career():
    subprocess.run(
        [sys.executable, "-m", "tests.experiment_gen2.test_recovery_career", "--switches=off,both,process,stored,load,load-process"],
        check=True,
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        paths = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
        if paths:
            source = Path(paths[0])
        else:
            from tools.make_gen2_recovery_depth import generate

            generate(work / "career", last=62)
            source = work / "career/62.sqlite"
        names = [arg.partition("=")[2] for arg in sys.argv if arg.startswith("--switches=")]
        result = exercise_switches(
            source, work, names[0].split(",") if names else ["off"], replay="--replay" in sys.argv
        )
        print(json.dumps(result, sort_keys=True))
