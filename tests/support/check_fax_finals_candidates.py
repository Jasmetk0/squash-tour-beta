"""Cross-PR component diagnostic. No native adoption, signed Save or real transition."""

from types import SimpleNamespace as Record

import pytest

from beta_engine.application.calendar_tour_season_summary import native_tour_season_summary
from beta_engine.application.saved_fax_finals_draw_source import validate_saved_fax_finals_draw_source
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer, CalendarRankingWeek, calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarEditionAuthority, CalendarTourEdition, edition_results,
)
from beta_engine.domain.tournaments.canonical_knockout_feeders import freeze_knockout_feeder_plan
from beta_engine.domain.tournaments.fax_reference_player_draw import FaxReferencePlayerDraw
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding, NativeCanonicalRoundSchedule, NativeCanonicalTournamentResult,
    canonical_announcement_week, canonical_edition_plan, completed_canonical_result,
    saved_ranked_point_table,
)
from beta_engine.infrastructure.db.simulation_slot_state import load_saved_simulation_slot_component
from tests.application.test_canonical_knockout_feeders import fax_inputs, played
from tests.application.test_pre_alpha_fax_finals_race import (
    _capture, _field_params, _restore_in_empty_database, finals_db, finals_draw,
)
from tests.support.fax_finals_acceptance import check_played, check_counted, check_season_awards
from tests.support.fax_finals_lab import check_best_15
from tests.support.verify_saved_fax_finals import read_field


def _read_component(tmp_path, factory, version, projection):
    captured = _capture(factory)
    after = _restore_in_empty_database(tmp_path, captured)
    assert captured == after
    event = projection.calendar.events[-1]
    inp, draw, bracket = read_field(after, version=version, **_field_params(projection))
    component = load_saved_simulation_slot_component(after, run_id="run", branch_id="branch")
    row, = (r for r in component["draw_inputs"] if r["event_id"] == event.event_id)

    def verify(data, fingerprint=projection.content_fingerprint):
        validate_saved_fax_finals_draw_source(
            data, row, inp, event=event, calendar_content_fingerprint=fingerprint,
        )

    verify(component)
    with pytest.raises(ValueError, match="reviewed Calendar"):
        verify(component, "0" * 64)
    if inp.withdrawn_player_ids:
        older = f"vacancy-{inp.withdrawn_player_ids[0]}"
        retained = [
            r for r in component["finals_replacement_authorities"] if r["vacancy_id"] != older
        ]
        with pytest.raises(ValueError, match="accepted replacement evidence"):
            verify({**component, "finals_replacement_authorities": retained})

    source = FaxReferencePlayerDraw(
        schema_version="fax_reference_player_draw.v2",
        run_package_state_fingerprint=projection.run_package_state_fingerprint,
        calendar_projection_fingerprint=projection.fingerprint,
        source_event=event, draw_input=inp, draw=draw,
    )
    plan = freeze_knockout_feeder_plan(
        source=source, source_saved_revision_id="diagnostic-component",
        source_saved_content_hash=canonical_hash(after), calendar=RunCalendar.fax_default(),
    )
    return plan, bracket


def _test_authority(plan):
    source = plan.source
    event, inp, draw = source.source_event, source.draw_input, source.draw
    schedule = NativeCanonicalRoundSchedule(
        schema_version="native_canonical_round_schedule.v2", qualification=(), main=(2, 4, 6),
    )
    binding = NativeCanonicalDrawBinding.from_plan(plan, schedule)
    assert binding.plan(draw) == plan
    notice = canonical_announcement_week(binding)
    assert (notice.season_index, notice.week) == (0, 60)
    edition = CalendarTourEdition(
        schema_version="calendar_tournament_edition.v4", edition_id=event.event_id,
        name=event.event_name, week=RunWeekPosition(calendar=plan.calendar, season_index=0, week=61),
        announcement_week=notice, start_slot=2, main_entrant_count=8,
        ranked=True, point_table=saved_ranked_point_table(event), validity_weeks=61,
        simulation_seed=inp.draw_seed,
    )
    return CalendarEditionAuthority(
        edition=edition, created_command_id="diagnostic", created_saved_head=plan.source_saved_revision_id,
        played_saved_head=plan.source_saved_revision_id, canonical_binding=binding,
        draw=draw, draw_seed=inp.draw_seed, draw_command_id=draw.generated_by_command_id,
    )


def _terminal(plan, authority):
    _, matches, batches, _, _ = played(plan)
    assert [len(batch[0]) for batch in batches] == [4, 2, 1]
    assert len({m.match_id for m in matches}) == 7
    seen = {}
    slots = []
    for slot_no, (made, snapshot, _) in zip((2, 4, 6), batches, strict=True):
        scheduled = {
            mid: pids for mid, num, pids, _ in canonical_edition_plan(authority, seen) if num == slot_no
        }
        assert scheduled == {m.match_id: (m.result.player_a_id, m.result.player_b_id) for m in made}
        assert all(m.result.rally_log.events for m in made)
        slots.append(Record(
            accepted=made, scheduled=tuple(
                Record(edition_id=authority.edition.edition_id, match_id=m.match_id) for m in made
            ),
            run_id=authority.draw.run_id, branch_id=authority.draw.branch_id, week=authority.edition.week,
            source_checkpoint_fingerprint=snapshot,
        ))
        seen.update((m.match_id, m) for m in made)
    assert completed_canonical_result(authority, slots[:-1]) is None
    terminal = completed_canonical_result(authority, slots)
    assert terminal is not None
    restored = NativeCanonicalTournamentResult.model_validate_json(terminal.model_dump_json())
    assert restored.fingerprint == terminal.fingerprint
    assert len(restored.matches) == 7
    return restored


def _check_publication(authority, terminal, bracket, roster):
    clock = authority.edition.week.calendar
    slots = {mid: num for mid, num, _, _ in canonical_edition_plan(authority, {})}
    stages = {r.player_id: r.reached_stage for r in terminal.ranking_awards}
    results = edition_results(authority, terminal)
    expected = check_played(bracket, {
        "matches": [{
            "match_id": m.match_id, "slot": slots[m.match_id],
            "player_a_id": m.result.player_a_id, "player_b_id": m.result.player_b_id,
            "rally_count": len(m.result.rally_log.events), "winner_player_id": m.result.winner_player_id,
        } for m in terminal.matches],
        "results": [dict(row.model_dump(mode="json"), stage=stages[row.player_id]) for row in results],
    })
    assert sorted(row.main_points for row in results) == [350] * 4 + [650] * 2 + [1100, 1800]
    assert not set(expected).intersection(terminal.binding.draw_input.withdrawn_player_ids)
    players = tuple(CalendarRankingPlayer(
        player_id=pid, tie_break_token=pid, tour_entry_week=CalendarRankingWeek(season_index=0, week=1),
    ) for pid in roster)

    def publish(season, number, entries, previous=None):
        return calculate_calendar_official_ranking(
            run_id="run", branch_id="branch", run_calendar=clock,
            week=CalendarRankingWeek(season_index=season, week=number),
            policy=OfficialRankingPolicy(policy_id="diagnostic", best_n=15),
            players=players, results=entries, previous=previous,
        )

    closing = publish(0, 61, ())
    check_counted(closing.model_dump(mode="json"), bracket, {})
    with pytest.raises(ValueError, match="future leakage"):
        publish(0, 61, results)
    with pytest.raises(ValueError, match="One resolved result"):
        publish(1, 1, results + results[:1], closing)
    published = publish(1, 1, results, closing)
    followup = publish(1, 2, results, published)
    for ranking in (published, followup):
        check_counted(ranking.model_dump(mode="json"), bracket, expected)
        assert sum(row.points for row in ranking.rows) == 5600
    assert published.rows == followup.rows
    check_best_15(bracket, terminal.ranking_awards, roster=roster)
    return (closing, published), {row.player_id: row.main_points for row in results}


def _summary(authority, terminal, roster, rankings, points):
    # Synthetic boundary and receipt envelope only for exercising the pure read model.
    week = authority.edition.week
    target = RunWeekPosition(calendar=week.calendar, season_index=1, week=1)
    boundary = Record(command_id="diagnostic", completed_week=week, target_week=target,
                      public_event={"kind": "season_transition_completed"})
    receipt = Record(
        request={"command": {"action": "next-slot"}},
        result={"completed_editions": {authority.edition.edition_id: {
            "fingerprint": terminal.fingerprint, "winner_player_id": terminal.winner_player_id,
            "prepared_awards": [r.model_dump(mode="json") for r in terminal.ranking_awards],
        }}},
    )
    state = Record(run_id="run", branch_id="branch", week=target, transitions=(boundary,),
                   receipts=(receipt,), editions=(authority,), rankings=rankings,
                   fingerprint=canonical_hash(receipt.result))
    world = Record(run_id="run", branch_id="branch", players=tuple(
        Record(player_id=x, name=x, country_code="CZE") for x in roster
    ))
    summary = native_tour_season_summary(state, world, 0)
    check_season_awards({
        "state": {"editions": [authority.model_dump(mode="json")]},
        "edition_evidence": {authority.edition.edition_id: {
            "results": [row.model_dump(mode="json") for row in edition_results(authority, terminal)],
        }},
    }, summary)
    assert {p["player_id"]: p["awarded_points"] for p in summary["players"]} == points
    assert summary["editions"][0]["champion_player_id"] == terminal.winner_player_id
    assert summary["last_week_published_ranking"]["source_fingerprint"] == rankings[0].fingerprint
    assert summary["countries"][0]["awarded_points"] == 5600


def test_native_restored_field(finals_draw, finals_db, tmp_path, monkeypatch):
    version, projection, saved_input, draw, roster = finals_draw
    plan, bracket = _read_component(tmp_path, finals_db, version, projection)
    assert (plan.source.draw_input, plan.source.draw) == (saved_input, draw)
    authority = _test_authority(plan)
    # Swap the test population identifiers only. Use the existing MatchEngine harness.
    monkeypatch.setattr(fax_inputs, "PLAYERS", roster)
    terminal = _terminal(plan, authority)
    replayed = _terminal(authority.canonical_binding.plan(draw), authority)
    assert replayed.fingerprint == terminal.fingerprint
    completed = authority.model_copy(update={
        "tournament_fingerprint": terminal.fingerprint, "result_confirmed": True,
    })
    rankings, points = _check_publication(completed, terminal, bracket, roster)
    _summary(completed, terminal, roster, rankings, points)
    print("FINALS_COMPONENT", version, "withdrawn", saved_input.withdrawn_player_ids,
          "matches", len(terminal.matches), "winner", terminal.winner_player_id, "points", points,
          "total", sum(points.values()), "replay", terminal.fingerprint)


# Second path. Use real global slots and the Tour publication function. Only
# the population, pre-slot checkpoint envelope and adoption context are fixtures.
class _TestWeek(Record):
    def model_copy(self, *, update):
        return _TestWeek(**{**vars(self), **update})


def _profiles(roster, week):
    from beta_engine.domain.players.calendar_canonical_match import CalendarCanonicalPlayerSource
    from beta_engine.domain.players.health import PlayerHealthProfile
    from beta_engine.domain.players.sporting import PlayerSportingBootstrapPolicy
    from beta_engine.domain.players.sporting_bootstrap import derive_bootstrap_record
    from tests.domain.test_match_engine import _player

    sources = tuple(CalendarCanonicalPlayerSource(
        player=_player(player_id=pid, base=55 + i % 25),
        source_generation_fingerprint=canonical_hash({"diagnostic_player": pid}), potential_ability=90,
    ) for i, pid in enumerate(sorted(roster)))
    players = tuple(derive_bootstrap_record(p, PlayerSportingBootstrapPolicy()) for p in sources)
    world = Record(players=tuple(p.player for p in sources))
    lifecycle = Record(week=week, players=tuple(Record(
        player_id=p.player.player_id, age=p.player.age, status="active",
        source_generation_fingerprint=p.source_generation_fingerprint,
    ) for p in sources))
    health = tuple(PlayerHealthProfile(player_id=p.player.player_id) for p in sources)
    return players, dict(
        world=world, lifecycle=lifecycle, source=Record(records=()),
        health=Record(players=health, fingerprint=canonical_hash([p.model_dump(mode="json") for p in health])),
    )


def _freeze_and_play(authority, roster):
    from beta_engine.domain.players.calendar_native_competition import terminal_players
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalSlot, accept_slot, completed_tournaments, freeze_slot, next_schedule,
    )

    week = authority.edition.week
    state = Record(run_id="run", branch_id="branch", week=week, editions=(authority,))
    players, population = _profiles(roster, week)
    checkpoint = _TestWeek(
        events=(), players=players, played_continuations=(),
        fingerprint=canonical_hash({"test_players": [p.model_dump(mode="json") for p in players]}),
    )
    for number, count in ((2, 4), (4, 2), (6, 1)):
        assert not completed_tournaments(checkpoint.events)
        slot = freeze_slot(state, checkpoint, **population, head=authority.created_saved_head)
        assert slot.number == number and len(slot.remaining) == count
        assert slot.schema_version == "calendar_global_slot.v4" and not slot.conflicts
        assert {m.match_id for m in slot.scheduled}.isdisjoint(
            m.match_id for m in checkpoint.played_continuations
        )
        checkpoint, done = accept_slot(checkpoint, slot)
        assert len(done.accepted) == count and not done.remaining and not done.walkovers
        assert GlobalSlot.model_validate_json(done.model_dump_json()) == done
        checkpoint = checkpoint.model_copy(update={
            "played_continuations": checkpoint.played_continuations + done.accepted,
            "players": terminal_players(checkpoint.players, done.accepted),
            "fingerprint": canonical_hash({"test_slots": [s.fingerprint for s in checkpoint.events]}),
        })
    assert next_schedule(state, checkpoint) == (None, (), None)
    assert len(checkpoint.played_continuations) == 7
    terminal, = completed_tournaments(checkpoint.events, owner=state.branch_id)
    return checkpoint.events, terminal


def _cold_publication(directory, target_week):
    from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot, calculate_match, completed_tournaments
    from beta_engine.domain.tournaments.calendar_tour import CalendarTourPolicy, calculate_tour_ranking

    slots = tuple(GlobalSlot.model_validate_json((directory / f"slot-{n}.json").read_bytes()) for n in (2, 4, 6))
    assert tuple(s.number for s in slots) == (2, 4, 6)
    assert tuple(len(s.accepted) for s in slots) == (4, 2, 1)
    assert not completed_tournaments(slots[:-1])
    terminal, = completed_tournaments(slots, owner="branch")
    for slot in slots:
        assert tuple(calculate_match(slot, m) for m in slot.scheduled) == slot.accepted
    authority = CalendarEditionAuthority.model_validate_json((directory / "authority.json").read_bytes())
    assert authority.tournament_fingerprint == terminal.fingerprint and authority.result_confirmed
    assert all(s.authorities[0].execution_fingerprint == authority.execution_fingerprint for s in slots)
    previous = CalendarOfficialRankingSnapshot.model_validate_json(
        (directory / f"ranking-{target_week - 1}.json").read_bytes()
    )
    assert (previous.week.season_index, previous.week.week) == ((0, 61) if target_week == 1 else (1, 1))
    clock = authority.edition.week.calendar
    start = RunWeekPosition(calendar=clock, season_index=0, week=1)
    target = RunWeekPosition(calendar=clock, season_index=1, week=target_week)
    # This isolated Tour has no ordinary submissions. Give the twelve fictional
    # players explicit test professional status before the publication boundary.
    lifecycle = Record(policy=Record(requires_turn_pro=True), players=tuple(
        Record(player_id=p.player_id, tie_break_token=p.player_id, tour_entry_week=start)
        for p in slots[0].players
    ))
    policy = CalendarTourPolicy(effective_week=start, ranking=OfficialRankingPolicy(policy_id="diagnostic", best_n=15))
    state = Record(run_id="run", branch_id="branch", policies=(policy,), rankings=(previous,), editions=(authority,))
    checkpoint = Record(tournaments=(terminal,))
    result = calculate_tour_ranking(state, checkpoint, target=target, lifecycle=lifecycle)
    expected = {r.player_id: r for r in edition_results(authority, terminal)}
    assert len(expected) == 8
    for row in result.rows:
        award = expected.get(row.player_id)
        assert row.counted_results == ((award,) if award else ())
        assert row.points == (award.main_points if award else 0)
    assert len(result.rows) == 12 and sum(r.points for r in result.rows) == 5600
    if target_week == 2:
        assert previous.rows == result.rows
    (directory / f"ranking-{target_week}.json").write_text(result.model_dump_json(), encoding="utf-8")
    print("COLD_GLOBAL_SLOT", terminal.binding.draw_input.schema_version,
          "withdrawn", terminal.binding.draw_input.withdrawn_player_ids, "S2", target_week,
          "exact_replays", 7, "total", sum(r.points for r in result.rows), "fingerprint", terminal.fingerprint)


def test_native_global_slots_in_fresh_processes(finals_draw, finals_db, tmp_path):
    import subprocess
    import sys

    from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
    version, projection, saved_input, draw, roster = finals_draw
    plan, bracket = _read_component(tmp_path, finals_db, version, projection)
    assert (plan.source.draw_input, plan.source.draw) == (saved_input, draw)
    authority = _test_authority(plan)
    slots, terminal = _freeze_and_play(authority, roster)
    completed = authority.model_copy(update={
        "tournament_fingerprint": terminal.fingerprint, "result_confirmed": True,
    })
    rankings, points = _check_publication(completed, terminal, bracket, roster)
    _summary(completed, terminal, roster, rankings, points)
    for slot in slots:
        (tmp_path / f"slot-{slot.number}.json").write_text(slot.model_dump_json(), encoding="utf-8")
    (tmp_path / "authority.json").write_text(completed.model_dump_json(), encoding="utf-8")
    (tmp_path / "ranking-0.json").write_text(rankings[0].model_dump_json(), encoding="utf-8")
    for week in (1, 2):
        subprocess.run(
            [sys.executable, "-m", "tests.support.check_fax_finals_candidates", str(tmp_path), str(week)],
            check=True, timeout=100,
        )
        restored = CalendarOfficialRankingSnapshot.model_validate_json(
            (tmp_path / f"ranking-{week}.json").read_bytes()
        )
        assert (restored.week.season_index, restored.week.week) == (1, week)
        assert restored.rows == rankings[1].rows
        if week == 1:
            assert restored.fingerprint == rankings[1].fingerprint
    print("GLOBAL_FIELD", version, "withdrawn", saved_input.withdrawn_player_ids,
          "winner", terminal.winner_player_id, "awards", points)


if __name__ == "__main__":
    from pathlib import Path
    import sys

    if not __debug__:
        raise RuntimeError("The diagnostic requires Python assertions")
    _cold_publication(Path(sys.argv[1]), int(sys.argv[2]))
