"""Rebuild each synthetic command from its Saved parent without registering any API."""

import json
from itertools import product

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver
from beta_engine.infrastructure.db.player_tour_entry_triggers import load_saved_tour_entry_triggers
from beta_engine.infrastructure.db.tournament_application_submissions import (
    TournamentApplicationSubmissionStore, load_saved_application_submissions,
)
from tests.api.test_calendar_tour_flow import command, inspect, tour_url
from tests.support.synthetic_squash_entry import (
    _verified_payload, announced_schedule, capacity_for, exact_publication, saved_inputs,
)
from tests.support.synthetic_squash_live import ACTION, Confirmation, resolve_entry
from tests.support.synthetic_squash_season import history_rows, post
from tests.support.synthetic_squash_slots import EVENT, SCOPE
from tests.support.synthetic_squash_updates import EARLY


def _check_review(confirmation, source, impact):
    packages, tour, _ = source
    prior, _ = announced_schedule(packages, tour)
    cmd = confirmation.command
    assert cmd.expected_tour_fingerprint == tour.fingerprint
    assert cmd.expected_checkpoint_fingerprint == tour.checkpoint_fingerprint
    expected = canonical_hash({
        "schema_version": "calendar_tour_command_preview.v1", **SCOPE,
        "command": cmd.model_dump(mode="json"), "week": tour.week.model_dump(mode="json"),
        "edition": prior.model_dump(mode="json"), "impact": impact,
    })
    assert confirmation.expected_preview_fingerprint == expected


def _check_save(server, parent, child, expected):
    packages, successor, life = expected
    assert saved_inputs(server, child) == (packages, successor, life)
    before = _verified_payload(server, parent)
    after = _verified_payload(server, child)
    assert load_saved_tour_entry_triggers(before, **SCOPE) == load_saved_tour_entry_triggers(
        after, **SCOPE,
    )
    _check_snapshot(after, successor)


def _check_snapshot(payload, tour):
    applications = load_saved_application_submissions(payload, **SCOPE)
    rows = tuple(r for r in applications if r.event_id == EARLY.key)
    target, = (a for a in tour.editions if a.edition.edition_id == EARLY.key)
    assert tuple(sorted(rows, key=lambda a: a.application_id)) == target.submissions
    triggers = load_saved_tour_entry_triggers(payload, **SCOPE) or ()
    assert all(t.event_id != EARLY.key for t in triggers)
    return rows


def _replay(server, edges, receipt):
    confirmation = Confirmation.model_validate_json(json.dumps(receipt.request))
    cmd = confirmation.command
    assert cmd.command_id == receipt.command_id
    parent = cmd.expected_saved_head
    child = edges[parent]
    source = saved_inputs(server, parent)
    packages, tour, life = source
    updated, batch, impact = resolve_entry(source, cmd)
    assert impact == receipt.result
    _check_review(confirmation, source, impact)
    successor = tour.model_copy(update={
        "editions": tuple(updated if a.edition.edition_id == EARLY.key else a for a in tour.editions),
        "receipts": (*tour.receipts, receipt),
    })
    _check_save(server, parent, child, (packages, successor, life))
    return batch


def _membership(life):
    return {p.player_id: (p.tour_entry_week, p.tie_break_token) for p in life.players}


def _check_binding(source, receipts):
    packages, tour, _ = source
    target, dates = announced_schedule(packages, tour)
    assert target.field is None and target.draw is None
    if len(receipts) == 1:
        assert target.ranking_authority is None
    else:
        expected = exact_publication(
            tour.rankings, dates["ranking_publication_week"], command_id=receipts[1].command_id,
        )
        assert target.ranking_authority == expected
        assert expected.ranking_week.week == 5
    return target


def replay_saved(server, count):
    view = inspect(server)
    assert view["saved"]
    head = view["saved_head_revision_id"]
    source = saved_inputs(server, head)
    _, tour, life = source
    history = history_rows(server, head)
    edges = {r["parent_revision_id"]: r["revision_id"] for r in history[1:]}
    receipts = tuple(r for r in tour.receipts if r.result.get("action") == ACTION)
    assert len(receipts) == count
    batches = tuple(_replay(server, edges, r) for r in receipts)
    assert [(b.submission_week.week, len(b.submissions)) for b in batches] == [
        (4, 2), (5, 3), (6, 1),
    ][:count]
    opening = receipts[0].request["command"]["expected_saved_head"]
    assert _membership(life) == _membership(saved_inputs(server, opening)[2])
    rows = _check_snapshot(_verified_payload(server, head), tour)
    assert rows == tuple(row for b in batches for row in b.submissions)
    with server.app.state.runtime.repository._session_factory() as session:
        assert TournamentApplicationSubmissionStore(session).list_for_event(**EVENT) == rows
    target = _check_binding(source, receipts)
    print("SAMPLE_LIVE_REPLAY", tour.week.week, count, len(rows), head, flush=True)
    return source, target, batches


def field_after_closing(server):
    source, target, batches = replay_saved(server, 3)
    packages, tour, _ = source
    _, dates = announced_schedule(packages, tour)
    if tour.week.ordinal <= dates["qualification_close"].ordinal:
        raise ValueError("Qualification still open")
    # Keep local slot 1 in the DB. Project its three different weeks onto the field axis.
    rows = tuple(
        row.to_entry_field_application().model_copy(update={"decision_slot_ordinal": index})
        for index, batch in enumerate(batches, 1) for row in batch.submissions
    )
    field = TournamentEntryFieldResolver.build_initial(
        authority=target.ranking_authority, applications=rows, capacity=capacity_for(server, packages),
    )
    return target, rows, field


def _positions(field, order):
    groups = (
        field.direct_main_player_ids, field.qualification_player_ids,
        field.below_qualification_cut_player_ids,
    )
    return tuple(tuple(order[pid] for pid in group) for group in groups)


def _compare_fields(target, later, field, proposed):
    # All six athletes have an Official rank. Use identical raw applications in all four cells.
    prior = target.ranking_authority
    raw = tuple(s.to_entry_field_application() for s in target.submissions)
    order = {row.player_id: i for i, row in enumerate(prior.ranking_snapshot.rows, 1)}
    assert len(order) == len(raw) == 6
    comparison = {}
    capacities = (("calendar", field.capacity), ("native", target.edition.capacity))
    for authority, (label, capacity) in product((prior, later), capacities):
        key = (authority.ranking_week.week, label)
        comparison[key] = TournamentEntryFieldResolver.build_initial(
            authority=authority, applications=raw, capacity=capacity,
        )
    assert _positions(comparison[5, "calendar"], order) == _positions(field, order)
    assert comparison[8, "native"].model_dump(mode="json") == proposed
    # Fixture-specific counterfactuals, positions numbered by the W5 ranking.
    expected = {"calendar": ((2, 3, 4), (1, 5), (6,)), "native": ((2, 3, 4, 5), (), (1, 6))}
    for (week, label), candidate in comparison.items():
        positions = _positions(candidate, order)
        assert positions == expected[label], (week, label, positions)
        print("SAMPLE_APPROVAL", week, label, positions, flush=True)


def compare_approval(server, view, target, field):
    cmd = command(view, "approve", name="inspect-ordinary-cut", edition_id=EARLY.key)
    url = tour_url(server) + "/preview"
    if view["state"]["week"]["week"] == 7:
        error = post(url, cmd, 409)
        assert "outside its scheduled current week" in error["detail"]["message"]
        return
    proposed = post(url, cmd, 200)["impact"]["approved_field"]
    _, tour, _ = saved_inputs(server, view["saved_head_revision_id"])
    later = exact_publication(tour.rankings, tour.week, command_id=cmd["command_id"])
    assert proposed["ranking_snapshot_fingerprint"] == later.ranking_snapshot_fingerprint
    assert proposed["ranking_snapshot_fingerprint"] != field.ranking_snapshot_fingerprint
    assert len(proposed["direct_main_player_ids"]) == 4
    assert not proposed["qualification_player_ids"]
    assert len(proposed["below_qualification_cut_player_ids"]) == 2
    _compare_fields(target, later, field, proposed)
