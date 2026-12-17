"""Reviewed movement must be sourced from the exact two owned schedules."""

from copy import deepcopy

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import reviewed_package
from tests.support.gen2_native import NativeScenario


@pytest.mark.parametrize(("field", "wrong"), [
    ("after_position", [8, 3]),
    ("by_position", [8, 6]),
    ("from_edition_id", "synthetic-foreign"),
    ("from_site_id", "wrong-venue"),
    ("to_site_id", "wrong-venue"),
])
def test_wrong_or_stale_reviewed_movement_cannot_clear_a_package(field, wrong):
    clock = RunCalendar.from_metadata(NativeScenario(population=24).calendar)
    fixture = reviewed_package(clock).model_dump(mode="json")
    a, b = [item["payload"] for item in fixture["entities"]]
    for source in (a, b):
        source["availability_policy"] = "concrete-same-venue-slots.v1"
    b["site_id"] = "generated-venue-b"
    b["reviewed_transfers"] = [{
        "from_edition_id": a["edition_id"], "from_site_id": a["site_id"], "to_site_id": b["site_id"],
        "after_position": [8, 4], "by_position": [8, 5],
    }]

    def admit(raw):
        doc = CanonicalPackageDocument.model_validate(raw)
        return _read_edition_document(doc.entities, clock, doc.explicit_scope)

    assert len(admit(fixture).editions) == 2
    invalid = deepcopy(fixture)
    invalid["entities"][1]["payload"]["reviewed_transfers"][0][field] = wrong
    with pytest.raises(ValueError, match="does not match the owned venues and full schedule interval"):
        admit(invalid)
