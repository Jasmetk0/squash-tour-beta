"""Bind the #2084 Finals selection to all real W60 awards, using the active L5 Run."""

import json
from itertools import chain
from dataclasses import dataclass

from beta_engine.domain.calendar.run_week_position import RunWeekPosition

from beta_engine.domain.finals import (
    WorldTourFinalsParticipantSelectionConfiguration,
    WorldTourFinalsRaceConfiguration,
    WorldTourFinalsRaceInput,
    WorldTourFinalsRacePlayer,
    WorldTourFinalsRaceResult,
    calculate_world_tour_finals_race,
    select_world_tour_finals_participants,
)
from beta_engine.domain.rankings.calendar_official import CalendarRankingWeek
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarTourReceipt,
    canonical_award_result,
    professional_ranking_players,
)
from beta_engine.domain.tournaments.inspection_inputs import inspection_inputs
from beta_engine.domain.tournaments.point_award_authority import TournamentPlayerPointAwardAuthority
from beta_engine.experiment_gen2.fax_finals_notice import publication
from beta_engine.experiment_gen2.history_lookup import owned


def completions(rt):
    played = {}
    archived = rt.closed["tour.receipts"].element_digests(rt.sink)
    history = (CalendarTourReceipt.model_validate_json(rt.sink.get_blob(digest)) for digest in archived)
    for receipt in chain(history, rt.signed.receipts):
        results = receipt.result.get("completed_editions", {})
        duplicate = played.keys() & results.keys()
        if duplicate:
            raise ValueError(f"Duplicate completion of {min(duplicate)}")
        played.update(results)
    return played


def cutoff_inputs(rt, transition):
    week = transition.target_week
    life, _ = rt.history_at(week.ordinal)
    official = rt.ranking_at(week.ordinal)
    if (life.week != week or not life.policy.requires_turn_pro
            or official is None or transition.ranking_fingerprint != official.fingerprint
            or (official.week.season_index, official.week.week) != (0, week.week)
            or any((v.run_id, v.branch_id) != (rt.run_id, rt.branch_id) for v in (life, official))):
        raise ValueError("Wrong lifecycle, owner or publication at the W60 cutoff")
    players = tuple(
        WorldTourFinalsRacePlayer(player_id=p.player_id, tie_break_token=p.tie_break_token)
        for p in professional_ranking_players(life, before=week)
    )
    if not {row.player_id for row in official.rows} <= {p.player_id for p in players}:
        raise ValueError("Official publication has a foreign player")
    return players, official


def check_award(result, award, authority, week):
    """The full published contribution binds the Edition, terminal and individual award."""
    expected = canonical_award_result(
        authority, award, edition_id=authority.edition.edition_id,
        completed=CalendarRankingWeek(season_index=0, week=week),
        published=CalendarRankingWeek(season_index=0, week=week + 1),
    )
    if result != expected or result.points != award.race_points_awarded:
        raise ValueError("Award differs from its published contribution")


def checked_awards(rt, eid, terminal, contributions, plan, planned_event):
    authority = rt.history_edition(eid)
    if not authority or not authority.result_confirmed or not authority.canonical_binding:
        raise ValueError(f"Missing confirmed canonical Edition {eid}")
    binding = authority.canonical_binding
    event = binding.source_event
    week = authority.edition.week
    if (authority.draw.run_id, authority.draw.branch_id) != (rt.run_id, rt.branch_id):
        raise ValueError(f"Foreign draw for {eid}")
    if (event.event_id, event.season, event.tour_level) != (eid, plan.season, "WORLD_TOUR"):
        raise ValueError(f"Foreign event for {eid}")
    if event != planned_event or event.category not in plan.eligible_categories or not authority.edition.ranked:
        raise ValueError(f"Ineligible category or unranked Edition {eid}")
    if (week.season_index, week.week, terminal["fingerprint"]) != (
        0, event.end_season_week, authority.tournament_fingerprint,
    ):
        raise ValueError(f"Detached result for {eid}")
    draw = binding.draw_input
    entrants = {*draw.direct_main_player_ids, *draw.wild_card_player_ids, *draw.qualification_player_ids}
    awards = tuple(TournamentPlayerPointAwardAuthority.model_validate_json(json.dumps(a))
                   for a in terminal["prepared_awards"])
    if not entrants or len(awards) != len(entrants) or {a.player_id for a in awards} != entrants:
        raise ValueError(f"Awards do not cover the field of {eid} exactly once")
    for award in awards:
        check_award(contributions.pop((eid, award.player_id)), award, authority, week.week)
    return week.week, awards


def winner(rt, eid, terminal, *, authority=None):
    """Use the caller's authenticated Edition or look it up for legacy callers."""
    with inspection_inputs():
        return _verify_final(rt, eid, terminal, authority=authority)


@dataclass(frozen=True)
class ChampionshipReference:
    edition_id: str
    match_id: str
    week: RunWeekPosition
    seed: int
    source_saved_head: str
    winner_player_id: str


def championship_reference(rt, eid, terminal, *, authority=None):
    """Extract the exact authenticated championship inputs without fetching the match."""
    with inspection_inputs():
        return _championship_reference(rt, eid, terminal, authority=authority)


def _championship_reference(rt, eid, terminal, *, authority=None):
    if authority is None:
        authority = rt.history_edition(eid)
    if (not authority or authority.edition.edition_id != eid
            or not authority.result_confirmed or not authority.canonical_binding):
        raise ValueError(f"No confirmed championship source for {eid}")
    owned(rt, authority.draw)
    plan = authority.canonical_binding.plan(authority.draw)
    key = plan.topology.terminal_group_id
    if terminal["match_ids"].count(key) != 1:
        raise ValueError(f"No unique championship match for {eid}")
    return ChampionshipReference(
        eid, key, authority.edition.week, plan.match_seed(key),
        authority.canonical_binding.saved_revision_id, terminal["winner_player_id"],
    )


def checked_champion(rt, reference, champion):
    eid = reference.edition_id
    if champion is None or champion.result.winner_player_id != reference.winner_player_id:
        raise ValueError(f"Conflicting direct-entry champion for {eid}")
    owned(rt, champion)
    if (champion.match_id != reference.match_id or champion.week != reference.week
            or champion.seed != reference.seed
            or champion.source_saved_head != reference.source_saved_head):
        raise ValueError(f"Detached championship match for {eid}")
    return eid, champion.result.winner_player_id


def _verify_final(rt, eid, terminal, *, authority=None):
    reference = _championship_reference(rt, eid, terminal, authority=authority)
    return checked_champion(rt, reference, rt.match_detail(reference.match_id))


def checked_champions(rt, references, *, named_only=False):
    """Read direct winners in bounded groups, keeping the exact source order.

    ``named_only`` is for repeating a Saved decision, see history_lookup.grouped_matches.
    """
    references = tuple(references)
    result = []
    for start in range(0, len(references), 64):
        batch = references[start:start + 64]
        matches = rt.grouped_match_details((ref.match_id for ref in batch), named_only=named_only)
        result.extend(checked_champion(rt, ref, match) for ref, match in zip(batch, matches, strict=True))
    return tuple(result)


def race_results(rt, played, plan, calendar):
    scheduled = {e.event_id: e for e in calendar.calendar.events if e.event_id != plan.finals_event_id}
    if set(played) != set(scheduled) or len(played) != 79:
        raise ValueError("Expected the complete W1–W60 history before Finals")
    contributions = rt.ranking_results(rt.state, rt.cp, rt.state.week, rt.clock)
    by_player = {(r.edition_id, r.player_id): r for r in contributions}
    if len(by_player) != len(contributions):
        raise ValueError("Duplicate published contribution")
    eligible = []
    late = []
    for eid, terminal in sorted(played.items()):
        week, awards = checked_awards(rt, eid, terminal, by_player, plan, scheduled[eid])
        if week >= plan.cutoff_week:
            late.append(eid)
            continue
        eligible.extend(WorldTourFinalsRaceResult(
            run_id=rt.run_id, branch_id=rt.branch_id, event_id=eid, edition_id=eid,
            completed_week=RankingWeek(season_index=0, week=week), player_id=award.player_id,
            race_points=award.race_points_awarded, source_award_fingerprint=award.award_fingerprint,
        ) for award in awards)
    if by_player or late != ["FAX-ACCEPT-WT-079"] or len(eligible) != 3432:
        raise ValueError("Incomplete W60 award set or incorrect cutoff boundary")
    return tuple(eligible)


def qualification(rt, command_id):
    return selection_with_plan(rt, command_id)[1]


def selection_with_plan(rt, command_id):
    """Keep the one verified calendar, cutoff and plan together for the entire decision."""
    calendar, plan, transition, _ = publication(rt)
    players, official = cutoff_inputs(rt, transition)
    played = completions(rt)
    eligible = race_results(rt, played, plan, calendar)
    common = dict(
        run_id=rt.run_id, branch_id=rt.branch_id, target_season_index=0,
        finals_event_id=plan.finals_event_id, calendar_content_fingerprint=calendar.content_fingerprint,
        adopted_by_command_id=command_id,
    )
    config = WorldTourFinalsRaceConfiguration(
        **common, eligible_categories=tuple(plan.eligible_categories), best_n=plan.race_best_n,
        cutoff_week=RankingWeek(season_index=0, week=plan.cutoff_week),
        cutoff_official_ranking_fingerprint=official.fingerprint,
        cutoff_transition_fingerprint=canonical_hash(transition.model_dump(mode="json")),
    )
    race = calculate_world_tour_finals_race(WorldTourFinalsRaceInput(
        run_id=rt.run_id, branch_id=rt.branch_id, target_season_index=0,
        cutoff_week=config.cutoff_week, cutoff_official_ranking_fingerprint=official.fingerprint,
        eligibility_fingerprint=config.eligibility_fingerprint, policy_id=config.policy_id,
        best_n=config.best_n, players=players, eligible_results=eligible,
    ))
    direct = tuple(plan.direct_entry_event_ids)
    winners = tuple(winner(rt, eid, played[eid]) for eid in direct)
    qualification_config = WorldTourFinalsParticipantSelectionConfiguration(
        **common, participant_capacity=plan.capacity, direct_entry_event_ids=direct,
        race_snapshot_fingerprint=race.fingerprint,
    )
    selected = select_world_tour_finals_participants(
        configuration=qualification_config, race_snapshot=race, direct_entry_winners=winners,
    )
    return plan, (config, race, qualification_config, selected)
