"""Stateless FAX field/Draw and feeder probes on an L5 cohort. No Tour writes."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.calendar_tour_service import CalendarTourCommand
from beta_engine.application.native_canonical_ranked_awards import prepare_native_canonical_ranked_awards
from beta_engine.application.pre_alpha_fax_acceptance_calendar_source import PreAlphaFaxAcceptanceCalendarSource
from beta_engine.application.season_calendar_service import SeasonCalendarService
from beta_engine.application.season_category_points_service import SeasonCategoryPointsService
from beta_engine.application.tournament_templates_service import TournamentTemplatesConfigService
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.matches.health import EffectiveMatchHealthSnapshot, project_player_health
from beta_engine.domain.players.calendar_native_competition import native_projections, terminal_players
from beta_engine.domain.players.calendar_native_ranking_bridge import calculate_native_ranking_from_signed_lifecycle
from beta_engine.domain.rankings.calendar_official import CalendarRankingResult, CalendarRankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_global_slots import calculate_match
from beta_engine.domain.tournaments.canonical_knockout_feeders import (
    freeze_knockout_feeder_plan,
    project_knockout_progress,
)
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthorityBuilder,
    requires_padded_qualification_sections,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryApplication, TournamentEntryFieldResolver
from beta_engine.domain.tournaments.fax_reference_player_draw import FaxReferencePlayerDraw, fax_reference_entry_capacity
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthorityBuilder
from beta_engine.infrastructure.db.player_lifecycle_state import _parse_lifecycle_json
from beta_engine.infrastructure.db.run_prospect_source_state import RunProspectSourceSnapshot

# #2075, 066b4fc8, tests/api/fax_reference_points.py. Disposable fixture only.
Q_POINTS = {
    "GOLD": (40, 20, 10, 5),
    "PLATINUM": (70, 35, 18, 9),
}
KEYS = ("qualification_winner", "qualification_final", "qualification_semifinal", "qualification_round")
SEASON = "2000/2001"


def calendar_copy():
    """Generate the real 80-Edition test geometry with isolated Category inputs."""
    from tests.infrastructure.test_fax_reference_player_draw import copied_state

    templates = TournamentTemplatesConfigService(config_path=Path("config/tournament_templates/mvp_templates.json"))
    with TemporaryDirectory() as folder:
        points = SeasonCategoryPointsService(templates, registry_path=Path(folder) / "points.json")
        baseline = {r.category: r.ranking_points_table for r in points.initialize(SEASON).categories}
        for category, values in Q_POINTS.items():
            assert not set(KEYS).intersection(baseline[category])
            points.update(SEASON, category, {**baseline[category], **dict(zip(KEYS, values, strict=True))})
        source = PreAlphaFaxAcceptanceCalendarSource(
            templates, SeasonCalendarService(template_service=templates, category_points_service=points))
        document = source.build_document(SEASON)
    return CalendarPackageRunAdapter.project_calendar(copied_state(document), package_id=document.package_id)


def events(copy):
    selected = [e for e in copy.calendar.events if e.season_week == 13]
    assert [e.event_id for e in selected] == ["FAX-ACCEPT-WT-017", "FAX-ACCEPT-WT-018"]
    return selected


def bind(event, snapshot, clock):
    return TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id="run", branch_id="branch", event_id=event.event_id,
        ranking_week=RunWeekPosition(calendar=clock, season_index=0, week=snapshot.week.week),
        ranking_snapshot=snapshot, adopted_by_command_id="diagnostic-rank-" + event.event_id,
    )


def applications(event, ranked, *, main_only=False):
    # Synthetic eligibility, no AI/Turn Pro claim. The highest-ranked applicant
    # only enters during Q for W13. The W20 control has Main applications only.
    return tuple(TournamentEntryApplication(
        run_id="run", branch_id="branch", event_id=event.event_id,
        application_id=f"{event.event_id}:{pid}", player_id=pid,
        entry_window="qualification" if not main_only and index == 0 else "main",
        decision_slot_ordinal=14 if main_only else (8 if index == 0 else 7), nr_tie_break_token="test-" + pid,
    ) for index, pid in enumerate(ranked))


def field_for(event, binding, applicants):
    return TournamentEntryFieldResolver.build_initial(
        authority=binding, applications=applicants, capacity=fax_reference_entry_capacity(event))


def draw_input(binding, field):
    wc = TournamentWildCardAuthorityBuilder.build(
        field=field, field_sequence=1, command_id="diagnostic-wc-" + field.event_id,
        original_wild_card_player_ids=field.below_qualification_cut_player_ids[:field.capacity.wild_card_slots],
    )
    return TournamentDrawInputAuthorityBuilder.build(
        authority=binding, field=field, field_sequence=1, command_id="diagnostic-input-" + field.event_id,
        draw_seed=200001, main_seed_count=None, qualification_seed_count=None,
        schema_version=("tournament_draw_input_authority.v12" if requires_padded_qualification_sections(field.capacity)
                        else "tournament_draw_input_authority.v3"), wild_card_authority=wc,
    )


def resolve(event, binding, ranked):
    assert binding.ranking_week.week == event.season_week - 6 == 7
    applicants = applications(event, ranked)
    field = field_for(event, binding, applicants)
    cut = event.main_draw_size - event.qualifier_spots - event.wild_cards
    q = event.qualification_draw_size
    assert list(field.direct_main_player_ids) == ranked[1:cut + 1]
    assert list(field.qualification_player_ids) == ranked[:1] + ranked[cut + 1:cut + q]
    assert list(field.below_qualification_cut_player_ids) == ranked[cut + q:]
    assert field == field_for(event, binding, reversed(applicants))
    return field


def project_draw(copy, event, binding, ranked, newer):
    field = resolve(event, binding, ranked)
    # Negative control: demonstrate an actual difference at the cut, not
    # merely a different date or hash. A mixed publication must be rejected.
    wrong = field_for(event, newer, applications(event, ranked))
    changed = set(wrong.direct_main_player_ids) - set(field.direct_main_player_ids)
    assert changed
    try:
        draw_input(newer, field)
    except ValueError as exc:
        assert "not bound to the supplied ranking authority" in str(exc)
    else:
        raise AssertionError("Draw accepted a different ranking than its field")
    inputs = draw_input(binding, field)
    assert inputs.ranking_snapshot_fingerprint == binding.ranking_snapshot.fingerprint
    assert inputs.main_seed_player_ids == field.direct_main_player_ids[:8]
    assert inputs.qualification_seed_player_ids[0] == ranked[0]
    assert inputs.wild_card_player_ids == field.below_qualification_cut_player_ids[:2]
    draw = TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id="diagnostic-draw-" + event.event_id)
    source = FaxReferencePlayerDraw(
        run_package_state_fingerprint=copy.run_package_state_fingerprint,
        calendar_projection_fingerprint=copy.fingerprint, source_event=event, draw_input=inputs, draw=draw)
    return source, {"field": field.fingerprint, "draw": draw.fingerprint, "changed_if_reranked": len(changed),
                    "direct": len(inputs.direct_main_player_ids), "wc": len(inputs.wild_card_player_ids),
                    "q": len(inputs.qualification_player_ids), "reserves_after_wc": len(field.below_qualification_cut_player_ids) - 2,
                    "main_byes": len(draw.main.bye_slot_indexes),
                    "q_byes": sum(len(b.bye_slot_indexes) for b in draw.qualification_brackets)}


def score_check(plan, by_id, awards):
    """Independent §15.4 check on these complete knockouts, all matches played.

    Use the physical round and actual winners, without the award service's
    stage selector. Restart the win count for Main, even after a Q victory.
    """
    table = plan.source.source_event.ranking_points_table
    main, qualification, adjustments = {}, {}, []
    bye_nodes = dict(plan.topology.bye_winners)
    nominal = 0
    for bracket in (*plan.source.draw.qualification_brackets, plan.source.draw.main):
        if bracket.draw_type == "main":
            scores = main
            stages = ["round_of_32", "round_of_16", "quarterfinal", "semifinal", "finalist"]
            winner_stage = "champion"
        else:
            scores = qualification
            stages = ["qualification_round", "qualification_semifinal", "qualification_final"]
            stages = stages[-(bracket.bracket_size.bit_length() - 1):]
            winner_stage = "qualification_winner"
        assert 2 ** len(stages) == bracket.bracket_size
        won, byes = set(), set()
        for node in sorted(bracket.nodes, key=lambda n: (n.round_number, n.round_sequence)):
            if node.node_id in bye_nodes:
                byes.add(bye_nodes[node.node_id])
                continue
            result = by_id[node.node_id].result
            loser, winner = result.loser_player_id, result.winner_player_id
            stage = stages[node.round_number - 1]
            earned = stages[0] if loser in byes and loser not in won else stage
            assert loser not in scores
            scores[loser] = table[earned]
            nominal += table[stage]
            if earned != stage:
                adjustments.append({"player": loser, "match": node.node_id, "draw": bracket.draw_type,
                                    "reached": stage, "earned": earned, "difference": table[stage] - table[earned]})
            won.add(winner)
            if node.round_number == len(stages):
                assert winner not in scores
                scores[winner] = table[winner_stage]
                nominal += table[winner_stage]
    assert set(awards) == set(main) | set(qualification)
    assert len(set(main) & set(qualification)) == 4
    for pid, row in awards.items():
        assert row.ranking_points_awarded == main.get(pid, 0) + qualification.get(pid, 0)
        if pid in main and pid in qualification:
            assert row.qualification_points_awarded == qualification[pid]
    total = sum(row.ranking_points_awarded for row in awards.values())
    assert total == nominal - sum(a["difference"] for a in adjustments)
    return {"by_physical_round": nominal, "points": total, "bye_adjustments": adjustments}


def play_projection(rt, source, *, reverse=False):
    """Use a separate test-only source, never synthesize an L5 Saved Draw."""
    assert source.source_event.season_week == rt.cp.week.week == 13
    # Deliberately namespaced component-test identity. The real L5 revision
    # supplies the W13 athletes, not the package, ranking binding or draw.
    plan = freeze_knockout_feeder_plan(
        source=source, source_saved_revision_id="diagnostic-only-" + source.fingerprint,
        source_saved_content_hash=source.fingerprint, calendar=rt.clock)
    roster = rt.cp.players
    health = {p.player_id: p for p in rt.health.players}
    life = rt.lifecycle[rt.cp.week.ordinal]
    prospects = rt.source.for_week(rt.cp.week.ordinal) if rt.source is not None else SimpleNamespace(records=())
    matches = ()
    while True:
        progress = project_knockout_progress(plan=plan, matches=matches)
        if not progress.ready_matches:
            break
        ready = progress.ready_matches
        players = [pid for r in ready for pid in r.player_ids]
        assert len(set(players)) == len(players)
        snapshot = canonical_hash({"plan": plan.fingerprint, "head": rt.head_root,
                                   "players": [p.model_dump(mode="json") for p in roster],
                                   "accepted": [m.fingerprint for m in matches]})
        baseline = SimpleNamespace(players=roster, fingerprint=snapshot)
        slot = SimpleNamespace(run_id=rt.run_id, branch_id=rt.branch_id, week=rt.cp.week, players=roster,
                               snapshot_fingerprint=snapshot, source_health_fingerprint=rt.health.fingerprint)
        batch = []
        tasks = list(enumerate(ready, len(matches) + 1))
        for sequence, item in (reversed(tasks) if reverse else tasks):
            medical = EffectiveMatchHealthSnapshot(
                player_profiles=tuple(project_player_health(health[pid]) for pid in item.player_ids))
            assert not any(p.numeric_calibration_required for p in medical.player_profiles)
            match = SimpleNamespace(
                match_id=item.match_id, sequence=sequence, seed=item.seed, health=medical,
                source_saved_head=plan.source_saved_revision_id,
                projections=native_projections(baseline, rt.world, life, prospects, item.player_ids))
            batch.append(calculate_match(slot, match))
        batch.sort(key=lambda m: m.sequence)
        roster = terminal_players(roster, batch)
        matches += tuple(batch)
    assert progress.champion_player_id
    assert len(progress.qualification_winners) == len(plan.topology.qualifier_promotions) == 4
    by_id = {m.match_id: m for m in matches}
    assert set(by_id) == {node.match_id for node in plan.topology.plans}
    assert set(by_id).isdisjoint(plan.topology.bye_match_ids)
    for promotion in plan.topology.qualifier_promotions:
        main = by_id[promotion.target_match_id].result
        promoted = main.player_a_id if promotion.target_side == "top" else main.player_b_id
        assert promoted == by_id[promotion.source_match_id].result.winner_player_id
    projection = prepare_native_canonical_ranked_awards(plan=plan, matches=matches)
    awards = {a.player_id: a for a in projection.awards.awards}
    inputs = source.draw_input
    entrants = set(inputs.direct_main_player_ids + inputs.qualification_player_ids + inputs.wild_card_player_ids)
    assert set(awards) == entrants and len(awards) == len(matches) + 1
    assert projection.result.champion_player_id == progress.champion_player_id
    table = source.source_event.ranking_points_table
    for _, winner in progress.qualification_winners:
        row = awards[winner]
        assert row.qualification_points_awarded == table["qualification_winner"]
        assert row.ranking_points_awarded == table[row.point_stage or row.reached_stage] + table["qualification_winner"]
    assert all(m.result.rally_log.events and m.result.timeline_log and m.result.stamina_log for m in matches)
    return projection.awards.awards, {
        **score_check(plan, by_id, awards),
        "matches": len(matches), "award_rows": len(awards), "champion": progress.champion_player_id,
        "q_matches": sum(len(b.nodes) - len(b.bye_slot_indexes) for b in source.draw.qualification_brackets),
        "rallies": sum(len(m.result.rally_log.events) for m in matches),
        "records": canonical_hash([m.model_dump(mode="json") for m in matches]),
        "awards": projection.awards.fingerprint,
    }


def ranking_inputs(event_id, awards):
    """Test candidates only. Preserve both point components and the award's source."""
    for award in awards:
        total = award.ranking_points_awarded
        q = total if award.reached_stage.startswith("qualification_") else (award.qualification_points_awarded or 0)
        yield CalendarRankingResult(
            edition_id=event_id, player_id=award.player_id,
            source_fingerprint=canonical_hash({"diagnostic_award": award.award_fingerprint}),
            completed_week=CalendarRankingWeek(season_index=0, week=13),
            first_publication_week=CalendarRankingWeek(season_index=0, week=14),
            qualification_points=q, main_points=total - q, validity_weeks=61,
        )


def next_entry(rt, copy, groups, extra):
    """Pair a real W14 Preview with a read-only candidate changing only 88 result inputs."""
    from tests.api.test_calendar_tour_flow import command

    assert len(extra) == len({row.player_id for row in extra}) == 88
    before = rt.tour_view()
    cmd = command(before, "transition", name="diagnostic-w14")
    impact = rt.preview(CalendarTourCommand.model_validate(cmd))[0]["impact"]
    current = _parse_lifecycle_json(json.dumps(impact["lifecycle"]))
    assert current.week.week == 14 and current.fingerprint == impact["lifecycle_fingerprint"]
    states = tuple(rt.history_at(i)[0] for i in range(current.week.ordinal)) + (current,)
    source = rt.source or RunProspectSourceSnapshot("run_prospect_source.v1", rt.run_id, (), canonical_hash([]))
    previous = rt.state.rankings[-1]
    assert previous.week.week == 13 and previous.policy.best_n == 15
    prior = rt.ranking_results(rt.state, rt.cp, current.week, rt.clock)
    args = dict(states=states, source=source, world_package_id=rt.world.world_package_id,
                submissions=rt.all_submissions(()), previous=previous, policy=previous.policy)
    # Verify the full history reconstruction, including K-27's closed weeks,
    # against the actual transition preview before introducing any test points.
    control, proof = calculate_native_ranking_from_signed_lifecycle(**args, results=prior)
    assert control.fingerprint == impact["ranking_fingerprint"]
    assert proof.fingerprint == impact["ranking_adoption_fingerprint"]
    trial, _ = calculate_native_ranking_from_signed_lifecycle(**args, results=prior + tuple(extra))
    prior_points = {r.player_id: r.points for r in control.rows}
    gains = {r.player_id: r.points for r in extra}
    assert {r.player_id: r.points for r in trial.rows} == {
        pid: value + gains.get(pid, 0) for pid, value in prior_points.items()}
    assert gains.keys() <= prior_points.keys() and all(v > 0 for v in gains.values())
    assert trial.previous_fingerprint == control.previous_fingerprint == previous.fingerprint
    # Hold eligibility, participation, WC reservations and all other inputs fixed.
    later = {e.category: e for e in copy.calendar.events if e.season_week == 20}
    changes = {}
    for original, group in zip(events(copy), groups, strict=True):
        event = later[original.category]
        apps = applications(event, group, main_only=True)
        a, b = [field_for(event, bind(event, ranking, rt.clock), apps) for ranking in (control, trial)]
        new = set(b.direct_main_player_ids) - set(a.direct_main_player_ids)
        assert new <= gains.keys()
        changes[event.event_id] = len(new)
    assert len(changes) == 2 and sum(changes.values()) > 0
    assert rt.tour_view() == before and rt.ranking_at(current.week.ordinal) is None
    return {"control": control.fingerprint, "with_w13": trial.fingerprint, "changed_direct": changes,
            "scored": len(gains), "points_added": sum(gains.values())}
