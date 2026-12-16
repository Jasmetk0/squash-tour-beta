"""Synthetic Entry rehearsal. Production HTTP for the Run, read-only field and draw."""

import json
from dataclasses import replace

import pytest

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver
from beta_engine.infrastructure.db.tournament_ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthorityStore,
)
from tests.api.test_calendar_tour_flow import edition, inspect
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer
from tests.api.test_synthetic_squash_calendar import OFFSET, _basis
from tests.api.test_synthetic_squash_timing import _decision, _source, _store
from tests.support.synthetic_squash_entry import (
    SCOPE, Proposal, bind_at_publication, capacity_for, draw_proposal,
    exact_publication, preparation, propose, review_field, saved_inputs,
)
from tests.support.synthetic_squash_packages import HOST, PLAN, POINTS, RULES, SERIES
from tests.support.synthetic_squash_season import (
    GENERATION, apply_package, prepare_players, saved_packages, start_tour, transition,
)
from tests.support.synthetic_squash_timing import (
    confirm_windows, read_windows, review_windows,
)
from tests.support.synthetic_squash_transfer import DESTINATION
from tests.support.synthetic_squash_updates import EARLY


FIRST = replace(PLAN, package="sample_first", key="sample-first-01")
SECOND = replace(PLAN, package="sample_second", key="sample-second-01")
QUALIFYING = replace(_decision(), with_qualification=True)


def _control(key, week):
    return key.document(
        {"clock": OFFSET.to_metadata(), "season_index": 0, "week": week,
         "announcement_week": week - 1, "start_slot": 1},
        SERIES.reference, RULES.reference, POINTS.reference, HOST,
    )


def _setup(server):
    base = _basis()
    document = base.model_copy(update={
        "package_id": "sample_entry_basis", "explicit_scope": ("controls",),
        "children": (*base.children, _control(FIRST, 4), _control(SECOND, 7)),
    })
    apply_package(server, document, calendar=OFFSET)
    return _store(server, _source(), QUALIFYING)


@pytest.mark.pr_critical
def test_previous_pilot_id_imports_but_blocks_preparation(tmp_path):
    path = tmp_path / "custom-id.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        apply_package(server, _basis(), calendar=OFFSET)
        preview = review_windows(server, _source(), _decision())
        raw = json.loads(json.dumps(preview.preview["document"]))
        raw["children"][1]["package_id"] = "synthetic_calendar_windows"
        doc = CanonicalPackageDocument.model_validate_json(json.dumps(raw))
        head = DESTINATION.save(server, DESTINATION.review(server, doc))
        state = saved_packages(server, head)
        projection = CalendarPackageRunAdapter.project_calendar(
            state, package_id="synthetic_calendar_windows",
        )
        assert projection.calendar.events[0].event_id == EARLY.key
        before = _dump(path)
        with pytest.raises(ValueError, match="Calendar event Package identity mismatch"):
            preparation(server)
        assert _dump(path) == before


@pytest.mark.pr_critical
def test_qualification_capacity_is_part_of_package_review(tmp_path):
    path = tmp_path / "capacity.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        apply_package(server, _basis(), calendar=OFFSET)
        old = review_windows(server, _source(), _decision())
        before = _dump(path)
        with pytest.raises(ValueError, match="review is stale"):
            confirm_windows(server, _source(), QUALIFYING, old.fingerprint)
        assert _dump(path) == before


@pytest.mark.pr_critical
def test_preparation_reads_actual_calendar_capacity_after_restart(tmp_path):
    path = tmp_path / "canonical.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        head, original = _setup(server)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        state = saved_packages(server, head)
        assert state == original
        event, _ = read_windows(state)
        assert event.missing_required_point_stages == ["qualification_winner"]
        before = _dump(path)
        prep = preparation(server)
        assert prep.entry_capacity_suggestion.source_package_id == "calendar-2020-2021"
        assert prep.phase == "ranking_snapshot_required"
        capacity = capacity_for(server, state)
        assert capacity.direct_main_slots == 3
        assert capacity.qualification_draw_size == 2 and capacity.qualifier_spots == 1
        assert _dump(path) == before
        print("SAMPLE_PREPARATION", prep.phase, capacity.model_dump(), flush=True)


def _at(view, window, players):
    return Proposal(view["saved_head_revision_id"], window, tuple(players))


def _opening(server):
    head, _ = _setup(server)
    return _open_tour(server, head)


def _open_tour(server, head):
    generation = {
        **GENERATION, "target_pool_size": 6,
        "country_quotas": [{"country_code": code, "count": 3} for code in ("XAA", "XBB")],
    }
    players = prepare_players(server, head, generation=generation)
    view = start_tour(server, players, plans=(FIRST, SECOND, EARLY))
    who = view["players"][0]["player_id"]
    with pytest.raises(ValueError, match="public announcement"):
        propose(server, _at(view, "main", [who]))
    announced = transition(server, view, 0, 3)
    with pytest.raises(ValueError, match="Outside requested"):
        propose(server, _at(announced, "main", [who]))
    return transition(server, announced, 0, 4)


def _before_closing(server):
    view = _opening(server)
    # Choose the two players outside the W4 control before its first rally.
    opening = _at(view, "main", [p["player_id"] for p in view["players"][4:]])
    assert len(propose(server, opening)) == 2
    inputs = saved_inputs(server, opening.head)
    with pytest.raises(ValueError, match="exact publication"):
        bind_at_publication(inputs)
    edition(server, FIRST.key, size=4)
    closing = transition(server, inspect(server), 0, 5)
    anchor = bind_at_publication(saved_inputs(server, closing["saved_head_revision_id"]))
    rows = anchor.ranking_snapshot.rows
    assert [r.points for r in rows] == [120, 60, 30, 30, 0, 0]
    assert set(opening.players) == {r.player_id for r in rows[4:]}
    main = _at(closing, "main", [r.player_id for r in rows[1:4]])
    assert len(propose(server, main)) == 3
    with pytest.raises(ValueError, match="Outside requested"):
        propose(server, replace(main, window="qualification"))
    with pytest.raises(ValueError, match="absent or retired"):
        propose(server, replace(main, players=("outside-this-run",)))
    return (opening, main), anchor


def _qualification(server, checkpoint):
    requests, anchor = checkpoint
    view = inspect(server)
    assert bind_at_publication(saved_inputs(server, view["saved_head_revision_id"])) == anchor
    view = transition(server, view, 0, 6)
    late = _at(view, "qualification", [anchor.ranking_snapshot.rows[0].player_id])
    assert len(propose(server, late)) == 1
    with pytest.raises(ValueError, match="Outside requested"):
        propose(server, replace(late, window="main"))
    requests = (*requests, late)
    with pytest.raises(ValueError, match="still open"):
        review_field(server, view, requests, anchor)
    return transition(server, view, 0, 7), requests


def _check_cut(rows, field, anchor):
    order = tuple(r.player_id for r in anchor.ranking_snapshot.rows)
    assert len(rows) == len({row.player_id for row in rows}) == 6
    assert field.direct_main_player_ids == order[1:4]
    assert field.qualification_player_ids == (order[0], order[4])
    assert field.below_qualification_cut_player_ids == (order[5],)
    assert TournamentEntryFieldResolver.build_initial(
        authority=anchor, applications=reversed(rows), capacity=field.capacity,
    ) == field
    with pytest.raises(ValueError, match="Duplicate Tournament Entry"):
        TournamentEntryFieldResolver.build_initial(
            authority=anchor, applications=(*rows, rows[0]), capacity=field.capacity,
        )
    # Separate hypothetical withdrawal before the draw. Keep the original field intact.
    repaired = TournamentEntryFieldResolver.repair_pre_draw(
        authority=anchor, previous=field, applications=rows, withdrawn_player_ids=(order[1],),
    )
    assert repaired.direct_main_player_ids == (order[0], order[2], order[3])
    assert repaired.qualification_player_ids == order[4:]
    assert not repaired.below_qualification_cut_player_ids
    assert repaired.base_field_fingerprint == field.fingerprint


def _check_draw(anchor, field):
    ticket, draw = draw_proposal(anchor, field)
    assert ticket.entry_field_fingerprint == field.fingerprint
    assert ticket.ranking_snapshot_fingerprint == anchor.ranking_snapshot_fingerprint
    assert draw.draw_input_fingerprint == ticket.fingerprint
    assert ticket.main_seed_player_ids == field.direct_main_player_ids[:1]
    assert ticket.qualification_seed_player_ids == field.qualification_player_ids[:1]
    qualifying, = draw.qualification_brackets
    assert {s.player_id for s in qualifying.slots} == set(field.qualification_player_ids)
    assert {s.player_id for s in draw.main.slots if s.player_id} == set(field.direct_main_player_ids)
    assert [s.placeholder_id for s in draw.main.slots if s.placeholder_id] == ["Q1"]
    return field.fingerprint, ticket.fingerprint, draw.fingerprint


def _check_storage_boundary(server, anchor):
    prep = preparation(server)
    assert prep.valid_submission_count == 0 and not prep.entry_field_ready
    assert not prep.ranking_snapshot_ready and prep.phase == "ranking_snapshot_required"
    with server.app.state.runtime.repository._session_factory() as session:
        store = TournamentRankingSnapshotAuthorityStore(session)
        assert not store.published_rankings(**SCOPE)
        with pytest.raises(ValueError, match="source publication is missing"):
            store.append(anchor)
        session.rollback()
    print("SAMPLE_ENTRY_STORAGE", prep.phase, "native=W5 canonical=missing", flush=True)


def _reject_newer_snapshot(server, view, anchor, field):
    _, tour, _ = saved_inputs(server, view["saved_head_revision_id"])
    week = anchor.ranking_week
    later = exact_publication(tour.rankings, tour.week)
    assert later.ranking_week.week == 8
    assert sum(r.points for r in later.ranking_snapshot.rows) == 480
    assert later.ranking_snapshot_fingerprint != anchor.ranking_snapshot_fingerprint
    with pytest.raises(ValueError, match="not bound"):
        draw_proposal(later, field)
    with pytest.raises(ValueError, match="exactly one"):
        exact_publication((later.ranking_snapshot,), week)
    with pytest.raises(ValueError, match="exactly one"):
        exact_publication((*tour.rankings, anchor.ranking_snapshot), week)
    with pytest.raises(ValueError, match="scope/time mismatch"):
        exact_publication((anchor.ranking_snapshot.model_copy(update={"branch_id": "other"}),), week)
    print("SAMPLE_ENTRY_LATER", later.ranking_snapshot_fingerprint, flush=True)


def _reject_native_binding(server, view, anchor, field):
    # Isolate the ordinary Edition validator. No submit, approve or DB write.
    _, tour, _ = saved_inputs(server, view["saved_head_revision_id"])
    target, = (a for a in tour.editions if a.edition.edition_id == EARLY.key)
    assert not target.submissions and not target.edition.capacity.qualifier_spots
    payload = target.model_dump(mode="json")
    payload["ranking_authority"] = anchor.model_dump(mode="json")
    payload["field"] = field.model_dump(mode="json")
    with pytest.raises(ValueError, match="foreign Edition ranking binding"):
        CalendarEditionAuthority.model_validate_json(json.dumps(payload))


def _reject_changed_requests(server, view, requests, anchor):
    opening, closing, qualifying = requests
    foreign = replace(opening, head="unrelated-revision")
    with pytest.raises(ValueError, match="outside the current Saved lineage"):
        review_field(server, view, (foreign, closing, qualifying), anchor)
    repeated = replace(qualifying, players=(opening.players[0],))
    with pytest.raises(ValueError, match="More than one active application"):
        review_field(server, view, (opening, closing, repeated), anchor)


def _draw_week(server, view, requests, anchor):
    with pytest.raises(ValueError, match="Outside requested"):
        propose(server, replace(requests[-1], head=view["saved_head_revision_id"]))
    rows, field = review_field(server, view, requests, anchor)
    _check_cut(rows, field, anchor)
    proof = _check_draw(anchor, field)
    _check_storage_boundary(server, anchor)
    _reject_native_binding(server, view, anchor, field)
    _reject_changed_requests(server, view, requests, anchor)
    print("SAMPLE_ENTRY_DRAW", anchor.ranking_snapshot_fingerprint, proof, flush=True)
    return proof


@pytest.mark.smoke
@pytest.mark.long_season
def test_saved_publication_drives_read_only_entry_cut_and_both_draws(tmp_path):
    path = tmp_path / "entry.sqlite"
    url = f"sqlite:///{path}"
    with ApiServer(database_url=url) as server:
        checkpoint = _before_closing(server)
    anchor = checkpoint[1]
    with ApiServer(database_url=url) as server:
        view, requests = _qualification(server, checkpoint)
        before = _dump(path)
        proof = _draw_week(server, view, requests, anchor)
        assert _dump(path) == before
        edition(server, SECOND.key, size=4)
        transition(server, inspect(server), 0, 8)
    with ApiServer(database_url=url) as server:
        view = inspect(server)
        before = _dump(path)
        # Reconstruct the W7 proposal from its earlier signed inputs. No late entry.
        replay = bind_at_publication(saved_inputs(server, requests[1].head))
        assert replay == anchor
        rows, field = review_field(server, view, tuple(reversed(requests)), replay)
        _check_cut(rows, field, anchor)
        assert _check_draw(anchor, field) == proof
        _reject_newer_snapshot(server, view, anchor, field)
        _check_storage_boundary(server, anchor)
        assert _dump(path) == before
        print("SAMPLE_ENTRY_REPLAY", "main=3 q=2 reserve=1", proof, flush=True)
