"""Admission fences for versioned reviewed native campaign windows."""

from copy import deepcopy

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.native_creation import (
    _edition_evidence,
    _read_edition_document,
)
from tests.support.gen2_reviewed_campaign import ReviewedCampaign


def _read(doc):
    document = CanonicalPackageDocument.model_validate(doc)
    clock = RunCalendar.from_metadata(doc["entities"][0]["payload"]["week"]["calendar"])
    return _edition_evidence(document, _read_edition_document(document.entities, clock, document.explicit_scope))


def test_reviewed_template_timeline_is_canonical_not_input_entity_order():
    original = ReviewedCampaign().category()
    reverse = deepcopy(original)
    reverse["entities"].reverse()
    assert _read(original)["groups"] == _read(reverse)["groups"]
    assert [group["template"] for group in _read(original)["groups"]] == [
        "same-week-standard.v1", "shared-qualification.v1", "shared-qualification-main.v1", "same-week-padded.v1",
    ]


def test_overlapping_w52_windows_fail_before_review():
    original = ReviewedCampaign().category()
    for entity in original["entities"]:
        payload = entity["payload"]
        if payload["week"]["week"] == 4:
            payload["week"]["week"] = 10
            payload["announcement_week"]["week"] = 9
    with pytest.raises(ValueError, match="windows must finish"):
        _read(original)


def test_wrong_cardinality_and_unreviewed_window_fail_closed():
    original = ReviewedCampaign().category()
    original["entities"].pop()
    with pytest.raises(ValueError, match="owned Editions in pairs"):
        _read(original)

    original = ReviewedCampaign().category()
    ordinary = next(entity for entity in original["entities"] if entity["source_entity_id"].endswith("w04-a"))
    ordinary["payload"]["qualification_slots"] = [5, 6]
    ordinary["payload"]["main_slots"] = [7, 8]
    with pytest.raises(ValueError, match="exactly one reviewed"):
        _read(original)


def test_campaign_rejects_even_locally_resolved_edition_references():
    original = ReviewedCampaign().category()
    candidate, target, *_ = original["entities"]
    candidate["references"] = [{
        "source_package_id": original["package_id"],
        "source_entity_id": target["source_entity_id"],
        "expected_entity_kind": target["entity_kind"],
    }]
    with pytest.raises(ValueError, match="self-contained exact sources"):
        _read(original)
