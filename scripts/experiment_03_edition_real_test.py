"""Round 6 actual MatchEngine/terminal/award differential, no DB claim.

Run in the unmodified common baseline worktree. Candidate is only the
Round 6 function extracted from its committed experimental source.
"""
import inspect
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from beta_engine.application.canonical_knockout_feeders import freeze_knockout_feeder_plan
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments import calendar_tour as tour
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding, NativeCanonicalRoundSchedule,
    NativeCanonicalTournamentResult, canonical_announcement_week,
    completed_canonical_result, saved_ranked_point_table,
)
from tests.application.test_canonical_knockout_feeders import (
    fax_source, ranking, played, fax_inputs,
)

pytestmark = pytest.mark.smoke


def make_terminal(source, ranking):
    clock = RunCalendar(61, 37, 2000, 50)
    week = RunWeekPosition(calendar=clock, season_index=0, week=4)
    announcement = RunWeekPosition(calendar=clock, season_index=0, week=3)
    original = next(e for e in source[0].events if e.main_draw_size == 24)
    event = original.model_copy(update={
        "ranking_status": type(original.ranking_status)("ranked"),
        "duration_in_season_weeks": 1,
        "season_week": 4, "start_season_week": 4, "end_season_week": 4,
        "calendar_year": week.calendar_position.calendar_year,
        "year_week": week.calendar_position.year_week,
        "event_level_overrides": {
            **original.event_level_overrides,
            "native_announcement_week": announcement.model_dump(mode="json"),
        },
        "ranking_points_table": {
            **original.ranking_points_table, "qualification_winner": 17,
            "qualification_final": 11, "qualification_semifinal": 3,
        },
    })
    inputs = fax_inputs.in_memory_input(event, ranking)
    draw = TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id="draw")
    plan = freeze_knockout_feeder_plan(
        source=fax_inputs.package_draw(event, inputs, draw),
        source_saved_revision_id="owned-Saved-source",
        source_saved_content_hash="3"*64, calendar=clock)
    plan, matches, batches, _, _ = played(plan)
    binding = NativeCanonicalDrawBinding.from_plan(
        plan, NativeCanonicalRoundSchedule(qualification=(1, 2), main=(4, 5, 6, 7, 8)))
    edition = tour.CalendarTourEdition(
        schema_version="calendar_tournament_edition.v4",
        edition_id=event.event_id, name=event.event_name, week=week,
        announcement_week=canonical_announcement_week(binding),
        start_slot=1, main_entrant_count=24, ranked=True,
        point_table=saved_ranked_point_table(event), validity_weeks=61,
        simulation_seed=inputs.draw_seed)
    authority = tour.CalendarEditionAuthority(
        edition=edition, created_command_id="adopt",
        created_saved_head=plan.source_saved_revision_id,
        played_saved_head=plan.source_saved_revision_id, canonical_binding=binding,
        draw=draw, draw_seed=inputs.draw_seed, draw_command_id=draw.generated_by_command_id)
    # The slot envelopes are synthetic. Accepted records are actual
    # MatchEngine outputs from the existing deterministic feeder fixture.
    slots = tuple(SimpleNamespace(
        run_id=draw.run_id, branch_id=draw.branch_id, week=week,
        source_checkpoint_fingerprint=snapshot,
        scheduled=tuple(SimpleNamespace(match_id=m.match_id, edition_id=event.event_id)
                        for m in batch),
        accepted=batch) for batch, snapshot, _ in batches)
    terminal = completed_canonical_result(authority, slots)
    assert type(terminal) is NativeCanonicalTournamentResult
    assert len(terminal.matches) == len(matches) == 35
    authority = authority.model_copy(update={"tournament_fingerprint": terminal.fingerprint})
    return authority, terminal


def test_experiment03_real_edition_conversion(fax_source, ranking, capsys):
    root = Path.cwd().resolve()
    assert Path(tour.__file__).resolve().is_relative_to(root / "src")
    # Runner copies exactly the committed Round 6 function into this file.
    namespace = dict(vars(tour))
    source = (root / "experiment03_candidate_function.txt").read_text()
    exec(compile(source, "<round6-edition-results>", "exec"), namespace)
    a, b = tour.edition_results, namespace["edition_results"]
    assert inspect.getsource(a) != source
    authority, terminal = make_terminal(fax_source, ranking)
    # Revalidate both sides independently; do not share cached ranking_awards.
    results, hashes, reads = {}, {}, {}
    original = tour.CalendarTourEdition.fingerprint
    for label, fn in (("A", a), ("B", b)):
        owner = type(authority).model_validate_json(authority.model_dump_json())
        event = type(terminal).model_validate_json(terminal.model_dump_json())
        assert "ranking_awards" not in event.__dict__
        count = 0

        def counted(self):
            nonlocal count
            count += 1
            return original.fget(self)

        with patch.object(tour.CalendarTourEdition, "fingerprint", property(counted)):
            rows = fn(owner, event)
        assert len(rows) == len(event.ranking_awards) == 36
        results[label] = tuple(row.model_dump(mode="json") for row in rows)
        hashes[label] = canonical_hash(results[label])
        reads[label] = count
        by_id = {row.player_id: row for row in rows}
        for award in event.ranking_awards:
            assert by_id[award.player_id].main_points + by_id[award.player_id].qualification_points == award.ranking_points_awarded
    assert results["A"] == results["B"] and hashes["A"] == hashes["B"]
    assert reads["A"] - reads["B"] == 35
    # Bind the tampered terminal to the authority so incomplete ledger
    # reaches the original actual_terminal check rather than a stale hash.
    incomplete = terminal.model_copy(update={"matches": terminal.matches[:-1]})
    bad_owner = authority.model_copy(update={"tournament_fingerprint": incomplete.fingerprint})
    cases = {
        "incomplete": (bad_owner, incomplete),
        "detached": (authority.model_copy(update={"tournament_fingerprint": "f"*64}), terminal),
        "wrong_schema": (authority, terminal.model_copy(update={"schema_version": "native_canonical_tournament_result.v1"})),
    }
    rejected = {}
    for label, (owner, event) in cases.items():
        errors = []
        for fn in (a, b):
            with pytest.raises(ValueError) as err:
                fn(owner, event)
            errors.append((type(err.value).__name__, str(err.value)))
        assert errors[0] == errors[1]
        rejected[label] = errors[0]
    with capsys.disabled():
        print("EXPERIMENT03_EDITION_REAL " + json.dumps({
            "matches": len(terminal.matches), "awards": len(results["A"]),
            "result_sha256": hashes, "edition_fingerprint_reads": reads,
            "terminal_sha256": terminal.fingerprint, "rejections": rejected,
            "qualification_points": sum(r["qualification_points"] for r in results["A"]),
            "main_points": sum(r["main_points"] for r in results["A"]),
        }, sort_keys=True), flush=True)
