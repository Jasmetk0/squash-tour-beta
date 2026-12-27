"""Run the actual benchmark driver on a disposable synthetic native portfolio."""
from contextlib import closing
import json
import sqlite3
import sys
import weakref

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.experiment_gen2.test_native_finals_reservation import synthetic_document
from beta_engine.experiment_gen2 import native_entry_portfolio, runtime_l2
from tools import bench_fax_v03_full_season as bench


@pytest.fixture(autouse=True)
def l5_profile(monkeypatch):
    """The ledger reads its profile on import; another test may have imported it before."""
    monkeypatch.setattr(runtime_l2, "INCR", True)
    monkeypatch.setattr(runtime_l2, "SHARE", True)


@pytest.mark.smoke
def test_runner_native_finals_saved_resume_and_nonmutating_restore(tmp_path, monkeypatch):
    clock = RunCalendar(52, 1, 2030, 2)
    document = synthetic_document(clock)
    # Inject only the test clock and source package; every native runtime
    # command, Save, match lookup, ranking, reopen, audit and Restore is real.
    monkeypatch.setattr(bench.RunCalendar, "fax_default", lambda **kw: clock)
    monkeypatch.setattr(bench, "load_fax_v03_design", lambda: {})
    monkeypatch.setattr(bench, "build_fax_v03_portfolio_document", lambda *a, **kw: document)
    monkeypatch.setattr(bench, "build_fax_v03_ordinary_portfolio_document",
                        lambda *a, **kw: native_entry_portfolio.reviewed_package(clock))
    db = tmp_path / "career.sqlite"
    config = dict(players=72, seed=802, db_path=db, verbose=False)
    before = bench.run_benchmark(**config, target_ordinal=9, verify_reopen_restore=False)
    assert before["config"]["owned_editions"] == 3
    assert before["finals"]["status"] == "planned"
    assert before["sporting_counts"]["ordinary_editions_confirmed"] == 2
    assert before["sporting_counts"]["finals_matches_played"] == 0
    with pytest.raises(ValueError, match="frozen Saved career"):
        bench.run_benchmark(**config, target_ordinal=10, run_finals=False,
                            verify_reopen_restore=False)
    # Compare one exact real cutoff against the former per-Edition read path.
    # Both use the same authenticated DB, admission algorithm and sporting IDs.
    from beta_engine.experiment_gen2 import native_finals_admission

    owner = json.loads(db.with_suffix(".meta.json").read_text())
    with (closing(bench.L5Store(db, run_id=owner["run_id"])) as store,
          closing(bench.L5Runtime.open(store, owner["run_id"], owner["branch_id"])) as rt):
        pilot = rt.native_qmain
        spec = pilot.finals_at_cutoff(rt.state.week)
        args = dict(command_id=native_entry_portfolio.key(spec.cutoff_week.ordinal, "finals-admission"),
                    source_saved_head=rt.head_id, spec=spec)
        with monkeypatch.context() as old:
            old.setattr(rt, "iter_history_editions",
                        lambda ids: (rt.history_edition(eid) for eid in ids))
            expected = native_finals_admission.build(rt, pilot, **args)
        optimized = native_finals_admission.build(rt, pilot, **args)
        assert optimized == expected and optimized.fingerprint == expected.fingerprint
        assert rt.head_id == before["integrity"]["final_head_id"] and not rt.pending
    # Lifetime regression on the actual native runner. Closing a runtime is
    # not enough: even a closed object still owns its decoded sporting state.
    # Record only the two benchmark-owned opens, not nested runtime probes.
    opened = {}
    open_runtime = bench.L5Runtime.open
    restore_on_copy = bench._restore_on_copy

    def track_open(cls, *args, **kwargs):
        caller = sys._getframe(1).f_code
        if caller == bench._verify_saved_recovery.__code__:
            assert opened["simulation"]() is None
            name = "cold"
        elif caller == bench.run_benchmark.__code__:
            name = "simulation"
        else:
            name = None
        runtime = open_runtime(*args, **kwargs)
        if name is not None:
            opened[name] = weakref.ref(runtime)
        return runtime

    def check_restore_lifetime(*args, **kwargs):
        assert set(opened) == {"simulation", "cold"}
        assert all(ref() is None for ref in opened.values())
        return restore_on_copy(*args, **kwargs)

    with monkeypatch.context() as lifetime:
        lifetime.setattr(bench.L5Runtime, "open", classmethod(track_open))
        lifetime.setattr(bench, "_restore_on_copy", check_restore_lifetime)
        after = bench.run_benchmark(**config, target_ordinal=10)
        assert set(opened) == {"simulation", "cold"}
        assert all(ref() is None for ref in opened.values())
    assert after["finals"]["status"] == "confirmed"
    assert after["finals"]["participant_count"] == 8
    assert after["finals"]["group_match_count"] == 12
    assert after["finals"]["knockout_match_count"] == 3
    assert after["finals"]["champion_player_id"]
    assert after["finals"]["source_saved_head"] == before["integrity"]["final_head_id"]
    counts = after["sporting_counts"]
    assert counts["ordinary_editions_confirmed"] == 2
    assert counts["ordinary_matches_played"] == before["sporting_counts"]["ordinary_matches_played"]
    assert counts["session_ordinary_matches_played"] == 0
    assert counts["finals_editions_confirmed"] == 1
    assert counts["finals_matches_played"] == 15
    assert counts["persisted_matches_played"] == counts["ordinary_matches_played"] + 15
    assert counts["diagnostic_finals_matches_played_this_session"] == 0
    assert sum(w["finals_matches"] for w in after["weeks"]) == 15
    assert after["integrity"]["restore_check"]["scope"] == "isolated_sqlite_backup"
    assert after["integrity"]["restore_check"]["target_revision_id"] == before["integrity"]["final_head_id"]
    owner = json.loads(db.with_suffix(".meta.json").read_text())
    with (closing(bench.L5Store(db, run_id=owner["run_id"])) as store,
          closing(bench.L5Runtime.open(store, owner["run_id"], owner["branch_id"])) as rt):
        assert (rt.head_id, rt.head_root) == (after["integrity"]["final_head_id"],
                                              after["integrity"]["final_head_root"])
        snapshot = rt.ranking_at(10)
        assert any(r.edition_id == "synthetic-finals" for row in snapshot.rows for r in row.counted_results)
    resumed = bench.run_benchmark(**config, target_ordinal=10, verify_reopen_restore=False)
    assert not resumed["weeks"]
    assert resumed["finals"] == after["finals"]
    assert resumed["saved_state_digest"] == after["saved_state_digest"]
    assert resumed["integrity"]["final_head_id"] == after["integrity"]["final_head_id"]

    # A same-HEAD write by a different connection must not pass the recovery
    # evidence gate. The source is disposable; no real careers are modified.
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    def concurrent_write_after_copy(*args, **kwargs):
        evidence = restore_on_copy(*args, **kwargs)
        with closing(sqlite3.connect(db)) as writer:
            writer.execute("CREATE TABLE diagnostic_concurrent_write (value INTEGER)")
            writer.commit()
        return evidence

    with monkeypatch.context() as concurrent:
        concurrent.setattr(bench, "_restore_on_copy", concurrent_write_after_copy)
        with pytest.raises(G2ConflictError, match="source changed"):
            bench._verify_saved_recovery(
                db, owner["run_id"], owner["branch_id"],
                after["integrity"]["final_head_id"], after["integrity"]["final_head_root"],
                before["integrity"]["final_head_id"], "diagnostic-restore-concurrent",
            )


@pytest.mark.smoke
def test_runner_two_finals_season_resume_and_exact_saved_totals(tmp_path, monkeypatch):
    from tests.experiment_gen2.test_native_finals_reservation import two_finals_document

    clock = RunCalendar(52, 1, 2030, 2)
    document = two_finals_document(clock)
    # Only the clock and owned source are small synthetic substitutes. The
    # runner's actual matching, ranking, archive, reopen, audit and Restore
    # all use the real L5 sporting runtime.
    monkeypatch.setattr(bench.RunCalendar, "fax_default", lambda **kw: clock)
    monkeypatch.setattr(bench, "load_fax_v03_design", lambda: {})
    monkeypatch.setattr(bench, "build_fax_v03_multi_season_portfolio_document", lambda *a, **kw: document)
    monkeypatch.setattr(bench, "build_fax_v03_portfolio_document", lambda *a, **kw: synthetic_document(clock))
    db = tmp_path / "multi.sqlite"
    config = dict(players=72, seed=802, db_path=db, verbose=False, planned_seasons=2)
    first = bench.run_benchmark(**config, target_ordinal=10, verify_reopen_restore=False)
    assert first["schema_version"] == "fax_v03_multi_season_benchmark.v4"
    assert first["config"]["owned_editions"] == 5
    assert first["config"]["planned_seasons"] == 2 and first["config"]["chronological_closure"]
    assert "finals" not in first
    saved_first, future = first["finals_reservations"]
    assert saved_first["confirmed"] and saved_first["season_index"] == 0
    assert future["status"] == "planned" and future["season_index"] == 1
    assert first["sporting_counts"]["finals_matches_played"] == 15
    with pytest.raises(ValueError, match="frozen Saved career"):
        bench.run_benchmark(**{**config, "planned_seasons": 1}, target_ordinal=10, verify_reopen_restore=False)
    cutoff = bench.run_benchmark(**config, target_ordinal=66, verify_reopen_restore=False)
    assert cutoff["finals_reservations"] == first["finals_reservations"]
    assert cutoff["sporting_counts"]["ordinary_editions_confirmed"] == 3
    assert cutoff["sporting_counts"]["finals_matches_played"] == 15
    assert [row["season_index"] for row in cutoff["session_by_season"]] == [0, 1]
    result = bench.run_benchmark(**config, target_ordinal=67)
    assert result["finals_reservations"][0] == saved_first
    latest = result["finals_reservations"][1]
    assert latest["confirmed"] and latest["participant_count"] == 8
    assert latest["source_saved_head"] == cutoff["integrity"]["final_head_id"]
    assert not set(saved_first["played_match_ids"]) & set(latest["played_match_ids"])
    assert latest["group_match_count"] == 12 and latest["knockout_match_count"] == 3
    counts = result["sporting_counts"]
    assert counts["ordinary_editions_confirmed"] == 3
    assert counts["ordinary_matches_played"] == cutoff["sporting_counts"]["ordinary_matches_played"]
    assert counts["session_ordinary_matches_played"] == 0
    assert counts["finals_editions_drawn"] == counts["finals_editions_confirmed"] == 2
    assert counts["finals_matches_played"] == 30
    assert counts["session_finals_matches_played"] == 15
    assert counts["session_finals_editions_drawn"] == counts["session_finals_editions_confirmed"] == 1
    assert counts["total_matches_played"] == counts["persisted_matches_played"] == counts["ordinary_matches_played"] + 30
    assert result["session_by_season"][0]["season_index"] == 1
    assert result["session_by_season"][0]["finals_matches"] == 15
    assert result["integrity"]["restore_check"]["scope"] == "isolated_sqlite_backup"
    assert result["integrity"]["restore_check"]["finals_edition_id"] == latest["edition_id"]
    assert result["integrity"]["restore_check"]["target_revision_id"] == latest["source_saved_head"]
    assert result["integrity"]["restore_check"]["target_root"] == cutoff["integrity"]["final_head_root"]
    assert len(result["integrity"]["restore_check"]["restored_head_root"]) == 64
    assert result["totals"]["peak_rss_kb"] > 0
    # The detached read scope ends with decoding. A stale historical probe
    # must not silently become an ordinary live Branch match reader.
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    owner = json.loads(db.with_suffix(".meta.json").read_text())
    with (closing(bench.L5Store(db, run_id=owner["run_id"])) as store,
          closing(bench.L5Runtime.open(store, owner["run_id"], owner["branch_id"])) as live,
          closing(bench.L5Runtime(store, owner["run_id"], owner["branch_id"])) as probe):
        target = next(pair for pair in live.ancestors() if pair[0] == latest["source_saved_head"])
        probe._load_head(semantic=True, head=target)
        mid = saved_first["played_match_ids"][0]
        assert probe.closed["cp.events"].contains(probe.sink, "match:" + mid)
        assert live.match_detail(mid).match_id == mid
        assert probe._historical_decode_anchor is None and not probe._absent_matches
        with pytest.raises(G2ConflictError, match="Branch HEAD changed"):
            probe.match_detail(mid)
    resumed = bench.run_benchmark(**config, target_ordinal=67, verify_reopen_restore=False)
    assert not resumed["weeks"] and not resumed["session_by_season"]
    assert resumed["sporting_counts"]["session_finals_matches_played"] == 0
    assert resumed["finals_reservations"] == result["finals_reservations"]
    assert resumed["saved_state_digest"] == result["saved_state_digest"]
    assert resumed["integrity"]["final_head_id"] == result["integrity"]["final_head_id"]
    # Independent fresh DB, same frozen source and command sequence. No
    # checkpoint conversion or manually substituted sporting results.
    continuous = bench.run_benchmark(**{**config, "db_path": tmp_path / "continuous.sqlite"},
                                    target_ordinal=67, verify_reopen_restore=False)
    assert continuous["saved_state_digest"] == result["saved_state_digest"]
    assert continuous["integrity"]["final_head_root"] == result["integrity"]["final_head_root"]


def test_v3_one_portfolio_restarts_and_saves_next_season(tmp_path, monkeypatch):
    # Synthetic clock and portfolio only. Exercise the real two transitions.
    clock = RunCalendar(52, 1, 2030, 3)
    document = synthetic_document(clock)
    monkeypatch.setattr(bench.RunCalendar, "fax_default", lambda **kw: clock)
    monkeypatch.setattr(bench, "load_fax_v03_design", lambda: {})
    monkeypatch.setattr(bench, "build_fax_v03_portfolio_document", lambda *a, **kw: document)
    db = tmp_path / "rollover.sqlite"
    config = dict(players=72, seed=802, db_path=db, verbose=False, sport_rng_v3=True, open_next_season=True)
    with pytest.raises(ValueError, match="outside"):
        bench.run_benchmark(**config, target_ordinal=105)
    before = bench.run_benchmark(**config, target_ordinal=103)
    assert before["integrity"]["final_week"]["week"] == 52
    after = bench.run_benchmark(**config)
    integrity = after["integrity"]
    assert integrity["final_week"]["season_index"] == 2 and integrity["final_week"]["week"] == 1
    assert integrity["restore_check"]["scope"] == "isolated_sqlite_backup"
    assert after["finals"] == before["finals"]
    assert after["config"]["owned_editions"] == 3
    assert after["sporting_counts"]["finals_matches_played"] == 15
    owners = json.loads(db.with_suffix(".meta.json").read_text())
    run, branch = owners["run_id"], owners["branch_id"]
    from beta_engine.experiment_gen2.l5audit import replay_audit

    with closing(bench.L5Store(db, run_id=run)) as store:
        with closing(bench.L5Runtime.open(store, run, branch)) as rt:
            assert rt.ranking_at(103) and rt.ranking_at(104)
            from tools.rng_v3.fax_reports import _check_counts, _expected_restore

            target = after["finals"]["source_saved_head"]
            ancestors = dict(rt.ancestors())
            closing_id = before["integrity"]["final_head_id"]
            assert closing_id == rt.header["parent_revision_id"]
            for stage in (before, after):
                saved = json.loads(json.dumps(stage))
                head_id = saved["integrity"]["final_head_id"]
                head = (head_id, ancestors[head_id])
                recovery = saved["integrity"]["restore_check"]
                bound = _expected_restore(rt, head, target, ancestors[target])
                assert {key: recovery[key] for key in bound} == bound
                _check_counts(saved, dict(ordinary=bench._saved_ordinary_counts(rt, after["finals"]),
                                          finals=after["finals"]))
        from beta_engine.experiment_gen2.l5audit import audit_checkpoint
        from tools.rng_v3.fax_logs import inspect_logs

        checkpoint = audit_checkpoint(store, run, integrity["final_head_id"], integrity["final_head_root"])
        counts = after["sporting_counts"]
        logs = inspect_logs(store, run, dict(
            head=integrity["final_head_id"], root=integrity["final_head_root"],
            checkpoint=checkpoint, finals=after["finals"],
            ordinary=(2, 2, counts["ordinary_matches_played"]),
        ))
        assert logs["matches"] == counts["persisted_matches_played"]
        assert logs["timeline_events"] == logs["stamina_transitions"] >= logs["rallies"] > 0
        assert replay_audit(store, run, branch, from_anchor=False)["head"] == integrity["final_head_id"]
