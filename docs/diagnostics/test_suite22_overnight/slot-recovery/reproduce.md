# Reproduce the played-command conflict after a terminal walkover

This optional diagnostic runs in a fresh private Git export. It appends a parameterized probe in that export only. The first parameter verifies the actual legacy geometry, ranking awards, stored Draw Input and W/O. The second repeats the full setup independently and submits a played-match command for the same final. Both parameters call the candidate's existing terminal W/O test with their own temporary directory.

At the tested pin, expect **one pass and one failure**. The executor reads `engine_input` from a `TournamentWalkoverAuthority` before reaching its conflict guard. The probe requires the correct conflict, so the defect stays visible and pytest exits with status 1. The checks around the call cover the current connection's SQLite change counter, pending ORM state and replay. No production source is changed.

Use Bash at the repository root with the tested Git commit available and a Python 3.11 environment matching `.github/requirements/fast-ci-linux.lock.txt`. The command prints the new private directory and leaves it for inspection. It never accepts a path to an existing career. The source checks detect drift before collection.

```bash
(
    set -euo pipefail
    pin=73d04b342fb6c12a924b3583e5d0ae8b8287b226
    test_file=tests/application/test_authoritative_simulation_stabilization.py
    sandbox=$(mktemp -d)
    printf 'Private diagnostic directory %s\n' "$sandbox"
    mkdir "$sandbox/tree" "$sandbox/tmp" "$sandbox/cache" "$sandbox/home"
    git archive --format=tar "$pin" -- src tests pyproject.toml \
        config/points/mvp_points.json config/balance/entry_tuning.json |
        tar -xf - -C "$sandbox/tree"
    cd "$sandbox/tree"
    printf '%s  %s\n' 890e81c146a07597fd35a6a47b63085fe597442aa2619a7f182af1b52907e913 "$test_file" | sha256sum --check
    printf '\n\n' >> "$test_file"
    cat >> "$test_file" <<'PROBE'
@pytest.mark.parametrize("play", [False, True], ids=("metadata", "conflict"))
def test_probe_reopened_walkover(tmp_path, play):
    import sqlite3

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from beta_engine.infrastructure.db.tournament_draw_authority import (
        TournamentDrawAuthorityStore,
    )
    from beta_engine.infrastructure.db.tournament_draw_input_authority import (
        TournamentDrawInputAuthorityStore,
    )

    test_terminal_walkover_closes_canonical_tournament_with_stage_points(tmp_path)
    root = tmp_path / "walkover-close"
    calendar = json.loads((root / "source" / "calendars.json").read_bytes())
    (event,) = calendar["calendars_by_season"]["2000/2001"]["events"]
    assert (event["main_draw_size"], event["qualification_draw_size"]) == (8, 4)
    assert event["seeds_count"] == 4
    assert event["prize_money"] == 100000
    assert event["prize_money_table"] == {}
    path = (root / "state.sqlite").resolve(strict=True)
    assert path.is_relative_to(tmp_path.resolve())
    uri = path.as_uri() + "?mode=rw"
    engine = create_engine("sqlite://", creator=lambda: sqlite3.connect(uri, uri=True))
    try:
        with Session(engine) as session:
            owner = {"run_id": "run", "branch_id": "branch"}
            (source,) = OwnedTournamentRankingSourceStore(session).history(**owner)
            week = source.binding.completed_week
            assert (week.season_index, week.week) == (0, 2)
            assert source.binding.event_id == event["event_id"]
            assert (
                source.canonical_prize_awards.configuration_status == "not_configured"
            )
            scope = {**owner, "event_id": source.binding.event_id}
            committed = TournamentDrawInputAuthorityStore(session).get(**scope)
            draw = TournamentDrawAuthorityStore(session).get(**scope)
            assert committed.schema_version == "tournament_draw_input_authority.v2"
            assert committed.draw_seed == 1802
            assert committed.main_seed_player_ids == ("P1",)
            assert draw.main.seed_positions == ((1, 1),)
            assert draw.draw_input_fingerprint == committed.fingerprint != "d" * 64
            assert tuple(s.player_id for s in draw.main.slots) == (
                "P1",
                "P4",
                "P2",
                "P7",
            )
            assert {
                a.reached_stage: a.ranking_points_awarded
                for a in source.canonical_awards.awards
                if a.reached_stage in {"champion", "finalist"}
            } == {
                "champion": 100,
                "finalist": 60,
            }
            rows = session.scalars(select(SimulationEventGroupModel)).all()
            by_id = {r.match_id: r for r in rows}
            assert len(rows) == 3 and set(by_id) == {n.node_id for n in draw.main.nodes}
            (final,) = [node for node in draw.main.nodes if node.round_number == 2]
            row = by_id[final.node_id]
            slot = session.get(
                SimulationSlotModel, ("run", "branch", week.ordinal, row.slot_id)
            )
            executor = AuthoritativeSlotMatchExecutor(session)
            stored = executor._load_group(row)
            assert slot.status == "complete"
            assert (
                type(stored.authoritative_input).__name__
                == "TournamentWalkoverAuthority"
            )
            assert stored.result.scoreline == "W/O"
            if not play:
                return
            a, b = (
                executor._load_group(
                    by_id[ref.removeprefix("winner:")]
                ).result.winner_player_id
                for ref in (final.source_top, final.source_bottom)
            )
            assert {a, b} == {
                stored.result.winner_player_id,
                stored.result.loser_player_id,
            }
            plan = executor._load_plan(slot)
            connection = session.connection()
            before = connection.exec_driver_sql("SELECT total_changes()").scalar_one()
            try:
                with pytest.raises(ValueError, match="conflicts"):
                    executor.execute_match_group(
                        **scope,
                        week=week,
                        slot_id=row.slot_id,
                        group_id=row.group_id,
                        match_id=final.node_id,
                        player_a_id=a,
                        player_b_id=b,
                        seed=999,
                        expected_slot_start_fingerprint=plan.slot_start_fingerprint,
                    )
            finally:
                assert not (session.new or session.dirty or session.deleted)
                assert (
                    connection.exec_driver_sql("SELECT total_changes()").scalar_one()
                    == before
                )
                session.expire_all()
                replay = executor.replay(
                    **owner, week=week, slot_id=row.slot_id, group_id=row.group_id
                )
                assert replay.result_fingerprint == stored.result_fingerprint
                assert replay.effects == ()
    finally:
        engine.dispose()
PROBE
    printf '%s  %s\n' e324bc1712849b13fda7ba15a3fea05926b0006a522b04fcf4139ef850457055 "$test_file" | sha256sum --check
    export HOME="$sandbox/home" TMPDIR="$sandbox/tmp" XDG_CACHE_HOME="$sandbox/cache"
    export PYTHONPATH=src:. PYTHONNOUSERSITE=1 PYTHONHASHSEED=0
    python -B -m pytest -o addopts= -p no:cacheprovider --tb=short --color=no -q \
        "$test_file::test_probe_reopened_walkover[metadata]" \
        "$test_file::test_probe_reopened_walkover[conflict]"
)
```
