import pytest

from beta_engine.application.main_only_entry import MainOnlyEntryPlan, build_main_only_draw
from beta_engine.core import DeterministicRng
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.matches import MatchEngine
from beta_engine.domain.tournaments.application_submission_authority import TournamentApplicationSubmissionAuthority
from beta_engine.domain.tournaments.canonical_knockout_topology import project_canonical_draw_nodes
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule, plan_knockout_run_matches
from tests.domain.test_match_engine import _player, _context
from tests.domain.test_ordinary_knockout_template import build_fixture_ranking, edition_ref, fixture_clock, make_template

pytestmark = pytest.mark.pr_critical


def week(n):
    return RunWeekPosition(calendar=fixture_clock(), season_index=0, week=n)


def example(size=6):
    capacity = 1 << (size-1).bit_length()
    template = make_template(main_entrants=size, direct_main_entrants=size, main_byes=capacity-size,
                             main_wild_cards=0, qualification_sections=(), qualification_seeds=0,
                             main_seeds=capacity//4, template_id=f"synthetic:main-only-{size}")
    ref = edition_ref(template)
    schedule = KnockoutRunSchedule.on_one_week(
        week=week(5), main=tuple(range(1, capacity.bit_length())), qualification=(),
    )
    plan = MainOnlyEntryPlan(
        schema_version="direct-main-entry.v1", edition=ref, schedule=schedule, open_week=week(2),
        close_week=week(3), draw_week=week(4), publication=week(3), decision_slots_per_week=2,
    )
    ids = tuple(f"p{i}" for i in range(size+2))
    submissions = tuple(TournamentApplicationSubmissionAuthority(
        schema_version="tournament_application_submission_authority.v2", run_id="run", branch_id="branch",
        event_id=ref.edition_id, application_id=f"app-{pid}", player_id=pid, entry_window="main",
        submission_week=week(2+i%2), decision_slot_ordinal=1, nr_tie_break_token=pid,
        validation_authority_id=f"validation-{pid}", validation_authority_fingerprint="e"*64,
        provenance="synthetic",
    ) for i, pid in enumerate(ids))
    return dict(plan=plan, template=template, ranking=build_fixture_ranking(ref.edition_id, ids),
                submissions=submissions, withdrawals=("p0",), command_id="main-draw", draw_seed=1729)


def play(output, schedule):
    topology = project_canonical_draw_nodes(draw=output.draw)
    matches = plan_knockout_run_matches(draw=output.draw, schedule=schedule)
    assert matches["fingerprint"] == output.match_plan_fingerprint
    plans = {p.match_id: p for p in topology.plans}
    resolved = {"player:"+pid: _player(player_id=pid, base=76)
                for pid in output.active.direct_main_player_ids}
    engine = MatchEngine(rng=DeterministicRng(777))
    for match in matches["matches"]:
        key = match["match_id"]
        a, b = (resolved[source] for source in plans[key].participant_sources)
        result = engine.simulate(_context(key, a, b))
        assert result.winner_player_id in (a.player_id, b.player_id)
        resolved["winner:"+key] = resolved["player:"+result.winner_player_id]
    assert "winner:"+topology.terminal_group_id in resolved
    return len(matches["matches"]), len(topology.bye_match_ids)


@pytest.mark.parametrize("size,byes", [(6, 2), (13, 3), (32, 0)])
def test_ranked_single_window_draw_plays_only_real_matches(size, byes):
    args = example(size)
    output = build_main_only_draw(**args)
    assert output.active.direct_main_player_ids == tuple(f"p{i}" for i in range(1, size+1))
    assert output.active.base_field_fingerprint == output.initial.fingerprint
    assert output.active.below_qualification_cut_player_ids == (f"p{size+1}",)
    assert not output.inputs.qualifier_placeholder_ids and not output.draw.qualification_brackets
    assert play(output, args["plan"].schedule) == (size-1, byes)
    args["submissions"] = tuple(reversed(args["submissions"]))
    assert build_main_only_draw(**args) == output


def test_reject_wrong_window_clock_or_short_field():
    args = example()
    first, *rest = args["submissions"]
    for change in ({"submission_week": week(4)}, {"entry_window": "qualification"},
                   {"decision_slot_ordinal": 3}):
        rows = (first.model_copy(update=change), *rest)
        with pytest.raises(ValueError, match="MAIN_ONLY_APPLICATION_WINDOW"):
            build_main_only_draw(**{**args, "submissions": rows})
    with pytest.raises(ValueError, match="MAIN_ONLY_INSUFFICIENT_ENTRANTS"):
        build_main_only_draw(**{**args, "withdrawals": ("p0", "p1", "p2")})
    with pytest.raises(ValueError, match="MAIN_ONLY_PUBLICATION"):
        build_main_only_draw(**{**args, "plan": args["plan"].model_copy(update={"publication": week(2)})})
