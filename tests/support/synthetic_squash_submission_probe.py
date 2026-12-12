"""Run both actual SQLite writers under rollback. Never install a Tour decision."""

from contextlib import contextmanager

import pytest
from sqlalchemy import text

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionBatchAuthority,
)
from beta_engine.domain.tournaments.edition_entry_timing import entry_window_at
from beta_engine.infrastructure.db.player_tour_entry_triggers import PlayerTourEntryTriggerStore
from beta_engine.infrastructure.db.tournament_application_submissions import (
    TournamentApplicationSubmissionConflict, TournamentApplicationSubmissionStore,
    capture_saved_application_submissions,
    load_saved_application_submissions, record_valid_application_submission_batch,
)
from tests.api.test_calendar_tour_flow import inspect
from tests.api.test_player_generation_calendar_gate import _dump
from tests.support.synthetic_squash_entry import (
    Proposal, _proposal_batch, exact_publication, saved_inputs, saved_schedule,
)
from tests.support.synthetic_squash_slots import EVENT, SCOPE


@contextmanager
def rollback_only(repo):
    with repo._session_factory() as session:
        session.execute(text("BEGIN IMMEDIATE"))
        try:
            yield session
        finally:
            session.rollback()


def _triggers(session):
    existing = PlayerTourEntryTriggerStore(session).list(**SCOPE)
    return {row.player_id: row for row in existing}


def _round_trip(session, batch):
    store = TournamentApplicationSubmissionStore(session)
    records = store.list_for_event(**EVENT)
    assert records == batch.submissions
    # Exercise the real component codec without creating or changing any Saved revision.
    scratch = {"content": {}}
    capture_saved_application_submissions(session, scratch, **SCOPE)
    recovered = load_saved_application_submissions(scratch, **SCOPE)
    assert recovered == store.list(**SCOPE)
    selected = tuple(row for row in recovered if row.event_id == EVENT["event_id"])
    restored = TournamentApplicationSubmissionBatchAuthority.from_submissions(selected)
    assert restored == batch
    return restored.fingerprint


def _combined(session, batch):
    before = _triggers(session)
    first = record_valid_application_submission_batch(session, batch)
    again = record_valid_application_submission_batch(session, batch)
    assert first == again
    expected = dict(before)
    for row in batch.submissions:
        expected.setdefault(row.player_id, row.to_tour_entry_trigger())
    after = _triggers(session)
    assert after == expected
    assert {t.player_id: t for t in first.first_tour_entry_triggers} == {
        row.player_id: expected[row.player_id] for row in batch.submissions
    }
    return len(after) - len(before)


def _submissions_only(session, batch):
    before = _triggers(session)
    store = TournamentApplicationSubmissionStore(session)
    for row in reversed(batch.submissions):
        store.append(row)
    for row in batch.submissions:
        assert store.append(row) == row
    after = _triggers(session)
    assert after == before
    return len(after) - len(before)


def _same_live_owner(service, session, source):
    head, (_, tour, _) = source
    ctx, working, signed = service._context(session, **SCOPE)
    assert ctx[1].saved_head_revision_id == head
    assert working == signed == tour
    assert not TournamentApplicationSubmissionStore(session).list_for_event(**EVENT)


def _try_writer(repo, source, batch, writer):
    service = CalendarTourService(repo)
    with rollback_only(repo) as session:
        _same_live_owner(service, session, source)
        added = writer(session, batch)
        digest = _round_trip(session, batch)
        # A table write without the matching signed Tour command must remain unusable.
        with pytest.raises(ValueError, match="Tour submissions differ from production Entry"):
            service._context(session, **SCOPE)
    return added, digest


def _current_batch(plan, current):
    packages, tour, _ = current
    dates = saved_schedule(packages, tour)
    observed = plan.batches[-1]
    if observed.submission_week != tour.week:
        raise ValueError("Never stage an application outside its original week")
    window = entry_window_at(dates, tour.week)
    players = tuple(row.player_id for row in observed.submissions)
    original = plan.documents[-1].provenance["source_revision"]
    request = Proposal(original, window, players)
    return request, observed


def _validated_slot(server, plan, current):
    request, batch = _current_batch(plan, current)
    prior = saved_inputs(server, request.head)
    assert prior[1:] == current[1:]
    # Rebuild from the pre-import parent, with its own calendar, announcement and v87 roster.
    assert _proposal_batch(prior, request) == batch
    _, tour, life = prior
    players = {p.player_id: p for p in life.players}
    for pid in request.players:
        assert players[pid].tour_entry_week.ordinal < tour.week.ordinal
    if plan.ranking is not None:
        week = saved_schedule(prior[0], tour)["ranking_publication_week"]
        assert exact_publication(tour.rankings, week) == plan.ranking
    return batch


def probe_slot(server, path, plan):
    before = _dump(path)
    repo = server.app.state.runtime.repository
    head = inspect(server)["saved_head_revision_id"]
    source = head, saved_inputs(server, head)
    batch = _validated_slot(server, plan, source[1])
    added, combined = _try_writer(repo, source, batch, _combined)
    assert _dump(path) == before
    zero, separate = _try_writer(repo, source, batch, _submissions_only)
    assert _dump(path) == before
    assert separate == combined == batch.fingerprint
    assert zero == 0
    week = batch.submission_week.week
    print("SAMPLE_SQL_ENTRY", week, len(batch.submissions), "triggers", added, zero,
          "tour_rejected_both", separate, flush=True)
    return separate


def _seed_conflict(session, row, conflict):
    if conflict == "changed_id_payload":
        other = row.model_copy(update={"nr_tie_break_token": "different-token"})
        TournamentApplicationSubmissionStore(session).append(other)
        return "Application ID already has different submission authority"
    slot = {"later_trigger": 2, "simultaneous": 1}[conflict]
    other = row.model_copy(update={
        "application_id": "other-application", "event_id": "other-edition",
        "decision_slot_ordinal": slot,
    })
    prior = TournamentApplicationSubmissionBatchAuthority.from_submissions((other,))
    record_valid_application_submission_batch(session, prior)
    return "predates persisted" if slot == 2 else "Distinct simultaneous"


def check_batch_conflict(server, batch, conflict):
    """The second application collides. Inspect inside the transaction before rollback."""
    with rollback_only(server.app.state.runtime.repository) as session:
        first, second = batch.submissions
        reason = _seed_conflict(session, second, conflict)
        store = TournamentApplicationSubmissionStore(session)
        original = store.list(**SCOPE), _triggers(session)
        with pytest.raises(TournamentApplicationSubmissionConflict, match=reason):
            record_valid_application_submission_batch(session, batch)
        assert not store.get(**SCOPE, application_id=first.application_id)
        assert (store.list(**SCOPE), _triggers(session)) == original
