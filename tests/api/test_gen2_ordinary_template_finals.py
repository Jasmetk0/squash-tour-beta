"""An ordinary template feeds the existing native Finals Race and match lifecycle."""
import json

import pytest

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_finals_admission import eligible_sources
from beta_engine.experiment_gen2.native_finals_reservation import KIND, NativeFinalsReservation
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from beta_engine.experiment_gen2.ordinary_template_review import (
    ReviewEdition, ReviewScope, native_template_review_input,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, SMALL, _create, _draw, _inspect, _play, _published_results,
    _request, _second, _selection, _source,
)
from tests.experiment_gen2.test_native_finals_reservation import synthetic_document

pytestmark = pytest.mark.pr_critical
MIXED = "synthetic_ordinary_with_finals_package.v1"


def _spec(source, season, week, *, eid="synthetic-finals"):
    example = synthetic_document(CLOCK, chronological=True)
    spec = next(e.payload for e in example.entities if e.entity_kind == KIND)
    at = RunWeekPosition(calendar=CLOCK, season_index=season, week=week).model_dump(mode="json")
    announced = RunWeekPosition(calendar=CLOCK, season_index=season, week=2).model_dump(mode="json")
    return NativeFinalsReservation.model_validate_json(json.dumps({
        **spec, "edition_id": eid, "week": at, "cutoff_week": at, "announcement_week": announced,
        "direct_entry_event_ids": (source,),
    }))


def _mixed(*, second=False):
    first = _selection(_source(CLOCK, SMALL))
    reservation = _spec(EVENT, 0, 11)
    ordinary = (first,)
    finals = (reservation,)
    if second:
        item = _second(season=1, week=9)
        ordinary += (item,)
        finals += (_spec(item.source.edition_id, 1, 11, eid="synthetic-finals-second"),)
    return _request(*ordinary).model_copy(update={"schema_version": MIXED, "finals": finals})


def test_mixed_package_reuses_the_owned_native_shapes_and_keeps_v1_unchanged():
    mixed = _mixed(second=True)
    ordinary = _request(*mixed.editions)
    ordinary_doc = compile_native_template_package(ordinary)
    assert "finals" not in ordinary_doc.provenance["synthetic_ordinary_input"]
    assert ordinary_doc.provenance["synthetic_ordinary_input"]["schema_version"] == "synthetic_ordinary_package.v1"
    mixed_doc = compile_native_template_package(mixed)
    assert tuple(e for e in mixed_doc.entities if e.entity_kind != KIND) == ordinary_doc.entities
    assert mixed_doc.source_fingerprint != ordinary_doc.source_fingerprint
    native = _read_edition_document(mixed_doc.entities, CLOCK, mixed_doc.explicit_scope)
    assert native.all_finals == mixed.finals
    for reservation in mixed.finals:
        feeder, = eligible_sources(native, spec=reservation)
        assert (feeder.edition_id,) == reservation.direct_entry_event_ids
        assert feeder.week.season_index == reservation.week.season_index
    for spec in (mixed.finals[0].model_copy(update={"group_win_points": 8}),
                 mixed.finals[0].model_copy(update={"best_n": 3})):
        changed = mixed.model_copy(update={"finals": (spec, mixed.finals[1])})
        with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
            verify_native_template_package(changed, mixed_doc)


@pytest.mark.parametrize("change", ["legacy", "empty", "wrong-feeder"])
def test_mixed_package_refuses_a_mislabeled_or_foreign_finals(change):
    request = _mixed()
    if change == "legacy":
        update = {"schema_version": "synthetic_ordinary_package.v1"}
        error = "NATIVE_FINALS_PACKAGE_SCHEMA_MISMATCH"
    elif change == "empty":
        update = {"finals": ()}
        error = "NATIVE_FINALS_PACKAGE_SCHEMA_MISMATCH"
    else:
        update = {"finals": (request.finals[0].model_copy(update={"direct_entry_event_ids": ("foreign-open",)}),)}
        error = "Finals direct entry source must be owned"
    with pytest.raises(ValueError, match=error):
        compile_native_template_package(request.model_copy(update=update))


def test_ordinary_approval_cannot_certify_finals_in_the_mixed_package():
    request = _mixed()
    scope = ReviewScope(
        id="synthetic-mixed", first_year=2030, last_year=2030,
        expected_editions=(ReviewEdition(id=EVENT, year=2030),),
    )
    with pytest.raises(ValueError, match="ORDINARY_TEMPLATE_REVIEW_REQUIRES_ORDINARY_ONLY"):
        native_template_review_input(
            request, compile_native_template_package(request), scope=scope, reviews=(), compiler=b"fixture",
        )


def _advance_to_feeder_draw(tour):
    # Both editions are announced together. Only the feeder accepts Entry.
    references = set()
    for week in range(1, 8):
        entries = finish_due(tour, week)
        if week in (4, 5, 6):
            assert len(entries) == 2
            expected = set() if week == 4 else {EVENT}
            assert all(set(r["rankings"]) == expected for r in entries)
            if week >= 5:
                references.update(r["rankings"][EVENT] for r in entries)
            lists = tour.view()["entry_portfolio"]["edition_lists"]
            assert {row["edition_id"] for row in lists} == {EVENT}
        tour.step("transition", f"open-w{week+1}")
        saved = tour.save()
        if week == 1:
            ids = saved["state"]["transitions"][-1]["public_event"]["announced_edition_ids"]
            assert set(ids) == {EVENT, "synthetic-finals"}
    assert len(references) == 1


def _play_and_publish_feeder(tour, edition):
    played = {}
    for phase, rounds in (("q", edition.source.schedule.qualification), ("main", edition.source.schedule.main)):
        tour.step("transition", f"open-{phase}")
        tour.save()
        played[phase] = _play(tour, rounds)
    tour.step("confirm-result", "confirm-feeder", edition_id=EVENT)
    tour.save()
    tour.step("transition", "publish-feeder-open-finals-cut")
    cut = tour.save()
    return played, cut


def _played_feeder(tour, edition):
    _advance_to_feeder_draw(tour)
    drawn = _draw(tour)
    binding, = [r["canonical_binding"] for r in drawn["state"]["editions"] if r["edition"]["edition_id"] == EVENT]
    played, cut = _play_and_publish_feeder(tour, edition)
    assert [len(r) for r in played["q"]] == [4, 2]
    _published_results(cut, played["main"])
    return cut, binding


def _qualify_finals(tour, spec, cut, *, eligible_results=12):
    tour.review("draw", "manual-finalists-forbidden", edition_id=spec.edition_id, expected=409)
    admitted, drawn = finish_due(tour, 11)
    assert (admitted["stage"], drawn["stage"]) == ("finals-admission", "finals-draw")
    admission = admitted["admission"]
    assert admission["reservation_fingerprint"] == spec.fingerprint
    assert admission["source_saved_head"] == cut["saved_head_revision_id"]
    assert admission["race"]["eligible_result_count"] == eligible_results
    ranking = cut["state"]["rankings"][-1]["rows"]
    official = {row["player_id"]: row["points"] for row in ranking}
    assert all(row["race_points"] == official.get(row["player_id"], 0) for row in admission["race"]["rows"])
    feeder = cut["edition_evidence"][EVENT]
    champion, = [r["player_id"] for r in feeder["results"] if r["main_points"] == 100]
    assert admission["direct_winners"] == [[EVENT, champion]]
    players = admission["selection"]["participants"]
    assert [r["seed"] for r in players] == list(range(1, 9))
    assert next(row for row in players if row["player_id"] == champion)["qualification_source"] == "direct_entry"
    saved = tour.view()
    assert saved["entry_portfolio"]["finals"]["participants"] == players
    assert saved["entry_portfolio"]["finals"]["draw_status"] == "draw_saved"
    return saved


def _play_finals(tour, spec):
    match_ids = []
    slots = (*spec.slot_schedule.group_slots, *spec.slot_schedule.knockout_slots)
    for slot, n in zip(slots, (4, 4, 4, 2, 1), strict=True):
        assert tour.view()["next_slot"]["number"] == slot
        answer = tour.step("next-slot", f"finals-slot-{slot}")
        assert len(answer["match_ids"]) == n
        match_ids.extend(answer["match_ids"])
        tour.save()
    assert len(set(match_ids)) == 15
    terminal = answer["completed_editions"][spec.edition_id]
    awards = terminal["prepared_awards"]
    assert len(awards) == 8
    assert sum(a["group_points"] for a in awards) == 12 * spec.group_win_points
    assert sum(a["knockout_points"] for a in awards) == 220
    assert all(a["main_points"] == a["group_points"] + a["knockout_points"] for a in awards)
    confirmed = tour.step("confirm-result", "confirm-finals", edition_id=spec.edition_id)
    assert len(confirmed["results"]) == 8
    tour.save()
    tour.step("transition", "publish-finals")
    published = tour.save()
    ranking = published["state"]["rankings"][-1]["rows"]
    eligible = {r["player_id"] for r in ranking}
    assert {r["player_id"]: r["main_points"] for row in ranking for r in row["counted_results"]
            if r["edition_id"] == spec.edition_id} == {
                a["player_id"]: a["main_points"] for a in awards if a["player_id"] in eligible
            }
    return tuple(match_ids), published


def test_native_w52_template_feeds_race_and_finals(tmp_path):
    request = _mixed()
    spec, = request.finals
    career = _create(tmp_path, request)
    assert career.opening["edition_package"]["finals"]["reservation_fingerprint"] == spec.fingerprint
    with career.serve() as tour:
        cut, binding = _played_feeder(tour, request.editions[0])
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == cut["saved_head_revision_id"]
        drawn = _qualify_finals(tour, spec, cut)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == drawn["saved_head_revision_id"]
        finals_matches, published = _play_finals(tour, spec)
    assert not set(finals_matches).intersection(m["match_id"] for m in cut["edition_evidence"][EVENT]["matches"])
    with career.serve() as tour:
        cold = tour.view()
        assert cold["tour_fingerprint"] == published["tour_fingerprint"]
        assert cold["entry_portfolio"]["finals"] == published["entry_portfolio"]["finals"]
    branch = "mixed-finals-fork"
    career.fork(branch=branch, revision="mixed-finals-fork-root")
    with career.serve(branch=branch) as tour:
        tour.restore(drawn["saved_head_revision_id"])
    with career.serve(branch=branch) as tour:
        assert tour.view()["tour_fingerprint"] == drawn["tour_fingerprint"]
        earliest = tour.step("next-slot", "finals-slot-after-restore")
        assert tuple(earliest["match_ids"]) == finals_matches[:4]
        fork = tour.save()
    assert career.audit(branch=branch)["head"] == fork["saved_head_revision_id"]
    assert career.audit()["head"] == published["saved_head_revision_id"]
    expected_formats = tuple(
        (match_id, spec.group_best_of if i < 12 else spec.knockout_best_of)
        for i, match_id in enumerate(finals_matches)
    )
    _inspect(career, career.source, request, published, binding, group_formats=expected_formats)
    print("W52 mixed portfolio feeder=11 finals_group=12 finals_ko=3 replay=2 restore=1 fork=1")
