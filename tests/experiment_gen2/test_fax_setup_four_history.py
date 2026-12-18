"""Focused Stage5 controls with the existing generated stock Calendar; no simulation."""

from contextlib import closing

import pytest

from beta_engine.application.fax_opening_history import FOLLOWING
from beta_engine.application.fax_prestart_history_proposal import FaxTimingReview
from beta_engine.application.pre_alpha_fax_reference_opening import with_opening_plan
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.domain.tournaments.edition_entry_timing import resolve_entry_timing
from beta_engine.experiment_gen2.fax_neutral_setup import (
    create_neutral_setup,
    install_reviewed_four_edition_prestart_history,
    prepare_four_edition_prestart_review_fingerprint,
)
from beta_engine.experiment_gen2.fax_setup_prestart import (
    _parse_inputs,
    _review_four_release_editions,
    freeze_four_edition_inputs,
    freeze_inputs,
)
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError
from tests.application.test_pre_alpha_fax_acceptance_calendar_source import _source
from tests.experiment_gen2.test_fax_neutral_setup import _owner, _position
from tests.experiment_gen2.test_fax_neutral_setup import reviewed as reviewed_fixture

_IDS = tuple(f"FAX-ACCEPT-WT-{ordinal:03d}" for ordinal in range(1, 5))


def _reviews():
    return {
        eid: FaxTimingReview(
            command_id=f"stage5-{eid}",
            operator_label="Release test",
            audit_reason="Use the separately reviewed stock dates",
        )
        for eid in _IDS
    }


def test_four_review_is_distinct_and_exact():
    tuning, reviews = EntryTuningConfig(), _reviews()
    original = freeze_inputs(tuning, {eid: reviews[eid] for eid in _IDS[:2]})
    four = freeze_four_edition_inputs(tuning, reviews)
    assert original["schema_version"] == "fax_setup_prestart_review_inputs.v1"
    assert set(original) == {"schema_version", "tuning", "timing_reviews"}
    assert _parse_inputs(original)[2] is None
    assert four["schema_version"] == "fax_setup_prestart_four_review_inputs.v1"
    assert _parse_inputs(four) == (tuning, reviews, FOLLOWING)
    four["following"]["editions"][_IDS[2]]["draw"] = 2
    assert FOLLOWING["editions"][_IDS[2]]["draw"] == 1
    with pytest.raises(ValueError, match="exact stock FOLLOWING"):
        _parse_inputs(four)
    with pytest.raises(ValueError, match="one distinct review"):
        freeze_four_edition_inputs(tuning, {eid: reviews[eid] for eid in _IDS[:2]})
    with pytest.raises(ValueError, match="one distinct review"):
        freeze_four_edition_inputs(tuning, {eid: reviews[_IDS[0]] for eid in _IDS})


def test_stock_release_fixture_keeps_original_four_dates(tmp_path):
    request, source = reviewed_fixture.__wrapped__()
    world = source.world_adapter.build_document.return_value
    calendar = with_opening_plan(
        world, _source(tmp_path).build_document(request.season), request.opening_plan
    )
    packages = snapshot_new_run_packages((world, calendar), "run", "branch")
    clock = RunCalendar(61, 37, 2000, 50, schema_version="run_calendar.v1")
    week = RunWeekPosition(calendar=clock, season_index=0, week=1)
    reviewed = _review_four_release_editions(packages, week, FOLLOWING)
    assert tuple(event.event_id for event, _, _ in reviewed) == _IDS
    for index, expected in ((2, (-7, -6, -5, -4, 0, 1)), (3, (-6, -5, -4, -3, 1, 2))):
        event, _, timing = reviewed[index]
        play = RunWeekPosition(
            calendar=clock, season_index=0, week=event.start_season_week
        )
        dates = resolve_entry_timing(timing, play)
        assert (
            tuple(
                dates[key].ordinal
                for key in (
                    "announcement",
                    "main_open",
                    "ranking_publication_week",
                    "qualification_close",
                    "draw",
                )
            )
            + (play.ordinal,)
            == expected
        )
    _, changed, _ = reviewed[2]
    edited = packages.model_copy(
        update={
            "entities": tuple(
                row.model_copy(update={"provenance": "manual"})
                if row == changed
                else row
                for row in packages.entities
            )
        }
    )
    with pytest.raises(ValueError, match="unchanged release-test Edition"):
        _review_four_release_editions(edited, week, FOLLOWING)


def test_four_opt_in_cannot_append_to_wrong_stage_or_a_changed_review(tmp_path):
    path = tmp_path / "neutral.sqlite"
    created = create_neutral_setup(path, display_name="No early four-Edition History")
    tuning, reviews = EntryTuningConfig(), _reviews()
    options = dict(
        **_owner(created),
        expected_head=_position(created),
        tuning=tuning,
        timing_reviews=reviews,
    )
    fingerprint = prepare_four_edition_prestart_review_fingerprint(tuning, reviews)
    with closing(L5Store(path, run_id=options["run_id"])) as store:
        changes = store.db.total_changes
        with pytest.raises(G2ConflictError, match="configuration changed"):
            install_reviewed_four_edition_prestart_history(
                store, **options, expected_review_fingerprint="0" * 64
            )
        with pytest.raises(G2ConflictError, match="requires the v87 Population"):
            install_reviewed_four_edition_prestart_history(
                store, **options, expected_review_fingerprint=fingerprint
            )
        assert store.db.total_changes == changes
