"""Private, read-only what-if projection. Never a Saved Finals configuration."""

import json
from pathlib import Path

from tools.gen2_fax_finals_source import FINALS, LAST, REGULAR, calendar_tail

from beta_engine.domain.finals import (
    WorldTourFinalsParticipantSelectionConfiguration,
    WorldTourFinalsRaceInput,
    WorldTourFinalsRacePlayer,
    WorldTourFinalsRaceResult,
    calculate_world_tour_finals_race,
    select_world_tour_finals_participants,
)
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarTourReceipt,
    CalendarTourTransition,
    professional_ranking_players,
)
from beta_engine.domain.tournaments.point_award_authority import TournamentPlayerPointAwardAuthority
from beta_engine.experiment_gen2.edition_inspection import _directory
from beta_engine.experiment_gen2.fax_regular_sources import sources


def reference_plan():
    # Exact optional #2084 test specimen. This is absent from the source Run.
    plan = json.loads(Path(__file__).with_name("gen2_fax_finals_2084.json").read_text())
    if canonical_hash(plan) != "db6a815b8aea0c8e5d5e1e9f76a94b7f90c5d70e04bb90cd93cfeb5fc4880a8b":
        raise ValueError("Changed #2084 diagnostic fixture")
    return plan


def stream(rt, name, model):
    for digest in _directory(rt, f"tour.{name}"):
        yield model.model_validate_json(rt.sink.get_blob(digest))
    yield from getattr(rt.signed, name)


def completions(rt):
    played = {}
    announcements = set()
    for receipt in stream(rt, "receipts", CalendarTourReceipt):
        announced = receipt.result.get("entry", {}).get("announcements", ())
        announcements.update(item["event_id"] for item in announced)
        for eid, result in receipt.result.get("completed_editions", {}).items():
            if eid in played:
                raise ValueError(f"Duplicate completion of {eid}")
            played[eid] = result
    return played, announcements


def publication(rt, week):
    """Use exactly the published cutoff and its roster, never the active W61 players."""
    transitions = tuple(stream(rt, "transitions", CalendarTourTransition))
    if [t.target_week.ordinal for t in transitions] != list(range(1, rt.state.week.ordinal + 1)):
        raise ValueError("Nonconsecutive Saved transitions")
    if type(week) is not int or not 2 <= week <= min(rt.state.week.week, 60):
        raise ValueError("Unsupported Race publication")
    transition = transitions[week - 2]
    official = rt.ranking_at(week - 1)
    if official is None or transition.ranking_fingerprint != official.fingerprint:
        raise ValueError("Cutoff publication is detached from its transition")
    life = rt.history_at(week - 1)[0] if "k27" in rt.summary else rt.lifecycle[week - 1]
    if life.week != transition.target_week or (official.week.season_index, official.week.week) != (0, week):
        raise ValueError("Wrong lifecycle or publication date")
    if any((v.run_id, v.branch_id) != (rt.run_id, rt.branch_id) for v in (life, official)):
        raise ValueError("Foreign Race publication or roster")
    players = tuple(
        WorldTourFinalsRacePlayer(player_id=p.player_id, tie_break_token=p.tie_break_token)
        for p in professional_ranking_players(life, before=transition.target_week)
    )
    if not {row.player_id for row in official.rows} <= {p.player_id for p in players}:
        raise ValueError("Official publication has a foreign player")
    return official, players, transition


def check_award(result, award, authority, week):
    """The full published contribution binds the Edition, terminal and individual award."""
    source = canonical_hash({
        "edition": authority.edition.fingerprint,
        "played": authority.tournament_fingerprint,
        "award": award.award_fingerprint,
    })
    if (
        result.source_fingerprint != source
        or result.player_id != award.player_id
        or result.edition_id != authority.edition.edition_id
        or result.points != award.ranking_points_awarded
        or result.points != award.race_points_awarded
        or (result.completed_week.season_index, result.completed_week.week) != (0, week)
        or (result.first_publication_week.season_index, result.first_publication_week.week) != (0, week + 1)
    ):
        raise ValueError("Award differs from its published contribution")


def checked_awards(rt, eid, terminal, contributions, plan):
    authority = rt.history_edition(eid)
    if not authority or not authority.result_confirmed or not authority.canonical_binding:
        raise ValueError(f"Missing confirmed canonical Edition {eid}")
    binding = authority.canonical_binding
    event = binding.source_event
    week = authority.edition.week
    if (authority.draw.run_id, authority.draw.branch_id) != (rt.run_id, rt.branch_id):
        raise ValueError(f"Foreign draw for {eid}")
    if (event.event_id, event.season, event.tour_level) != (eid, plan["season"], "WORLD_TOUR"):
        raise ValueError(f"Foreign event for {eid}")
    if event.category not in plan["eligible_categories"] or not authority.edition.ranked:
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


def winner(rt, eid, terminal):
    """Resolve the actual final by the bracket topology. Never promote a runner-up."""
    authority = rt.history_edition(eid)
    key = authority.canonical_binding.plan(authority.draw).topology.terminal_group_id
    if terminal["match_ids"].count(key) != 1:
        raise ValueError(f"No unique championship match for {eid}")
    champion = rt.match_detail(key)
    if champion is None or champion.result.winner_player_id != terminal["winner_player_id"]:
        raise ValueError(f"Conflicting direct-entry champion for {eid}")
    return eid, champion.result.winner_player_id


def all_results(rt, played, plan, cutoff):
    """Read every award. W60 play is first published in W61, after the test cutoff."""
    contributions = rt.ranking_results(rt.state, rt.cp, rt.state.week, rt.clock)
    by_player = {(r.edition_id, r.player_id): r for r in contributions}
    if len(by_player) != len(contributions):
        raise ValueError("Duplicate published contribution")
    eligible = []
    late = []
    for eid, terminal in sorted(played.items()):
        week, awards = checked_awards(rt, eid, terminal, by_player, plan)
        if week >= cutoff:
            late.append(eid)
            continue
        eligible.extend(WorldTourFinalsRaceResult(
            run_id=rt.run_id, branch_id=rt.branch_id, event_id=eid, edition_id=eid,
            completed_week=RankingWeek(season_index=0, week=week), player_id=award.player_id,
            race_points=award.race_points_awarded, source_award_fingerprint=award.award_fingerprint,
        ) for award in awards)
    if by_player:
        raise ValueError("Unexplained contributions outside the confirmed results")
    return tuple(eligible), late


def project(rt, seed, week):
    packages, _, _ = sources(rt)
    if rt.pending or rt.state != rt.signed or calendar_tail(packages) != seed:
        raise ValueError("Expected the original clean Saved FAX Calendar")
    plan = reference_plan()
    played, announced = completions(rt)
    expected = {eid for i, eid in enumerate(REGULAR) if i * 61 // 80 < rt.state.week.ordinal}
    if set(played) != expected or announced.intersection((LAST, FINALS)):
        raise ValueError("Unexpected v5 completion or public notice")
    official, players, transition = publication(rt, week)
    notices = transition.public_event.get("announced_edition_ids", [])
    if set(notices).intersection((LAST, FINALS)):
        raise ValueError("Unexpected closing announcement in this transition")
    results, late = all_results(rt, played, plan, week)
    race = calculate_world_tour_finals_race(WorldTourFinalsRaceInput(
        run_id=rt.run_id, branch_id=rt.branch_id, target_season_index=0,
        cutoff_week=RankingWeek(season_index=0, week=week),
        cutoff_official_ranking_fingerprint=official.fingerprint,
        eligibility_fingerprint=canonical_hash({"source": seed, "what_if": plan}),
        policy_id="diagnostic-only-fax-v5-2084.v1", best_n=plan["race_best_n"],
        players=players, eligible_results=results,
    ))
    summary = {
        "what_if_only": True, "plan": canonical_hash(plan), "cutoff_week": week,
        "publication": official.fingerprint, "transition": transition.command_id,
        "cutoff_closing_notice": False,
        "roster": len(players), "confirmed": len(played), "excluded_late": late,
        "eligible_awards": len(results), "eligible_points": sum(r.race_points for r in results),
        "race": race.fingerprint, "eligibility": race.eligibility_fingerprint,
    }
    return race, played, summary


def selection(rt, race, played):
    plan = reference_plan()
    if race.cutoff_week.week != plan["cutoff_week"]:
        raise ValueError("The reference selection must use W60")
    direct = tuple(plan["direct_entry_event_ids"])
    winners = tuple(winner(rt, eid, played[eid]) for eid in direct)
    return qualify(race, winners)


def qualify(race, winners):
    plan = reference_plan()
    if race.cutoff_week.week != plan["cutoff_week"] or race.best_n != plan["race_best_n"]:
        raise ValueError("Wrong W60 selection inputs")
    config = WorldTourFinalsParticipantSelectionConfiguration(
        run_id=race.run_id, branch_id=race.branch_id, target_season_index=0,
        finals_event_id=plan["finals_event_id"], participant_capacity=plan["capacity"],
        direct_entry_event_ids=tuple(plan["direct_entry_event_ids"]),
        race_snapshot_fingerprint=race.fingerprint,
        calendar_content_fingerprint=race.eligibility_fingerprint,
        adopted_by_command_id="diagnostic-only-no-adoption",
    )
    return select_world_tour_finals_participants(
        configuration=config, race_snapshot=race, direct_entry_winners=winners,
    )
