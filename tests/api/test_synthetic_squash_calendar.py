"""Synthetic foreign clocks. Only an explicit date decision creates a local plan."""

from dataclasses import replace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageType, canonical_hash
from tests.api.test_calendar_tour_flow import inspect
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer
from tests.support.synthetic_squash_calendar import Dates, target_clock
from tests.support.synthetic_squash_packages import (
    CATEGORY, CLOCK, HOST, PLAN, POINTS, RULES, SERIES, edition_request, season_setup,
)
from tests.support.synthetic_squash_season import (
    apply_package, history_rows, prepare_players, saved_packages, start_tour,
)
from tests.support.synthetic_squash_selection import (
    Selection, confirm_correction, confirm_selection, preview_selection, review_correction,
)
from tests.support.synthetic_squash_transfer import (
    ORIGIN, create_origin, origin_snapshot, recover_leaf, write_leaf,
)
from tests.support.synthetic_squash_updates import (
    EARLY, SPRING, early_proof, play_registered_spring, second_setup,
)

FAX = RunCalendar.fax_default(start_year=2020, season_count=2)
OFFSET = RunCalendar(52, 35, 2020, 2)
FOREIGN = replace(PLAN, package="other_calendar", key="other-spring")
EXTRA = replace(CATEGORY, package="other_classes", key="independent")
FOREIGN_ID = f"{FOREIGN.package}/{FOREIGN.key}"
EXTRA_ID = f"{EXTRA.package}/{EXTRA.key}"
PROJECTED = f"{EARLY.package}/{EARLY.key}"
CHOSEN = Dates(0, 3, 4)


def _basis(*, with_series=True):
    # The target already owns all unconstrained content. It starts without a Calendar.
    setup = second_setup(season_setup())
    omitted = {PLAN.package}
    if not with_series:
        omitted.add(SERIES.package)
    return CanonicalPackageDocument(
        package_type=PackageType.SETUP, package_id="synthetic_basis", source_version=1,
        provenance={"synthetic": True}, explicit_scope=("without_plans",),
        children=tuple(d for d in setup.children if d.package_id not in omitted),
    )


def _foreign(clock=FAX, week=58, **changes):
    payload = {
        "clock": clock.to_metadata(), "season_index": 0, "announcement_week": week - 1,
        "week": week, "start_slot": 1, **changes,
    }
    return FOREIGN.document(payload, SPRING.reference, RULES.reference, POINTS.reference, HOST)


def _mixed(source):
    return CanonicalPackageDocument(
        package_type=PackageType.SETUP, package_id="synthetic_mixed", source_version=1,
        provenance={"synthetic": True}, explicit_scope=("independent", "plan"),
        children=(EXTRA.document({"discipline": "mens_singles"}), source),
    )


@pytest.mark.pr_critical
@pytest.mark.parametrize("case", [
    (FAX, 58, ["season_start_year_week", "weeks_per_year"], ["announcement", "start"]),
    (FAX, 53, ["season_start_year_week", "weeks_per_year"], ["start"]),
    (FAX, 4, ["season_start_year_week", "weeks_per_year"], []),
    (OFFSET, 4, ["season_start_year_week"], []),
    (replace(CLOCK, start_year=2019), 4, ["start_year"], []),
    (replace(CLOCK, season_count=3), 4, ["season_count"], []),
])
def test_conflicting_clocks_do_not_write_even_when_weeks_fit(tmp_path, case):
    clock, week, changes, outside = case
    path = tmp_path / "conflict.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        head = apply_package(server, _basis())
        source = _foreign(clock, week)
        choice = Selection((FOREIGN_ID,))
        before = _dump(path)
        review = preview_selection(server, source, choice)
        diff = review.impact["dates"][FOREIGN_ID]
        assert diff["clock_changes"] == changes
        assert diff["outside_target"] == outside
        assert diff["target_clock"] == CLOCK.to_metadata()
        assert diff["source"]["start"]["season_week"] == week
        assert len(diff["dependencies"]) == 4
        with pytest.raises(ValueError, match="rescheduling or exclusion"):
            confirm_selection(server, source, choice, review.fingerprint)
        assert before == _dump(path)
        assert len(history_rows(server, head)) == 2


@pytest.mark.pr_critical
def test_conflict_blocks_whole_selection_until_only_independent_category_selected(tmp_path):
    path = tmp_path / "partial.sqlite"
    source = _mixed(_foreign())
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        initial = apply_package(server, _basis())
        before = _dump(path)
        both = Selection((EXTRA_ID, FOREIGN_ID))
        review = preview_selection(server, source, both)
        with pytest.raises(ValueError, match="rescheduling or exclusion"):
            confirm_selection(server, source, both, review.fingerprint)
        only = Selection((EXTRA_ID,))
        partial = preview_selection(server, source, only)
        assert not partial.impact["dates"] and partial.impact["excluded"] == [FOREIGN_ID]
        with pytest.raises(ValueError, match="stale"):
            confirm_selection(server, source, only, review.fingerprint)
        assert _dump(path) == before
        head, saved = confirm_selection(server, source, only, partial.fingerprint)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        assert saved == saved_packages(server, head)
        assert target_clock(server) == CLOCK
        assert recover_leaf(saved, EXTRA.package, 1) == source.children[0]
        assert all(v.package_type != PackageType.CALENDAR for v in saved.package_versions)
        assert [r["revision_id"] for r in history_rows(server, head)] == ["r0", initial, head]


@pytest.mark.pr_critical
def test_invalid_dates_and_stale_decisions_are_read_only(tmp_path):
    path = tmp_path / "dates.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        apply_package(server, _basis())
        before = _dump(path)
        source = _foreign()
        review = review_correction(server, source, CHOSEN)
        _reject_invalid_dates(server, source)
        for changed in (Dates(0, 3, 5), Dates(0, 2, 4), Dates(1, 3, 4)):
            with pytest.raises(ValueError, match="stale"):
                confirm_correction(server, source, changed, review.fingerprint)
        with pytest.raises(ValueError, match="stale"):
            confirm_correction(server, _foreign(FAX, 59), CHOSEN, review.fingerprint)
        assert _dump(path) == before


def _reject_invalid_dates(server, source):
    for date in (Dates(0, 3, 53), Dates(2, 3, 4), Dates(0, 4, 4), Dates(0, 5, 4),
                 Dates(0, 0, 4), Dates(0, True, 4)):
        with pytest.raises(ValueError, match="between|horizon|precede"):
            review_correction(server, source, date)
    for invalid in (_foreign(FAX, 62), _foreign(announcement_week=58),
                    _foreign(qualification_week=54), _foreign(start_slot=2)):
        with pytest.raises(ValueError, match="between|precede|Unreviewed|first slot"):
            review_correction(server, invalid, CHOSEN)


@pytest.mark.pr_critical
def test_missing_series_cannot_be_hidden_by_a_date_change(tmp_path):
    path = tmp_path / "missing.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        apply_package(server, _basis(with_series=False))
        before = _dump(path)
        with pytest.raises(ValueError, match="Unresolved schedule dependencies.*sample_series/spring"):
            review_correction(server, _foreign(), CHOSEN)
        assert _dump(path) == before


@pytest.mark.pr_critical
def test_shorter_source_still_requires_a_choice_and_keeps_w61_authority(tmp_path):
    path = tmp_path / "long-clock.sqlite"
    source = _foreign(CLOCK, 52)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        apply_package(server, _basis(), calendar=FAX)
        choice = Selection((FOREIGN_ID,))
        preview = preview_selection(server, source, choice)
        assert not preview.impact["dates"][FOREIGN_ID]["outside_target"]
        with pytest.raises(ValueError, match="rescheduling or exclusion"):
            confirm_selection(server, source, choice, preview.fingerprint)
        chosen = Dates(0, 57, 58)
        proposal = review_correction(server, source, chosen)
        head, saved = confirm_correction(server, source, chosen, proposal.fingerprint)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        assert target_clock(server) == FAX
        assert saved == saved_packages(server, head)
        assert edition_request(saved, FAX.to_metadata(), plan_key=EARLY)["week"]["week"] == 58
        assert recover_leaf(saved, EARLY.package, 1).provenance["source_dates"]["start"]["year_week"] == 52


def _write_foreign_file(path, output):
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        create_origin(server, calendar=FAX)
        document = _foreign()
        head = ORIGIN.save(server, ORIGIN.review(server, document))
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        original = recover_leaf(origin_snapshot(server, head), FOREIGN.package, 1)
        assert original == document
        return write_leaf(output, original)


def _assert_review(review, original):
    source = review.preview["document"]["provenance"]
    assert source["source_fingerprint"] == original.source_fingerprint
    old = source["source_dates"]
    assert old == Dates(0, 57, 58).positions(FAX)
    assert old["start"]["calendar_year"] == 2021 and old["start"]["year_week"] == 33
    assert old["announcement"]["year_week"] == 32
    assert source["selected_dates"] == CHOSEN.positions(CLOCK)
    assert review.impact["dates"][PROJECTED]["source"] == source["selected_dates"]
    assert not review.impact["plans"][PROJECTED]["missing"]
    print("SAMPLE_DATE_REVIEW", old, source["selected_dates"], flush=True)


def _correct_from_file(server, file):
    apply_package(server, _basis())
    review = review_correction(server, file.read(), CHOSEN)
    _assert_review(review, file.read())
    head, state = confirm_correction(server, file.read(), CHOSEN, review.fingerprint)
    projected = recover_leaf(state, EARLY.package, 1)
    assert projected.provenance == review.preview["document"]["provenance"]
    assert projected.entities[0].references == file.read().entities[0].references
    assert all(v.package_id != FOREIGN.package for v in state.package_versions)
    assert target_clock(server) == CLOCK
    with pytest.raises(ValueError, match="unused destination"):
        review_correction(server, file.read(), CHOSEN)
    return head, state.fingerprint


@pytest.mark.smoke
@pytest.mark.long_season
def test_w61_revision_to_reviewed_w52_edition_survives_restart_and_play(tmp_path):
    source = tmp_path / "w61.sqlite"
    target = tmp_path / "w52.sqlite"
    file = _write_foreign_file(source, tmp_path / "plan.json")
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        head, fingerprint = _correct_from_file(server, file)
    source.unlink()
    file.path.unlink()
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        assert saved_packages(server, head).fingerprint == fingerprint
        view = start_tour(server, prepare_players(server, head), plans=(EARLY,))
        proof = play_registered_spring(server, view)
        assert proof["setup"] == fingerprint
        published = inspect(server)
        assert published["state"]["week"]["week"] == 5
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        reopened = inspect(server)
        assert reopened["saved"] and reopened["tour_fingerprint"] == published["tour_fingerprint"]
        assert early_proof(server, reopened) == proof
        assert target_clock(server) == CLOCK
        print("SAMPLE_DATE_PASS", fingerprint, canonical_hash(proof["sport"]), flush=True)


@pytest.mark.pr_critical
def test_correction_rejects_missing_or_repeated_links_and_wrong_scope(tmp_path):
    path = tmp_path / "references.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        apply_package(server, _basis())
        before = _dump(path)
        source = _foreign()
        plan, = source.entities
        refs = plan.references
        for wrong in (refs[:-1], (*refs[:-1], refs[0]), (*refs, CATEGORY.reference)):
            changed = plan.model_copy(update={"references": wrong})
            with pytest.raises(ValueError, match="complete set of spring references"):
                review_correction(server, source.model_copy(update={"entities": (changed,)}), CHOSEN)
        with pytest.raises(ValueError, match="same plan scope"):
            review_correction(server, source.model_copy(update={"explicit_scope": ("rules",)}), CHOSEN)
        assert before == _dump(path)


@pytest.mark.pr_critical
def test_new_saved_head_invalidates_the_previously_reviewed_dates(tmp_path):
    path = tmp_path / "concurrent.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        apply_package(server, _basis())
        source = _foreign()
        preview = review_correction(server, source, CHOSEN)
        other = _mixed(source)
        selection = Selection((EXTRA_ID,))
        independent = preview_selection(server, other, selection)
        head, state = confirm_selection(server, other, selection, independent.fingerprint)
        before = _dump(path)
        with pytest.raises(ValueError, match="Calendar review is stale"):
            confirm_correction(server, source, CHOSEN, preview.fingerprint)
        assert saved_packages(server, head) == state
        assert _dump(path) == before
