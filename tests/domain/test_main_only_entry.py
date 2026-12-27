import pytest

from beta_engine.application.main_only_entry import MainOnlyEntryPlan, build_main_only_draw
from beta_engine.core import DeterministicRng
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.matches import MatchEngine, MatchTerminationReason, RetirementRule
from beta_engine.domain.tournaments.application_submission_authority import TournamentApplicationSubmissionAuthority
from beta_engine.domain.tournaments.canonical_knockout_topology import project_canonical_draw_nodes
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthorityBuilder
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldCapacity, TournamentEntryFieldResolver
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule, plan_knockout_run_matches
from tests.domain.test_match_engine import _player, _context
from tests.domain.test_ordinary_knockout_template import build_fixture_ranking, edition_ref, fixture_clock, make_template


def week(n):
    return RunWeekPosition(calendar=fixture_clock(), season_index=0, week=n)


def example(size=6, *, ids=None):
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
    if ids is None:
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


def play(draw, schedule, field, *, retire_first=False):
    topology = project_canonical_draw_nodes(draw=draw)
    matches = plan_knockout_run_matches(draw=draw, schedule=schedule)
    plans = {p.match_id: p for p in topology.plans}
    resolved = {"player:"+pid: _player(player_id=pid, base=76)
                for pid in field.direct_main_player_ids + field.qualification_player_ids}
    engine = MatchEngine(rng=DeterministicRng(777))
    for index, match in enumerate(matches["matches"]):
        key = match["match_id"]
        a, b = (resolved[source] for source in plans[key].participant_sources)
        context = _context(key, a, b)
        if retire_first and index == 0:
            context = context.model_copy(update={"retirement_rule": RetirementRule(
                enabled=True, retired_player_id=a.player_id, set_number=2,
            )})
        result = engine.simulate(context)
        if retire_first and index == 0:
            assert result.termination_reason == MatchTerminationReason.RETIREMENT
            assert result.winner_player_id == b.player_id
        assert result.winner_player_id in (a.player_id, b.player_id)
        resolved["winner:"+key] = resolved["player:"+result.winner_player_id]
    assert "winner:"+topology.terminal_group_id in resolved
    return len(matches["matches"]), len(topology.bye_match_ids)


@pytest.mark.pr_critical
@pytest.mark.parametrize("size,byes", [(6, 2), (13, 3), (32, 0)])
def test_ranked_single_window_draw_plays_only_real_matches(size, byes):
    args = example(size)
    output = build_main_only_draw(**args)
    assert output.active.direct_main_player_ids == tuple(f"p{i}" for i in range(1, size+1))
    assert output.active.base_field_fingerprint == output.initial.fingerprint
    assert output.active.below_qualification_cut_player_ids == (f"p{size+1}",)
    assert not output.inputs.qualifier_placeholder_ids and not output.draw.qualification_brackets
    schedule = args["plan"].schedule
    matches = plan_knockout_run_matches(draw=output.draw, schedule=schedule)
    assert matches["fingerprint"] == output.match_plan_fingerprint
    assert play(output.draw, schedule, output.active) == (size-1, byes)
    args["submissions"] = tuple(reversed(args["submissions"]))
    assert build_main_only_draw(**args) == output


@pytest.mark.pr_critical
def test_main_only_repair_does_not_split_a_single_id_into_other_players():
    # All three identifiers exist, and two alternates make either repair possible.
    args = example(ids=("a", "b", "ab", "p3", "p4", "p5", "p6", "p7"))
    args.pop("withdrawals")
    for scalar in ("ab", "", b"ab", bytearray(b"ab")):
        with pytest.raises(ValueError, match="Pre-draw withdrawal requires a collection"):
            build_main_only_draw(**args, withdrawals=scalar)

    for invalid in (("a", None), (1,), ("",), (["a"],)):
        with pytest.raises(ValueError, match="non-empty player IDs"):
            build_main_only_draw(**args, withdrawals=invalid)

    single = build_main_only_draw(**args, withdrawals=("ab",))
    assert single.active.withdrawn_player_ids == ("ab",)
    assert single.active.direct_main_player_ids == ("a", "b", "p3", "p4", "p5", "p6")
    pair = build_main_only_draw(**args, withdrawals=("a", "b"))
    assert pair.active.withdrawn_player_ids == ("a", "b")
    assert pair.active.direct_main_player_ids == ("ab", "p3", "p4", "p5", "p6", "p7")
    assert build_main_only_draw(**args, withdrawals=iter(("b", "a"))) == pair
    assert build_main_only_draw(**args, withdrawals=["a", "b", "a"]) == pair


@pytest.mark.pr_critical
@pytest.mark.parametrize("changes", [
    {"direct_main_entrants": 4, "qualification_sections": (4, 4), "qualification_seeds": 2},
    {"direct_main_entrants": 5, "main_wild_cards": 1},
    {"direct_main_entrants": 5, "other_main_reserved": 1},
    {"main_seeds": 1},
])
def test_main_only_rejects_non_direct_or_blocked_templates_before_allocation(changes):
    args = example()
    template = args["template"].model_copy(update=changes)
    plan = args["plan"].model_copy(update={"edition": edition_ref(template)})
    # An empty pool would otherwise fail later with insufficient entrants.
    args.update(template=template, plan=plan, submissions=(), withdrawals=())
    with pytest.raises(ValueError, match="MAIN_ONLY_DIRECT_FIELD_REQUIRED"):
        build_main_only_draw(**args)


@pytest.mark.pr_critical
def test_main_only_requires_the_full_physical_schedule_even_with_byes():
    args = example()
    short = KnockoutRunSchedule.on_one_week(week=week(5), main=(1, 2), qualification=())
    plan = args["plan"].model_copy(update={"schedule": short})
    with pytest.raises(ValueError, match="Schedule must cover every physical Main round"):
        build_main_only_draw(**{**args, "plan": plan})


@pytest.mark.pr_critical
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


@pytest.mark.pr_critical
@pytest.mark.parametrize("entrants,sections", [(7, [3, 4]), (5, [2, 3])])
def test_short_q_is_a_real_qualification_and_never_uses_direct_only_admission(entrants, sections):
    # Physical 4+4 sections. No artificial entrant, no change to the allocation rule.
    args = example(entrants)
    subs = args["submissions"]
    apps = tuple(row.to_entry_field_application() for row in subs)
    foreign = subs[-1].model_copy(update={"entry_window": "qualification"})
    with pytest.raises(ValueError, match="MAIN_ONLY_APPLICATION_WINDOW"):
        build_main_only_draw(**{**args, "submissions": (*subs[:-1], foreign)})
    cap = TournamentEntryFieldCapacity(main_draw_size=4, qualification_draw_size=8, qualifier_spots=2)
    field = TournamentEntryFieldResolver.build_initial(
        authority=args["ranking"], applications=apps, capacity=cap,
    )
    inputs = TournamentDrawInputAuthorityBuilder.build(
        authority=args["ranking"], field=field, field_sequence=1, command_id="short-field",
        draw_seed=1729, main_seed_count=None, qualification_seed_count=None,
        schema_version="tournament_draw_input_authority.v2",
    )
    draw = TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id="qualifying")
    assert sorted(b.bracket_size-len(b.bye_slot_indexes) for b in draw.qualification_brackets) == sections
    schedule = KnockoutRunSchedule.on_one_week(week=week(5), main=(3, 4), qualification=(1, 2))
    assert play(draw, schedule, field, retire_first=True) == (entrants+1, 8-entrants)

def _four_sections(ranking, applications):
    capacity = TournamentEntryFieldCapacity(main_draw_size=32, qualification_draw_size=32, qualifier_spots=4)
    field = TournamentEntryFieldResolver.build_initial(
        authority=ranking, applications=applications, capacity=capacity,
    )
    inputs = TournamentDrawInputAuthorityBuilder.build(
        authority=ranking, field=field, field_sequence=1, command_id="four-sections",
        draw_seed=1729, main_seed_count=None, qualification_seed_count=None,
        schema_version="tournament_draw_input_authority.v2",
    )
    return field, TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id="qualifying")


# A single 7/7/7/8 field in fast CI. The complete matrix takes about
# 100 s with the real MatchEngine and belongs in focused acceptance.
@pytest.mark.parametrize("entrants", [
    pytest.param(n, marks=pytest.mark.pr_critical if n == 29 else pytest.mark.smoke)
    for n in range(16, 33)
])
def test_four_full_or_balanced_short_sections_feed_main_32(entrants):
    # Four eight-slot sections. Use the existing balanced rule, without
    # assigning an observed historical distribution to a sporting template.
    args = example(58)
    submissions = args["submissions"][:28 + entrants]
    apps = tuple(row.to_entry_field_application() for row in submissions)
    field, draw = _four_sections(args["ranking"], apps)
    assert len(field.direct_main_player_ids) == 28
    assert len(field.qualification_player_ids) == entrants
    assert not draw.main.bye_slot_indexes
    sections = draw.qualification_brackets
    assert len(sections) == 4 and all(b.bracket_size == 8 for b in sections)
    size, extra = divmod(entrants, 4)
    actual = sorted(8 - len(b.bye_slot_indexes) for b in sections)
    assert actual == [size] * (4 - extra) + [size + 1] * extra
    assert _four_sections(args["ranking"], apps[::-1]) == (field, draw)
    schedule = KnockoutRunSchedule.on_one_week(week=week(5), main=(4, 5, 6, 7, 8), qualification=(1, 2, 3))
    assert play(draw, schedule, field, retire_first=True) == (entrants - 4 + 31, 32 - entrants)
