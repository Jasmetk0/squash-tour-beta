"""Reviewed FAX points: full synthetic outcome matrix and real match component."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from beta_engine.application.fax_reference_v03_ranking_points import (
    FaxV03PointProfile, FaxV03ScheduledKnockoutPlan, build_fax_v03_point_profile,
    build_fax_v03_scheduled_knockout_plan, fax_v03_knockout_ranking_results,
)
from beta_engine.application.scheduled_knockout_results import ScheduledKnockoutResult, scheduled_knockout_ranking_rows
from beta_engine.application.season_point_awards_service import FrozenPointAwardAuthority
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer, CalendarRankingWeek, calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.canonical_knockout_topology import project_canonical_draw_nodes
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.result_authority import TournamentMatchResultAuthority, assemble_knockout_result_facts
from tests.application.test_fax_reference_v03_qualification_wild_cards import field_sources, inputs, q_authority
from tests.application.test_fax_reference_v03_round_plan import CLOCK, DESIGN, plan, snapshot
from beta_engine.domain.tournaments.scheduled_knockout_feeders import scheduled_knockout_progress
from beta_engine.domain.tournaments.calendar_global_slots import calculate_match
from beta_engine.domain.players.calendar_canonical_match import CalendarCanonicalPlayerSource
from beta_engine.domain.players.calendar_continuation_match import CalendarContinuationMatch
from beta_engine.domain.players.sporting_bootstrap import derive_bootstrap_record
from beta_engine.domain.players.sporting import PlayerSportingBootstrapPolicy
from beta_engine.domain.players.calendar_native_competition import terminal_players
from beta_engine.domain.players.health import PlayerHealthProfile
from beta_engine.domain.matches.health import EffectiveMatchHealthSnapshot, project_player_health
from beta_engine.domain.simulation_slots import CanonicalMatchInputProjectionPolicy, project_player
from tests.domain.test_match_engine import _player

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]
MAIN_LOSS = {
    2: "finalist", 4: "semifinal", 8: "quarterfinal",
    16: "round_of_16", 32: "round_of_32", 64: "round_of_64", 128: "round_of_128",
}
Q_LOSS = {2: "qualification_final", 4: "qualification_semifinal", 8: "qualification_round"}


def synthetic_result(draw, profile, week):
    """Deterministic invented winners only for the exhaustive numeric contract."""
    topology = project_canonical_draw_nodes(draw=draw)
    executable = {p.match_id: p for p in topology.plans}
    done = dict(topology.bye_winners)
    rows = []
    for bracket in (*draw.qualification_brackets, draw.main):
        for node in sorted(bracket.nodes, key=lambda n: (n.round_number, n.round_sequence)):
            if node.node_id in done:
                winner, loser = done[node.node_id], None
            else:
                players = tuple(
                    source.removeprefix("player:") if source.startswith("player:") else
                    done[source.removeprefix("winner:")]
                    for source in executable[node.node_id].participant_sources
                )
                winner, loser = sorted(players, reverse=True)
                done[node.node_id] = winner
            rows.append(TournamentMatchResultAuthority(
                match_id=node.node_id, draw_type=bracket.draw_type, round_number=node.round_number,
                bracket_position=node.round_sequence, winner_player_id=winner, loser_player_id=loser,
                scoreline="BYE" if loser is None else "11-5 11-5 11-5",
                result_fingerprint=canonical_hash({"synthetic": node.node_id, "winner": winner}),
            ))
    facts = assemble_knockout_result_facts(draw=draw, matches=tuple(rows))
    return ScheduledKnockoutResult(
        **facts.model_dump(), run_id=draw.run_id, branch_id=draw.branch_id, event_id=draw.event_id,
        completed_week=week, source_plan_fingerprint=canonical_hash(
            {"synthetic_draw": draw.fingerprint, "profile": profile.fingerprint}
        ),
    )


def independently_expected(draw, result, row):
    """Direct reference arithmetic, independent of production stage helpers."""
    main = DESIGN["main_ranking_points"][row["main_points_profile"]]
    q = DESIGN["qualification_ranking_points"][row["qualification_points_profile"]]
    expected = {p.player_id: [0, 0] for p in result.players}
    by_id = {m.match_id: m for m in result.matches}
    won_main = {m.winner_player_id for m in result.matches if m.draw_type == "main" and m.scoreline != "BYE"}
    first_main = main[MAIN_LOSS[draw.main.bracket_size]]
    for bracket in (*draw.qualification_brackets, draw.main):
        for node in bracket.nodes:
            match = by_id[node.node_id]
            remaining = bracket.bracket_size >> (node.round_number - 1)
            if bracket.draw_type == "qualification":
                expected[match.loser_player_id][0] = q[Q_LOSS[remaining]]
                if remaining == 2:
                    expected[match.winner_player_id][0] = q["qualification_winner"]
            elif match.loser_player_id is not None:
                loser = match.loser_player_id
                expected[loser][1] = main[MAIN_LOSS[remaining]] if loser in won_main else first_main
                if remaining == 2:
                    expected[match.winner_player_id][1] = main["champion"]
    return {p: tuple(points) for p, points in expected.items()}


@pytest.mark.parametrize("index", range(len(DESIGN["editions"])), ids=[r["id"] for r in DESIGN["editions"]])
def test_every_reviewed_edition_exact_candidate_points(plan, snapshot, index):
    row = DESIGN["editions"][index]
    sched = plan.ordinary[index]
    ranking, field, mwc = field_sources(row, snapshot)
    committed = inputs(ranking, field, mwc, q_authority(field, mwc))
    draw = TournamentDrawAuthorityBuilder.build(draw_input=committed, command_id="draw")
    profile = build_fax_v03_point_profile(design=DESIGN, event_id=draw.event_id)
    assert FaxV03PointProfile.model_validate_json(profile.model_dump_json()) == profile
    assert profile.capacity == committed.capacity
    assert profile.main_seeds == committed.main_seed_count
    assert dict(profile.qualification_points)["qualification_winner"] < min(dict(profile.main_points).values())
    result = synthetic_result(draw, profile, sched.schedule.main[-1].week)
    ranking_rows = scheduled_knockout_ranking_rows(
        result=result, clock=CLOCK, draw_seed=committed.draw_seed,
        point_authority=FrozenPointAwardAuthority(
            ranking_status="ranked", point_distribution=profile.distribution,
            point_distribution_source="fax_reference_v03.reviewed_point_profiles.v1",
        ),
    )
    assert len(result.matches) == row["main_match_count"] + row["qualification_match_count"] + row["main_byes"]
    assert sum(m.scoreline == "BYE" for m in result.matches) == row["main_byes"]
    assert len(ranking_rows) == row["main_draw_size"] + row["qualification_draw_size"] - row["qualifier_spots"]
    assert {r.player_id: (r.qualification_points, r.main_points) for r in ranking_rows} == independently_expected(draw, result, row)
    assert all(r.edition_id == draw.event_id and r.validity_weeks == 61 for r in ranking_rows)
    assert all(r.first_publication_week.week == sched.schedule.main[-1].week.week + 1 for r in ranking_rows)



def play_fax_component(p, ids):
    """Use real shared MatchEngine and frozen round snapshots, without a Saved database.

    Kept in this candidate test to avoid altering the concurrently relocated
    generic scheduled ATP test driver in the Gen II consolidation.
    """
    profiles = {
        pid: CalendarCanonicalPlayerSource(
            player=_player(player_id=pid, base=55 + i % 25),
            source_generation_fingerprint=f"explicit-test-{pid}", potential_ability=90,
        ) for i, pid in enumerate(ids)
    }
    roster = tuple(derive_bootstrap_record(v, PlayerSportingBootstrapPolicy()) for v in profiles.values())
    matches, positions, batches = (), {}, []
    for current in (*p.schedule.qualification, *p.schedule.main):
        _, due = scheduled_knockout_progress(plan=p, matches=matches, positions=positions, current=current)
        assert due
        snapshot = canonical_hash({
            "plan": p.fingerprint, "position": current.model_dump(mode="json"),
            "players": [r.model_dump(mode="json") for r in roster],
            "accepted": [m.fingerprint for m in matches],
        })
        slot = SimpleNamespace(
            run_id=p.draw.run_id, branch_id=p.draw.branch_id, week=current.week,
            players=roster, snapshot_fingerprint=snapshot, source_health_fingerprint="c"*64,
        )
        records = {r.player_id: r for r in roster}
        made = []
        for ready in due:
            projections = []
            for pid in ready.player_ids:
                bio = profiles[pid]
                projections.append(project_player(
                    records[pid], source_sporting_fingerprint=snapshot,
                    policy=CanonicalMatchInputProjectionPolicy(),
                    profile_source_fingerprint=bio.source_generation_fingerprint,
                    profile_provenance="Explicit FAX component test population",
                    age=bio.player.age, name=bio.player.name, nationality=bio.player.nationality,
                    play_style=bio.player.play_style, archetype=bio.player.archetype,
                    hidden_career_traits=bio.player.hidden_career_traits,
                ))
            item = SimpleNamespace(
                match_id=ready.match_id, seed=ready.seed, sequence=len(matches)+len(made)+1,
                source_saved_head=p.source_saved_revision_id, projections=tuple(projections),
                health=EffectiveMatchHealthSnapshot(player_profiles=tuple(
                    project_player_health(PlayerHealthProfile(player_id=pid)) for pid in ready.player_ids
                )),
            )
            made.append(calculate_match(slot, item))
        assert terminal_players(roster, made) == terminal_players(roster, tuple(reversed(made)))
        roster = terminal_players(roster, made)
        matches += tuple(made)
        positions.update({m.match_id: current for m in made})
        batches.append((current, tuple(made)))
        if current == p.schedule.qualification[-1]:
            p = FaxV03ScheduledKnockoutPlan.model_validate_json(p.model_dump_json())
            matches = tuple(CalendarContinuationMatch.model_validate_json(m.model_dump_json()) for m in matches)
    return p, matches, positions, batches


@pytest.fixture(scope="module")
def played_fax(snapshot):
    # G01 crosses W3->W4 and includes 16 Main BYEs; exercise actual QWC draw.
    row = next(r for r in DESIGN["editions"] if r["id"] == "G01")
    ranking, field, main = field_sources(row, snapshot)
    p = build_fax_v03_scheduled_knockout_plan(
        design=DESIGN, calendar=CLOCK, target_season_index=1, ranking=ranking, field=field,
        field_sequence=1, main_wild_cards=main, qualification_wild_cards=q_authority(field, main),
        input_command_id="input", draw_command_id="draw", draw_seed=555,
        source_saved_revision_id="synthetic-component-source", source_saved_content_hash="a"*64,
    )
    ids = tuple(sorted({*p.draw_input.direct_main_player_ids, *p.draw_input.wild_card_player_ids,
                        *p.draw_input.qualification_player_ids}))
    return row, ids, play_fax_component(p, ids)


def project(p, matches, positions, **kwargs):
    args = dict(plan=p, expected_plan_fingerprint=p.fingerprint, matches=matches, positions=positions)
    args.update(kwargs)
    return fax_v03_knockout_ranking_results(**args)


def test_real_cross_week_qwc_result_and_next_week_candidate(played_fax):
    row, ids, (p, matches, positions, _) = played_fax
    assert p.schedule.qualification[0].week.week == 3 and p.schedule.main[-1].week.week == 4
    assert len(matches) == 65 and all(m.result.rally_log.events for m in matches)
    assert len(p.draw_input.qualification_wild_card_player_ids) == 4
    assert FaxV03ScheduledKnockoutPlan.model_validate_json(p.model_dump_json()) == p
    result, rows = project(p, matches, positions)
    assert len(rows) == len(ids) == 66 and len(result.matches) == 81
    assert {r.player_id: (r.qualification_points, r.main_points) for r in rows} == independently_expected(p.draw, result, row)
    assert result.completed_week.week == 4
    assert all(r.first_publication_week.week == 5 and r.validity_weeks == 61 for r in rows)
    assert project(p, tuple(reversed(matches)), positions) == (result, rows)
    def candidate(season, week, results):
        return calculate_calendar_official_ranking(
            run_id=p.draw.run_id, branch_id=p.draw.branch_id, run_calendar=CLOCK,
            week=CalendarRankingWeek(season_index=season, week=week),
            policy=OfficialRankingPolicy(policy_id="reviewed-fax-component", best_n=15),
            players=tuple(CalendarRankingPlayer(
                player_id=pid, tie_break_token=pid,
                tour_entry_week=CalendarRankingWeek(season_index=1, week=1),
            ) for pid in ids), results=results,
        )
    with pytest.raises(ValueError, match="future leakage"):
        candidate(1, 4, rows)
    ranked = candidate(1, 5, rows)
    assert {r.player_id: r.points for r in ranked.rows} == {r.player_id: r.points for r in rows}
    assert all(len(r.counted_results) == 1 for r in ranked.rows if r.points)
    assert any(r.points for r in candidate(2, 4, rows).rows)
    assert all(r.points == 0 for r in candidate(2, 5, rows).rows)
    with pytest.raises(ValueError):
        candidate(1, 5, rows + rows)


@pytest.mark.parametrize("fault", ["plan_hash", "changed_profile", "missing_match", "wrong_slot", "stale_seed", "duplicate"])
def test_real_result_fails_closed(played_fax, fault):
    _, _, (p, matches, positions, _) = played_fax
    with pytest.raises(ValueError):
        if fault == "plan_hash":
            project(p, matches, positions, expected_plan_fingerprint="0"*64)
        elif fault == "changed_profile":
            modified = p.profile.model_copy(update={"main_points": (("champion", 999999), *p.profile.main_points[1:])})
            project(p.model_copy(update={"profile": modified}), matches, positions)
        elif fault == "missing_match":
            project(p, matches[:-1], {k:v for k,v in positions.items() if k != matches[-1].match_id})
        elif fault == "wrong_slot":
            project(p, matches, {**positions, matches[0].match_id: p.schedule.qualification[1]})
        elif fault == "stale_seed":
            project(p, (matches[0].model_copy(update={"seed": matches[0].seed+1}), *matches[1:]), positions)
        else:
            project(p, (*matches, matches[0]), positions)


def test_source_point_edit_rejected():
    design = deepcopy(DESIGN)
    design["main_ranking_points"]["G-48"]["champion"] += 1
    with pytest.raises(ValueError, match="Unreviewed"):
        build_fax_v03_point_profile(design=design, event_id="FAX-V03-G01")


def test_qualification_bonus_cannot_equal_main_first_round():
    p = build_fax_v03_point_profile(design=DESIGN, event_id="FAX-V03-G01")
    data = p.model_dump(mode="python")
    data["qualification_points"] = tuple(sorted({
        **dict(p.qualification_points), "qualification_winner": min(dict(p.main_points).values()),
    }.items()))
    with pytest.raises(ValueError, match="below first Main"):
        FaxV03PointProfile.model_validate(data)
