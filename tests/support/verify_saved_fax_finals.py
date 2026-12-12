"""Run one W61 acceptance on a private SQLite backup of an already adopted Finals Draw."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from urllib.parse import urlencode

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_KEY, FaxReferenceFinalsPlan
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.finals import (
    WorldTourFinalsEffectiveParticipantState,
    WorldTourFinalsParticipantSelectionConfiguration,
    WorldTourFinalsParticipantSelectionSnapshot,
    WorldTourFinalsRaceSnapshot,
    WorldTourFinalsReplacementAuthority,
    decide_race_replacement,
    initial_effective_participant_state,
    preview_race_replacement,
    select_world_tour_finals_participants,
)
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority, TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.infrastructure.db.simulation_slot_state import load_saved_simulation_slot_component
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.support.fax_finals_acceptance import (
    Bracket, EvidenceTour, _authority, play_and_confirm, publish_and_reopen,
)
from tests.support.fax_reference import fax_finals_plan


def replay_replacements(race, selection, state_rows, offer_rows):
    """Reproduce every pre-draw field change using the frozen Race and production rules."""
    states = [
        WorldTourFinalsEffectiveParticipantState.model_validate_json(row["payload_json"])
        for row in sorted(state_rows, key=lambda r: r["sequence"])
    ]
    assert len(states) >= 2, "Missing initial or replacement field"
    assert states[0] == initial_effective_participant_state(
        selection, command_id=states[0].created_by_command_id,
    )
    by_vacancy = {}
    for row in sorted(offer_rows, key=lambda r: r["sequence"]):
        record = WorldTourFinalsReplacementAuthority.model_validate_json(row["payload_json"])
        by_vacancy.setdefault(record.vacancy_id, []).append(record)

    by_result = {}
    for history in by_vacancy.values():
        last = history[-1]
        assert last.status == "accepted", "Unresolved replacement vacancy in acceptance source"
        key = last.resulting_effective_state_fingerprint
        assert key not in by_result, "Multiple decisions claim the same field"
        by_result[key] = history
    assert set(by_result) == {s.fingerprint for s in states[1:]}, "Missing or unrelated replacement history"
    for current, successor in zip(states, states[1:]):
        first, *steps = by_result[successor.fingerprint]
        active = preview_race_replacement(
            race=race, selection=selection, effective=current, withdrawn_player_id=first.withdrawn_player_id,
            withdrawal_reason=first.withdrawal_reason, vacancy_id=first.vacancy_id, command_id=first.command_id,
        )
        assert active == first, "First offer does not follow the frozen Race"
        outcome = None
        for stored in steps:
            assert stored.decisions and outcome is None, "Missing decision or already accepted vacancy"
            active, outcome = decide_race_replacement(
                preview=active, race=race, selection=selection, effective=current,
                decision="accept" if stored.decisions[-1].decision == "accepted" else "decline",
                command_id=stored.command_id,
            )
            assert active == stored, "Replacement decision does not replay"
        assert outcome == successor, "Accepted offer differs from the next field"
    return states[-1]


def direct_winners(view, plan):
    """Read the actual confirmed winners before any withdrawal is applied."""
    winners = []
    for event_id in plan.direct_entry_event_ids:
        authority = _authority(view, event_id)
        assert authority["result_confirmed"] and authority["tournament_fingerprint"]
        rows = view["edition_evidence"][event_id]["results"]
        (winner,) = (r for r in rows if r["stage"] == "champion")
        assert winner["edition_id"] == event_id and winner["ranked"]
        assert winner["terminal_status"] == "completed"
        first = winner["first_publication_week"]
        assert first["season_index"] == 0 and 1 <= first["week"] <= plan.cutoff_week
        winners.append((event_id, winner["player_id"]))
    return tuple(winners)


def _standings(tour, view):
    """Ask the current Saved Tour to replay S1 W60 even after the season rollover."""
    head = view["saved_head_revision_id"]
    query = urlencode({"expected_revision_id": head, "week": 60})
    url = tour.url.removesuffix("/calendar-tour") + "/finals-race/0/fax-standings?" + query
    code, table = _request("GET", url)
    assert code == 200, table
    assert (table["run_id"], table["branch_id"], table["saved_revision_id"]) == (tour.run, tour.branch, head)
    return table


def read_field(payload, *, run, branch, version, calendar_fingerprint, direct_entry_winners, standings=None):
    """Use production restore validation for Race, selection, replacements and Draw."""
    plan = fax_finals_plan()
    event = plan["finals_event_id"]
    component = load_saved_simulation_slot_component(payload, run_id=run, branch_id=branch)
    assert component, "The Saved revision has no Finals authority"

    def season_rows(key):
        return [r for r in component.get(key, ()) if r["target_season_index"] == 0]

    def edition_row(key):
        (row,) = (r for r in component[key] if r["event_id"] == event)
        return row

    (race,) = season_rows("finals_race_snapshots")
    (race_plan,) = season_rows("finals_race_configurations")
    (selection,) = season_rows("finals_participant_snapshots")
    (entry_plan,) = season_rows("finals_participant_configurations")
    rules = json.loads(race_plan["payload_json"])
    entry = json.loads(entry_plan["payload_json"])
    assert rules["finals_event_id"] == entry["finals_event_id"] == event
    assert rules["calendar_content_fingerprint"] == entry["calendar_content_fingerprint"] == calendar_fingerprint
    assert rules["cutoff_week"] == {"season_index": 0, "week": plan["cutoff_week"]}
    assert rules["best_n"] == plan["race_best_n"]
    assert rules["eligible_categories"] == plan["eligible_categories"]
    assert entry["direct_entry_event_ids"] == plan["direct_entry_event_ids"]
    assert entry["participant_capacity"] == plan["capacity"] == 8
    assert selection["race_snapshot_fingerprint"] == race["snapshot_fingerprint"]

    source = TournamentDrawInputAuthority.model_validate_json(edition_row("draw_inputs")["payload_json"])
    draw = TournamentDrawAuthority.model_validate_json(edition_row("draw_authorities")["payload_json"])
    assert version in ("v10", "v11") and source.schema_version == f"tournament_draw_input_authority.{version}"
    assert (source.run_id, source.branch_id, source.event_id) == (run, branch, event)
    assert source.finals_target_season_index == 0
    assert source.finals_race_snapshot_fingerprint == race["snapshot_fingerprint"]
    assert source.finals_participant_selection_fingerprint == selection["snapshot_fingerprint"]
    assert source.tournament_ranking_authority_fingerprint is source.ranking_snapshot_fingerprint is None
    frozen = WorldTourFinalsRaceSnapshot.model_validate_json(race["payload_json"])
    assert frozen.fingerprint == race["snapshot_fingerprint"]
    if standings is not None:
        # Interim and frozen policies have different IDs. Compare their actual
        # evidence including the award fingerprints and order of all 15 results.
        assert standings["as_of_week"] == rules["cutoff_week"] == frozen.cutoff_week.model_dump(mode="json")
        assert standings["official_fingerprint"] == frozen.cutoff_official_ranking_fingerprint
        assert standings["best_n"] == frozen.best_n and standings["finals_event_id"] == event
        assert standings["eligible_result_count"] == frozen.eligible_result_count
        assert standings["rows"] == [
            row.model_dump(mode="json", exclude={"tie_break_token"}) for row in frozen.rows
        ], "Frozen Race rows differ from confirmed native awards"
    initial = WorldTourFinalsParticipantSelectionSnapshot.model_validate_json(selection["payload_json"])
    configuration = WorldTourFinalsParticipantSelectionConfiguration.model_validate_json(entry_plan["payload_json"])
    assert initial == select_world_tour_finals_participants(
        configuration=configuration, race_snapshot=frozen, direct_entry_winners=direct_entry_winners,
    ), "Initial field differs from Race and confirmed direct winners"
    states = season_rows("finals_effective_states")
    offers = season_rows("finals_replacement_authorities")
    if version == "v10":
        assert source.source_kind == "finals_participant_selection"
        assert not source.withdrawn_player_ids and source.finals_effective_participant_state_fingerprint is None
        assert not offers and not any(json.loads(r["payload_json"])["withdrawn_player_ids"] for r in states)
        entrants = initial.participants
    else:
        assert source.source_kind == "finals_effective_participant_state"
        field = replay_replacements(frozen, initial, states, offers)
        assert source.finals_effective_participant_state_fingerprint == field.fingerprint
        assert field.withdrawn_player_ids == source.withdrawn_player_ids
        entrants = field.participants
    assert tuple(p.player_id for p in entrants) == source.direct_main_player_ids
    assert not set(source.withdrawn_player_ids).intersection(source.direct_main_player_ids)
    assert source.main_seed_player_ids == source.direct_main_player_ids[:2]
    assert not source.qualification_player_ids and not source.qualifier_placeholder_ids
    assert draw == TournamentDrawAuthorityBuilder.build(
        draw_input=source, command_id=draw.generated_by_command_id, algorithm_version=draw.algorithm_version,
    )
    assert not draw.qualification_brackets and not draw.main.bye_slot_indexes
    assert not any(row["event_id"] == event for row in component.get("draw_revisions", ()))
    slots = tuple(s.player_id for s in draw.main.slots)
    assert len(set(slots)) == len(slots) == 8 and set(slots) == set(source.direct_main_player_ids)
    nodes = sorted(draw.main.nodes, key=lambda node: (node.round_number, node.round_sequence))
    assert [n.round_number for n in nodes] == [1, 1, 1, 1, 2, 2, 3]
    return source, draw, Bracket(event, 61, slots, tuple(n.node_id for n in nodes), plan["ranking_points_table"])


def check_source(tour, view, version):
    """Bind the on-court field to the unchanged, reachable source revision."""
    clock = RunCalendar.from_metadata(view["run_calendar"])
    assert (clock.weeks_per_year, clock.season_start_year_week, clock.start_year) == (61, 37, 2000), (
        "Expected the W61 FAX reference calendar"
    )
    assert clock.season_count >= 2
    week = view["state"]["week"]
    assert (week["season_index"], week["week"]) == (0, 61)
    plan = FaxReferenceFinalsPlan.model_validate(fax_finals_plan())
    authority = _authority(view, plan.finals_event_id)
    binding = authority.get("canonical_binding")
    assert binding, "An adopted Saved Finals Draw is required before execution"
    revision = binding["saved_revision_id"]
    history = tour.repo.get_branch_saved_revision_history(run_id=tour.run, branch_id=tour.branch)
    (saved,) = (r for r in history.saved_revisions if r.revision_id == revision)
    assert saved.branch_id == tour.branch and tour.repo.verify_branch_saved_revision_hash(revision_id=revision)
    assert binding["saved_content_hash"] == saved.content_hash
    packages = load_saved_run_package_state(saved.payload, run_id=tour.run, branch_id=tour.branch)
    adapter = CalendarPackageRunAdapter
    calendar = adapter.project_calendar(packages, package_id=adapter.package_id_for_season(plan.season))
    assert packages.fingerprint == binding["run_package_state_fingerprint"]
    assert calendar.fingerprint == binding["calendar_projection_fingerprint"]
    plan.validate_calendar(calendar.calendar.events)
    (event,) = (e for e in calendar.calendar.events if e.event_id == plan.finals_event_id)
    (entity,) = (e for e in packages.entities
                 if e.source_package_id == calendar.package_id and e.source_entity_id == event.event_id)
    assert entity.content_fingerprint == entity.source_baseline_fingerprint
    assert event.model_dump(mode="json") == binding["source_event"]
    assert authority["edition"]["announcement_week"]["week"] == plan.planned_announcement().week
    assert event.event_level_overrides[FINALS_KEY] == fax_finals_plan()
    params = dict(
        run=tour.run, branch=tour.branch, version=version, standings=_standings(tour, view),
        calendar_fingerprint=calendar.content_fingerprint, direct_entry_winners=direct_winners(view, plan),
    )
    source, draw, bracket = read_field(saved.payload, **params)
    assert binding["draw_input"] == source.model_dump(mode="json")
    assert authority["draw"] == draw.model_dump(mode="json")
    assert authority["edition"]["point_table"] == bracket.table
    schedule = binding["schedule"]
    assert schedule["schema_version"] == "native_canonical_round_schedule.v2"
    assert authority["edition"]["ranked"] is True and not schedule["qualification"]
    assert len(schedule["main"]) == 3 and sorted(set(schedule["main"])) == schedule["main"]
    assert authority["edition"]["start_slot"] == schedule["main"][0]
    return (source, draw, bracket), revision, params


def check_preserved_field(payload, expected, **params):
    """Later revisions must still carry the same cut, selections, reserve history and Draw."""
    actual = read_field(payload, **params)
    assert actual == expected, "Saved Finals field differs from the frozen source"
    return actual


def verify(database: Path, *, run: str, branch: str, head: str, version: str):
    """Only the disposable backup is opened by the server, migrations and simulation."""
    if not __debug__:
        raise RuntimeError("Run acceptance with Python assertions enabled")
    with TemporaryDirectory(prefix="fax-finals-") as directory:
        target = Path(directory) / "copy.sqlite"
        uri = database.resolve(strict=True).as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as source, closing(sqlite3.connect(target)) as copy:
            source.backup(copy)
        db = f"sqlite:///{target}"
        with ApiServer(database_url=db) as server:
            tour = EvidenceTour(server, run, branch)
            view = tour.saved(head)
            frozen, source_id, params = check_source(tour, view, version)
            inputs, draw, bracket = frozen
            confirmed = play_and_confirm(tour, view, bracket)
        published, later = publish_and_reopen(db, bracket, confirmed)
        # Reopen the last Save and read historical revisions from SQLite, not the
        # objects retained by a previous server. A later result must not alter Race.
        with ApiServer(database_url=db) as server:
            tour = EvidenceTour(server, run, branch)
            last = tour.saved(later["saved_head_revision_id"])
            assert last["state"] == later["state"] and last["edition_evidence"] == later["edition_evidence"]
            assert _standings(tour, last) == dict(params["standings"], saved_revision_id=last["saved_head_revision_id"])
            revisions = [v["saved_head_revision_id"] for v in (view, confirmed, published, last)]
            assert len(set(revisions)) == 4
            for revision in revisions:
                assert tour.repo.verify_branch_saved_revision_hash(revision_id=revision)
                saved = tour.repo.get_branch_saved_revision(revision_id=revision)
                assert saved.branch_id == branch
                check_preserved_field(saved.payload, frozen, **params)
        evidence = published["edition_evidence"][bracket.event]
        return {
            "schema_version": "fax_finals_acceptance.v1", "run_id": run, "branch_id": branch,
            "edition": bracket.event, "variant": version, "draw_revision": source_id,
            "input_fingerprint": inputs.fingerprint, "draw_fingerprint": draw.fingerprint, "start_revision": head,
            "race_fingerprint": inputs.finals_race_snapshot_fingerprint,
            "replayed_w60_fingerprint": params["standings"]["race_fingerprint"],
            "w60_eligible_results": params["standings"]["eligible_result_count"],
            "selection_fingerprint": inputs.finals_participant_selection_fingerprint,
            "withdrawn_player_ids": list(inputs.withdrawn_player_ids),
            "field_checked_revisions": revisions,
            "confirmed_revision": confirmed["saved_head_revision_id"],
            "publication_revision": published["saved_head_revision_id"],
            "follow_up_revision": later["saved_head_revision_id"],
            "tournament_fingerprint": _authority(published, bracket.event)["tournament_fingerprint"],
            "match_ids": list(bracket.ids), "exact_replays": len(evidence["matches"]),
            "first_publication": published["state"]["rankings"][-1]["week"],
            "main_points": {r["player_id"]: r["main_points"] for r in evidence["results"]},
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--version", required=True, choices=["v10", "v11"])
    for key in ("run", "branch", "head"):
        parser.add_argument("--" + key, required=True)
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2, sort_keys=True))
