"""Synthetic Q/Main points and one disposable W9 calculation. No Tour writer."""

from dataclasses import dataclass, replace

from beta_engine.application.canonical_tournament_points import build_knockout_player_point_awards
from beta_engine.application.native_canonical_ranked_awards import _scoreline
from beta_engine.application.season_point_awards_service import FrozenPointAwardAuthority
from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot, CalendarRankingResult, calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.points import (
    knockout_loss_point_stage, normalize_ranking_points_table,
)
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import (
    calculate_tour_ranking, effective_policy, professional_ranking_players,
    published_edition_results, ranking_week,
)
from beta_engine.domain.tournaments.fax_reference_bracket_topology import (
    build_knockout_bracket_parts,
)
from beta_engine.domain.tournaments.result_authority import (
    KnockoutResultFacts, TournamentMatchResultAuthority, assemble_knockout_result_facts,
)
from tests.support.synthetic_squash_entry import SCOPE, draw_proposal
from tests.support.synthetic_squash_packages import POINTS, _resolve
from tests.support.synthetic_squash_timing import position, read_windows
from tests.support.synthetic_squash_transfer import recover_leaf
from tests.support.synthetic_squash_updates import EARLY


SUPPLEMENT = replace(POINTS, package="sample_spring_q_points", key="test-qualification")
ORIGIN = "tests/api/test_native_canonical_knockout.py#authored_source@423242ea"


def _loss_stages(nodes, kind):
    final = max(n.round_number for n in nodes)
    return {
        knockout_loss_point_stage(draw_type=kind, round_number=n.round_number, final_round=final)
        for n in nodes
    }


def physical_stages(event):
    """Use the shared geometry only. No FAX source flags or eligibility claims."""
    main, sections = build_knockout_bracket_parts(
        event_id=event.event_id, main_entrants=event.main_draw_size,
        qualification_entrants=event.qualification_draw_size, qualifier_spots=event.qualifier_spots,
        wild_cards=event.wild_cards, byes=event.byes,
    )
    stages = {"champion", "qualification_winner"} | _loss_stages(main.nodes, "main")
    for section in sections:
        stages.update(_loss_stages(section.nodes, "qualification"))
    return stages


def _extend(base, supplement):
    extra = normalize_ranking_points_table(supplement)
    if any(not key.startswith("qualification_") for key in extra) or base.keys() & extra.keys():
        raise ValueError("Only missing Qualification stages may be supplied")
    return {**base, **extra}


def combined_table(event, supplement):
    if event.ranking_status != "ranked" or event.ranking_configuration_legacy:
        raise ValueError("An explicit ranked source is required")
    table = _extend(normalize_ranking_points_table(event.ranking_points_table), supplement)
    required = physical_stages(event)
    if table.keys() != required:
        raise ValueError(f"Different physical stages: {sorted(required ^ table.keys())}")
    return table


def _basis(packages):
    event, _ = read_windows(packages)
    plan = _resolve(packages, EARLY.reference)
    main = _resolve(packages, POINTS.reference, plan)
    if event.ranking_points_table != main.payload["point_table"]:
        raise ValueError("The Saved event differs from its Main points profile")
    return event, main


def _binding(event, main):
    return {
        "source": ORIGIN, "synthetic": True, "purpose": "calculation_only",
        "event": canonical_hash(event.model_dump(mode="json")),
        "main": main.content_fingerprint,
    }


def supplement_document(packages):
    event, main = _basis(packages)
    # The two values are from a disposable repository fixture, never PSA awards.
    extra = {"qualification_winner": 17, "qualification_final": 11}
    combined_table(event, extra)
    return SUPPLEMENT.document(
        {"binding": _binding(event, main), "points": extra}, EARLY.reference, POINTS.reference,
    )


@dataclass(frozen=True)
class AwardProfile:
    table: dict[str, int]
    validity: int
    fingerprint: str


def saved_profile(packages):
    event, main = _basis(packages)
    local = _resolve(packages, SUPPLEMENT.reference)
    doc = recover_leaf(packages, SUPPLEMENT.package, 1)
    if local.source_package_fingerprint != doc.source_fingerprint:
        raise ValueError("The award supplement must be the reviewed version")
    item, = doc.entities
    if item.references != (EARLY.reference, POINTS.reference):
        raise ValueError("The supplement must reference this Edition plan and Main source")
    if item.payload["binding"] != _binding(event, main):
        raise ValueError("Qualification points refer to a different source")
    table = combined_table(event, item.payload["points"])
    return AwardProfile(table, main.payload["validity_weeks"], doc.source_fingerprint)


class TrialFacts(KnockoutResultFacts):
    event_id: str
    plan_fingerprint: str

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


def _score(node, kind, game):
    result = game.result
    if node.node_id != result.match_id:
        raise ValueError("Trial match does not belong to this draw node")
    return TournamentMatchResultAuthority(
        match_id=node.node_id, draw_type=kind, round_number=node.round_number,
        bracket_position=node.round_sequence, winner_player_id=result.winner_player_id,
        loser_player_id=result.loser_player_id, scoreline=_scoreline(result),
        result_fingerprint=game.fingerprint,
    )


def trial_facts(draw, played, plan_fingerprint):
    brackets = (*draw.qualification_brackets, draw.main)
    nodes = [(n, b.draw_type) for b in brackets for n in b.nodes]
    if set(played) != {node.node_id for node, _ in nodes}:
        raise ValueError("All and only the four trial matches are required")
    scores = tuple(_score(n, kind, played[n.node_id]) for n, kind in nodes)
    facts = assemble_knockout_result_facts(draw=draw, matches=scores)
    return TrialFacts(**facts.model_dump(), event_id=draw.event_id, plan_fingerprint=plan_fingerprint)


def trial_awards(facts, table, seed):
    return build_knockout_player_point_awards(
        result=facts, seed=seed, point_authority=FrozenPointAwardAuthority(
            ranking_status="ranked", point_distribution=table,
            point_distribution_source="synthetic_review_only.v1",
        ),
    )


def _following(week):
    clock = week.calendar
    next_date = clock.position_at_ordinal(week.ordinal + 1)
    return position(clock, next_date.season_week, next_date.season_index)


def _ranking_row(award, week, profile):
    total = award.ranking_points_awarded
    q_only = award.reached_stage.startswith("qualification_")
    qualifying = total if q_only else (award.qualification_points_awarded or 0)
    return CalendarRankingResult(
        edition_id=EARLY.key, player_id=award.player_id,
        completed_week=ranking_week(week), first_publication_week=ranking_week(_following(week)),
        qualification_points=qualifying, main_points=total - qualifying,
        validity_weeks=profile.validity,
        source_fingerprint=canonical_hash({
            "trial_award": award.award_fingerprint, "supplement": profile.fingerprint,
        }),
    )


def _prior_results(tour, checkpoint):
    events = {event.tournament_id: event for event in checkpoint.tournaments}
    return tuple(
        row
        for item in tour.editions if item.result_confirmed
        for row in published_edition_results(item, events[item.edition.edition_id], tour.week.calendar)
    )


def _candidate(tour, life, results):
    target = _following(tour.week)
    return calculate_calendar_official_ranking(
        **SCOPE, run_calendar=target.calendar, week=ranking_week(target),
        policy=effective_policy(tour, target).ranking,
        players=professional_ranking_players(life, before=target),
        results=results, previous=tour.rankings[-1],
    )


@dataclass(frozen=True)
class TrialReview:
    result: TrialFacts
    rows: tuple[CalendarRankingResult, ...]
    previous: CalendarOfficialRankingSnapshot
    control: CalendarOfficialRankingSnapshot
    candidate: CalendarOfficialRankingSnapshot


def preview_scoring(inputs, checkpoint, plan, games):
    """Keep the original v87 cohort fixed. W9 is a calculation, never a Week Transition."""
    packages, tour, life = inputs
    profile = saved_profile(packages)
    ticket, draw = draw_proposal(plan.ranking, plan.field)
    facts = trial_facts(draw, games, plan.parent)
    awards = trial_awards(facts, profile.table, ticket.draw_seed)
    rows = tuple(_ranking_row(award, tour.week, profile) for award in awards)
    earlier = _prior_results(tour, checkpoint)
    control = calculate_tour_ranking(tour, checkpoint, target=_following(tour.week), lifecycle=life)
    if _candidate(tour, life, earlier) != control:
        raise ValueError("The reference calculation must match the unmodified Tour")
    candidate = _candidate(tour, life, (*earlier, *rows))
    return TrialReview(facts, rows, tour.rankings[-1], control, candidate)
