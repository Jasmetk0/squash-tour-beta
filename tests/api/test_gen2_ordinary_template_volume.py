"""Verify the native compiler at a full synthetic ATP-sized roster."""
from collections import Counter

import pytest

from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_horizon import HORIZON
from tests.api.test_gen2_ordinary_template_package import SMALL, _request, _selection, _source
from tests.domain.test_ordinary_edition_template import award_template


@pytest.mark.smoke
def test_native_template_compiler_roundtrips_1620_synthetic_editions_over_27_seasons():
    first = award_template(SMALL)
    champion, *rest = first.main_awards
    revised = first.model_copy(update={
        "revision": 2, "main_awards": (champion.model_copy(update={"points": 111}), *rest),
    })
    items = []
    for season in range(HORIZON.season_count):
        for week in range(9, 39):
            for lane, offset in enumerate((0, 5), 1):
                eid = f"synthetic-volume-{season:02}-{week:02}-{lane}"
                source = _source(HORIZON, SMALL, event=eid, season=season, week=week)
                season_week = source.schedule.qualification[0].week
                schedule = KnockoutRunSchedule.on_one_week(
                    week=season_week, qualification=(offset+1, offset+2), main=(offset+3, offset+4, offset+5),
                )
                award = first if season < 14 else revised
                items.append(_selection(source.model_copy(update={"schedule": schedule}), award_template=award))
    request = _request(*items, clock=HORIZON)
    package = compile_native_template_package(request)
    decoded = CanonicalPackageDocument.model_validate_json(package.model_dump_json())
    trusted = verify_native_template_package(request, decoded)
    assert package == trusted and len(trusted.entities) == 1_620
    portfolio = _read_edition_document(trusted.entities, HORIZON, trusted.explicit_scope)
    assert Counter(row.week.season_index for row in portfolio.editions) == dict.fromkeys(range(27), 60)
    assert Counter(row.point_table["champion"] for row in portfolio.editions) == {100: 840, 111: 780}
    slots = set()
    for spec in portfolio.editions:
        schedule = spec.schedule()
        positions = {(p.week.ordinal, p.slot) for p in (*schedule.qualification, *schedule.main)}
        assert len(positions) == 5 and not positions.intersection(slots)
        slots.update(positions)
    assert len(slots) == 8_100
    print("W52 synthetic volume seasons=27 compiled_and_read_editions=1620 "
          "format_versions=1 award_versions=2 disjoint_round_positions=8100")
