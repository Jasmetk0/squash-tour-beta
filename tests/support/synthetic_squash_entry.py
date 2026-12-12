"""Read-only synthetic Entry proposals against authenticated native Tour revisions.

These proposals never become Run applications or valid Tour-entry triggers.
"""

import json
from dataclasses import dataclass

from beta_engine.application.canonical_tournament_preparation import (
    CanonicalTournamentPreparationService,
)
from beta_engine.domain.players.turn_pro import require_professional_for_entry
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import parse_tour_json, ranking_week
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthorityBuilder
from beta_engine.domain.tournaments.edition_entry_timing import entry_window_at
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication, TournamentEntryFieldCapacity, TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tests.support.synthetic_squash_season import history_rows
from tests.support.synthetic_squash_timing import read_windows, resolve_plan
from tests.support.synthetic_squash_transfer import recover_leaf
from tests.support.synthetic_squash_updates import EARLY

SCOPE = {"run_id": "run", "branch_id": "branch"}
EVENT = {**SCOPE, "event_id": EARLY.key}


def preparation(server):
    factory = server.app.state.runtime.repository._session_factory
    return CanonicalTournamentPreparationService(factory).inspect(**EVENT)


def _check_source(state, suggestion):
    key = suggestion.source_package_id, EARLY.key
    entity, = (e for e in state.entities
               if (e.source_package_id, e.source_entity_id) == key)
    expected = (entity.content_fingerprint, entity.source_package_fingerprint,
                entity.source_package_version)
    actual = (suggestion.source_event_fingerprint, suggestion.source_package_fingerprint,
              suggestion.source_package_version)
    if actual != expected:
        raise ValueError("Calendar identity changed")


def capacity_for(server, state):
    suggestion = preparation(server).entry_capacity_suggestion
    if suggestion is None:
        raise ValueError("Missing Calendar capacity")
    _check_source(state, suggestion)
    return TournamentEntryFieldCapacity(
        main_draw_size=suggestion.main_draw_size,
        qualification_draw_size=suggestion.qualification_draw_size,
        qualifier_spots=suggestion.qualifier_spots, wild_card_slots=suggestion.wild_card_slots,
        bye_slots=suggestion.bye_slots,
    )


@dataclass(frozen=True)
class Proposal:
    head: str
    window: str
    players: tuple[str, ...]


def _verified_payload(server, head):
    repo = server.app.state.runtime.repository
    revision = repo.get_branch_saved_revision(revision_id=head)
    if not repo.verify_branch_saved_revision_hash(revision_id=head):
        raise ValueError("Invalid Saved revision")
    return revision.payload


def saved_inputs(server, head):
    payload = _verified_payload(server, head)
    packages = load_saved_run_package_state(payload, **SCOPE)
    tour = parse_tour_json(json.dumps(payload["content"]["calendar_tour_authority"]["state"]))
    life = load_saved_lifecycle(payload, **SCOPE)[-1]
    if (life.week, life.fingerprint) != (tour.week, tour.lifecycle_fingerprint):
        raise ValueError("Lifecycle is from a different Tour boundary")
    return packages, tour, life


def _check_native(tour, event_id, dates):
    native, = (a for a in tour.editions if a.edition.edition_id == event_id)
    actual = native.edition.week, native.edition.announcement_week
    if actual != (dates["play"], dates["announcement"]):
        raise ValueError("The native Edition dates differ from the Calendar")
    if native.submissions or native.field is not None:
        raise ValueError("Expected an unfilled native Edition")


def _announced(tour, week):
    return {event_id for t in tour.transitions if t.target_week == week
            for event_id in t.public_event.get("announced_edition_ids", [])}


def saved_schedule(packages, tour):
    event, timing = read_windows(packages)
    plan = recover_leaf(packages, EARLY.package, 1)
    dates = resolve_plan(plan, timing)
    _check_native(tour, event.event_id, dates)
    if event.event_id not in _announced(tour, dates["announcement"]):
        raise ValueError("No matching public announcement")
    return dates


def _active_professional_candidates(life):
    if not life.policy.requires_turn_pro:
        raise ValueError("This pilot requires v87")
    return {p.player_id for p in life.players if p.status != "retired"}


def _check_players(life, players):
    if set(players) - _active_professional_candidates(life):
        raise ValueError("Player absent or retired at submission")
    for player in players:
        require_professional_for_entry(life, player, life.week)


def _check_request(request, window):
    if window not in ("main", "qualification") or request.window != window:
        raise ValueError("Outside requested Entry window")
    if not request.players or len(set(request.players)) != len(request.players):
        raise ValueError("Select distinct players")


def _row(request, player):
    # Test selections at slot one. Preserve the actual Saved week in the review identity.
    return TournamentEntryApplication(
        **EVENT, application_id=canonical_hash([request.head, EARLY.key, request.window, player]),
        player_id=player, entry_window=request.window, decision_slot_ordinal=1,
        nr_tie_break_token=canonical_hash({"run": "run", "branch": "branch", "player": player}),
    )


def _proposal_rows(inputs, request):
    packages, tour, life = inputs
    dates = saved_schedule(packages, tour)
    _check_request(request, entry_window_at(dates, tour.week))
    _check_players(life, request.players)
    return tuple(_row(request, player) for player in request.players)


def propose(server, request):
    return _proposal_rows(saved_inputs(server, request.head), request)


def exact_publication(rankings, published):
    if published is None:
        raise ValueError("A publication must be specified")
    found = [r for r in rankings if r.week == ranking_week(published)]
    if len(found) != 1:
        raise ValueError("Expected exactly one Official publication")
    return TournamentRankingSnapshotAuthority(
        **EVENT, schema_version="tournament_ranking_snapshot_authority.v2",
        ranking_week=published, ranking_snapshot=found[0],
        adopted_by_command_id="synthetic-window-review",
    )


def bind_at_publication(inputs):
    packages, tour, _ = inputs
    dates = saved_schedule(packages, tour)
    published = dates["ranking_publication_week"]
    if published != tour.week:
        raise ValueError("Review at the exact publication week")
    return exact_publication(tour.rankings, published)


def _check_closing(current, anchor):
    packages, tour, _ = current
    dates = saved_schedule(packages, tour)
    if tour.week.ordinal <= dates["qualification_close"].ordinal:
        raise ValueError("Entry process is still open")
    publication = exact_publication(tour.rankings, dates["ranking_publication_week"])
    if publication != anchor:
        raise ValueError("Publication changed after review")


def _review_rows(server, requests, packages):
    rows = []
    for request in requests:
        past = saved_inputs(server, request.head)
        if past[0].fingerprint != packages.fingerprint:
            raise ValueError("Package changed during Entry")
        rows.extend(_proposal_rows(past, request))
    return tuple(rows)


def _check_lineage(server, view, requests):
    if not view["saved"]:
        raise ValueError("Use a Saved boundary")
    head = view["saved_head_revision_id"]
    lineage = {r["revision_id"] for r in history_rows(server, head)}
    if any(request.head not in lineage for request in requests):
        raise ValueError("Proposal outside the current Saved lineage")
    return head


def review_field(server, view, requests, anchor):
    head = _check_lineage(server, view, requests)
    current = saved_inputs(server, head)
    _check_closing(current, anchor)
    rows = _review_rows(server, requests, current[0])
    field = TournamentEntryFieldResolver.build_initial(
        authority=anchor, applications=rows, capacity=capacity_for(server, current[0]),
    )
    return rows, field


def draw_proposal(anchor, field):
    draw_input = TournamentDrawInputAuthorityBuilder.build(
        authority=anchor, field=field, field_sequence=1,
        command_id="synthetic-entry-input", draw_seed=231,
        main_seed_count=None, qualification_seed_count=None,
        schema_version="tournament_draw_input_authority.v2",
    )
    draw = TournamentDrawAuthorityBuilder.build(
        draw_input=draw_input, command_id="synthetic-entry-draw",
    )
    return draw_input, draw
