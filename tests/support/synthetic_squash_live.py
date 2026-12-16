"""An opt-in Admin command for one disposable Run. No production route is replaced."""

import json
from typing import Literal

from pydantic import Field

from beta_engine.api.routers.admin_calendar_tour import conflict
from beta_engine.application.calendar_tour_service import (
    CalendarTourCommand, CalendarTourCommit, CalendarTourService,
)
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionAuthority, TournamentApplicationSubmissionBatchAuthority,
)
from beta_engine.domain.tournaments.calendar_tour import parse_tour_json
from beta_engine.domain.tournaments.edition_entry_timing import entry_window_at
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_package_state import (
    get_run_package_state, load_saved_run_package_state,
)
from beta_engine.infrastructure.db.tournament_application_submissions import (
    TournamentApplicationSubmissionStore,
)
from tests.support.synthetic_squash_entry import (
    _check_players, announced_schedule, exact_publication,
)
from tests.support.synthetic_squash_slots import EVENT, SCOPE
from tests.support.synthetic_squash_updates import EARLY


ACTION = "sample-submit-window"
URL = "/admin/runs/run/branches/branch/synthetic-entry"


class EntryCommand(CalendarTourCommand):
    action: Literal["sample-submit-window"]
    edition_id: str


class Confirmation(CalendarTourCommit):
    command: EntryCommand


class Selection(FrozenInput):
    window: Literal["main", "qualification"]
    player_ids: tuple[str, ...] = Field(min_length=1)


def _require_free_slot(previous, week):
    if any(item.submission_week == week for item in previous):
        raise ValueError("This pilot slot was already recorded")


def check_selection(choice, previous, week):
    selected = set(choice.player_ids)
    if len(selected) != len(choice.player_ids):
        raise ValueError("Duplicate player in selection")
    _require_free_slot(previous, week)
    if selected.intersection(row.player_id for row in previous):
        raise ValueError("A prior application already covers this player")


def _require_unbound(frozen):
    if frozen is not None:
        raise ValueError("Unexpected ranking before adoption")


def _original_publication(tour, publication, frozen):
    if frozen is None:
        raise ValueError("Missing binding at Main closing")
    expected = exact_publication(tour.rankings, publication, command_id=frozen.adopted_by_command_id)
    if expected != frozen:
        raise ValueError("The original publication differs from its binding")
    return frozen


def _binding(tour, frozen, publication, command_id):
    if tour.week.ordinal > publication.ordinal:
        return _original_publication(tour, publication, frozen)
    _require_unbound(frozen)
    if tour.week == publication:
        return exact_publication(tour.rankings, publication, command_id=command_id)
    if tour.week.ordinal == publication.ordinal:
        raise ValueError("Publication belongs to another clock")
    return None


def _require_scope(tour, command, life):
    if command.edition_id != EARLY.key or tour.schema_version != "calendar_tour_authority.v1":
        raise ValueError("Only the synthetic first-season Edition is supported")
    if (life.week, life.fingerprint) != (tour.week, tour.lifecycle_fingerprint):
        raise ValueError("Lifecycle is not current")


def _validate(source, command, choice):
    packages, tour, life = source
    _require_scope(tour, command, life)
    edition, dates = announced_schedule(packages, tour)
    if any((edition.field, edition.draw, edition.canonical_binding)):
        raise ValueError("Edition is already committed")
    if choice.window != entry_window_at(dates, tour.week):
        raise ValueError("Outside requested Entry window")
    check_selection(choice, edition.submissions, tour.week)
    _check_players(life, choice.player_ids)
    binding = _binding(
        tour, edition.ranking_authority, dates["ranking_publication_week"], command.command_id,
    )
    return edition, binding


def _batch(source, choice, binding, command):
    packages, tour, life = source
    participants = {p.player_id: p for p in life.players}
    evidence = canonical_hash({
        "action": ACTION, **EVENT, "source": command.expected_saved_head,
        "package": packages.fingerprint, "tour": tour.fingerprint, "life": life.fingerprint,
        "ranking": binding.fingerprint if binding else None,
        "window": choice.window, "players": sorted(choice.player_ids), "slot": 1,
    })
    rows = tuple(
        TournamentApplicationSubmissionAuthority(
            schema_version="tournament_application_submission_authority.v2",
            **EVENT, player_id=pid, application_id=canonical_hash([EVENT, pid]),
            entry_window=choice.window, submission_week=tour.week, decision_slot_ordinal=1,
            nr_tie_break_token=participants[pid].tie_break_token,
            validation_authority_id=command.command_id, validation_authority_fingerprint=evidence,
            provenance="Synthetic v87 calendar window. Confirmed by the pilot Admin command.",
        )
        for pid in choice.player_ids
    )
    return TournamentApplicationSubmissionBatchAuthority.from_submissions(rows)


def resolve_entry(source, command):
    choice = Selection.model_validate_json(json.dumps(command.data))
    prior, binding = _validate(source, command, choice)
    batch = _batch(source, choice, binding, command)
    ordered = sorted((*prior.submissions, *batch.submissions), key=lambda s: s.application_id)
    updated = prior.model_copy(update={"submissions": tuple(ordered), "ranking_authority": binding})
    result = {
        "command_id": command.command_id, "action": ACTION, "manual_save_required": True,
        "batch": batch.model_dump(mode="json"),
        "ranking": binding.fingerprint if binding else None,
    }
    return updated, batch, result


def _source(session, revision, state):
    payload = revision.saved_revision.payload
    signed = parse_tour_json(json.dumps(payload["content"]["calendar_tour_authority"]["state"]))
    packages = load_saved_run_package_state(payload, **SCOPE)
    if state != signed or get_run_package_state(session, **SCOPE) != packages:
        raise ValueError("Save the Tour and packages before submitting")
    life = load_saved_lifecycle(payload, **SCOPE)[-1]
    return packages, signed, life


def _append(session, batch):
    store = TournamentApplicationSubmissionStore(session)
    for item in batch.submissions:
        store.append(item)


def _replace_edition(state, authority, updated):
    editions = tuple(updated if item == authority else item for item in state.editions)
    return state.model_copy(update={"editions": editions})


class WindowService(CalendarTourService):
    """Reuse the service's authentication, Preview, receipt and transaction boundaries."""

    def _apply(self, session, ctx, *operation, **options):
        state, authority, command = operation
        if not isinstance(command, EntryCommand) or command.action != ACTION:
            raise ValueError("Unexpected pilot command")
        source = _source(session, ctx[1], state)
        updated, batch, result = resolve_entry(source, command)
        successor = _replace_edition(state, authority, updated)
        if options.get("persist", True):
            _append(session, batch)
        return successor, result


def _call(server, operation, **arguments):
    service = WindowService(server.app.state.runtime.repository)
    try:
        return operation(service, **SCOPE, **arguments)
    except (ValueError, KeyError, TypeError) as exc:
        raise conflict(exc) from exc


def mount_entry(server):
    """Register two extra endpoints on this loopback test application only."""
    @server.app.post(URL + "/preview")
    def preview(payload: EntryCommand):
        return _call(server, WindowService.preview, command=payload)

    @server.app.post(URL + "/execute", status_code=201)
    def execute(payload: Confirmation):
        # Re-read both SQL and Tour owners inside the Execute transaction.
        return _call(server, WindowService.execute, request=payload, include_inspection=True)
