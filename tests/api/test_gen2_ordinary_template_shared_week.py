"""An ordinary template keeps Q to Main feeder order inside one native week."""
import pytest

from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRoundPosition, KnockoutRunSchedule
from beta_engine.experiment_gen2.native_commitment_review import ReviewedTransfer
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, inspect_native_ordinary_editions,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_best_n import _assert_best_fifteen_by_edition
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, SMALL, _create, _draw, _entry, _inspect, _play, _published_results,
    _request, _selection, _source,
)

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize("split_q", [False, True], ids=("one-week", "q-closes-on-main-week"))
def test_native_template_plays_qualification_before_main_in_shared_week(tmp_path, split_q):
    source = _source(CLOCK, SMALL)
    q1, q2 = source.schedule.qualification
    week = source.schedule.main[0].week if split_q else q1.week
    q2 = KnockoutRoundPosition(week=week, slot=1 if split_q else 2)
    schedule = KnockoutRunSchedule(
        calendar=CLOCK, qualification=(q1, q2),
        main=tuple(KnockoutRoundPosition(week=week, slot=q2.slot + n) for n in range(1, 4)),
    )
    request = _request(_selection(source.model_copy(update={"schedule": schedule})))
    career = _create(tmp_path, request)
    with career.serve() as tour:
        _entry(tour)
        drawn = _draw(tour)
        tour.step("transition", "open-qualification")
        tour.save()
        qual = _play(tour, (q1,))
        if split_q:
            tour.step("transition", "open-shared-week")
            tour.save()
        qual.extend(_play(tour, (q2,)))
        between = tour.view()
        assert between["next_slot"]["number"] == schedule.main[0].slot
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == between["saved_head_revision_id"]
        main = _play(tour, schedule.main)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        published = tour.save()
    assert [len(r) for r in qual] == [4, 2]
    assert len({mid for round_matches in qual + main for mid in round_matches}) == 11
    rallies = _published_results(published, main)
    assert career.audit()["head"] == published["saved_head_revision_id"]
    row, = drawn["state"]["editions"]
    _inspect(career, career.source, request, published, row["canonical_binding"])
    print(f"W52 rounds Q=W{q1.week.week}/W{q2.week.week} Main=W{week.week} "
          f"matches=11 rallies={rallies} replay=1")


def _two_venue_template_request():
    def item(name, offset, site):
        source = _source(CLOCK, SMALL, event=name)
        schedule = KnockoutRunSchedule.on_one_week(
            week=source.schedule.qualification[0].week,
            qualification=(offset + 1, offset + 2), main=(offset + 3, offset + 4, offset + 5),
        )
        selected = _selection(source.model_copy(update={"schedule": schedule}))
        return selected.model_copy(update={"profile": selected.profile.model_copy(update={"site_id": site})})

    left = item("synthetic-template-transfer-a", 0, "venue-a")
    right = item("synthetic-template-transfer-b", 5, "venue-b")
    transfer = ReviewedTransfer(
        from_edition_id=left.source.edition_id, from_site_id="venue-a", to_site_id="venue-b",
        after_position=(8, 5), by_position=(8, 6),
    )
    right = right.model_copy(update={"reviewed_transfers": (transfer,)})
    return _request(left, right).model_copy(update={"availability_policy": CONCRETE_AVAILABILITY}), transfer


def _check_transfer_binding(request, transfer):
    package = compile_native_template_package(request)
    native = _read_edition_document(package.entities, CLOCK, package.explicit_scope)
    assert native.editions[-1].reviewed_transfers == (transfer,)
    assert "reviewed_transfers" not in request.editions[0].model_dump(mode="json")
    assert "reviewed_transfers" not in package.entities[0].payload


def _reject_shifted_transfer(request, left, right, transfer):
    bad = right.model_copy(update={
        "reviewed_transfers": (transfer.model_copy(update={"after_position": (8, 4)}),),
    })
    bad_request = request.model_copy(update={"editions": (left, bad)})
    assert inspect_native_ordinary_editions(bad_request)[-1].resolved_kind is not None
    with pytest.raises(ValueError, match="Reviewed transfer does not match the owned venues and full schedule interval"):
        compile_native_template_package(bad_request)


def _review_transfers(tour, notes, transfer):
    for week in range(1, 9):
        for entry in finish_due(tour, week):
            notes.extend(entry.get("commitment_review", []))
        tour.step("transition", f"open-w{week+1}")
        tour.save()
    accepted = [note for note in notes if note["kind"] == "reviewed_separate_venue_transfer"]
    assert accepted and all(note["transfer"] == transfer.model_dump(mode="json") for note in accepted)
    shared = max(note["players_in_both_fields"] for note in accepted)
    assert shared > 0
    return shared


def test_template_reviewed_transfer_enables_two_native_editions_at_separate_venues(tmp_path):
    request, transfer = _two_venue_template_request()
    left, right = request.editions
    _check_transfer_binding(request, transfer)

    _reject_shifted_transfer(request, left, right, transfer)

    career = _create(tmp_path, request, players=96)
    rounds_a = (*left.source.schedule.qualification, *left.source.schedule.main)
    rounds_b = (*right.source.schedule.qualification, *right.source.schedule.main)
    notes = []
    with career.serve() as tour:
        shared = _review_transfers(tour, notes, transfer)
        matches_a = _play(tour, rounds_a)
        middle = tour.view()

    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        matches_b = _play(tour, rounds_b)
        for selected in request.editions:
            eid = selected.source.edition_id
            tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
            tour.save()
        tour.step("transition", "publish-venue-results")
        final = tour.save()
    matches = {mid for group in (*matches_a, *matches_b) for mid in group}
    assert len(matches) == 22
    with career.serve() as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == final["saved_head_revision_id"]
        _assert_best_fifteen_by_edition(cold, [(9, left), (9, right)], matches, CLOCK, 9)
    assert career.audit()["head"] == final["saved_head_revision_id"]
    print(f"W52 exact two-venue transfer matches=22 shared_participants={shared} cold_ranking=1 replay=1")
