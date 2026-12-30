"""Small synthetic L5 scenario. Import only in a configured child interpreter."""

import json
from pathlib import Path

from beta_engine.application.run_calendar_initial_pool_preview_service import (
    RunCalendarInitialPoolPreviewRequest,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.native_creation import create
from tests.support.gen2_native import NativeScenario, RankedMain


def opening(path: Path, case: dict):
    width = case["weeks"]
    fixture = NativeScenario(
        name="Phase Y Cup",
        population=case["players"],
        seed=case["seed"],
        width=width,
        offset=37 if width == 61 else 1,
    )
    document = RankedMain().document(fixture.calendar)
    args = dict(
        name=fixture.name,
        clock=RunCalendar(width, fixture.offset, fixture.year, fixture.seasons),
        generation=RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world",
            seed=fixture.seed,
            target_pool_size=fixture.population,
        ),
        edition_package=CanonicalPackageDocument.model_validate_json(
            json.dumps(document)
        ),
        weekly_rng=case["rng"],
    )
    preview = create(path, **args)
    if path.exists() or not preview["preview_only"]:
        raise AssertionError("Creation preview published a database")
    created = create(path, **args, confirmation=preview["preview_fingerprint"])
    return created, document["entities"][0]["payload"]
