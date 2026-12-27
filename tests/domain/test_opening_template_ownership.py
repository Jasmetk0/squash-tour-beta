"""Frozen opening notices and selection of their complete Saved packages."""
from types import SimpleNamespace
from typing import get_args

import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.opening_main import OpeningMainTiming
from beta_engine.domain.tournaments.opening_template_package import _slot_sources
from beta_engine.domain.tournaments.ordinary_opening_notice import OpeningNoticeSource, _ARCHIVE_DEPTH
from beta_engine.domain.tournaments.prestart_entry import ANNOUNCEMENT
from beta_engine.domain.tournaments.prestart_participation import PARTICIPATION


def _version(owner, schema="opening_entry_source.v1"):
    return SimpleNamespace(package_id=owner, provenance={"schema": schema})


def _entity(owner, record, kind=PARTICIPATION):
    return SimpleNamespace(source_package_id=owner, source_entity_id=record, entity_kind=kind)


def test_slot_selects_only_owning_packages_in_saved_order():
    east, west = _version("east"), _version("west")
    first = _entity("west", "b")
    second = _entity("east", "a")
    later = _entity("west", "later")
    notice = _entity("east", "notice", ANNOUNCEMENT)
    state = SimpleNamespace(
        package_versions=(east, _version("unrelated"), _version("other", "other.v1"), west),
        entities=(first, _entity("unrelated", "a", ANNOUNCEMENT), notice, second,
                  _entity("other", "a"), later, _entity("unknown", "b")),
    )
    actions = [SimpleNamespace(record_id=r) for r in ("b", "a")]
    assert list(_slot_sources(state, actions)) == [(east, [notice, second]), (west, [first, later])]
    assert list(_slot_sources(state, [])) == []


def test_every_wire_version_has_an_explicit_archive_scope():
    versions = get_args(OpeningNoticeSource.model_fields["schema_version"].annotation)
    assert set(versions) == set(_ARCHIVE_DEPTH)


@pytest.mark.parametrize("version, error", [
    (1, None),
    (2, "OPENING_NOTICE_TIMING_VERSION_MISMATCH"),
    (3, "OPENING_HISTORICAL_SLOTS_REQUIRED"),
    (4, "OPENING_HISTORICAL_PUBLICATION_REQUIRED"),
    (5, "OPENING_HISTORICAL_Q_SLOTS_REQUIRED"),
    (6, "OPENING_COMMITMENT_REQUIRED"),
    (7, "OPENING_COMMITMENT_REQUIRED"),
    (8, "OPENING_COMMITMENT_REQUIRED"),
])
def test_live_v1_wire_data_cannot_be_relabelled(version, error):
    clock = RunCalendar.earth_default(start_year=2030, season_count=2)
    timing = OpeningMainTiming(
        announcement=entry_position(clock, -1), main_open=entry_position(clock, 0), draw=entry_position(clock, 3),
    )
    notice = OpeningNoticeSource(
        schema_version="synthetic_opening_notice.v1", record_id="public", event_id="synthetic-east",
        provenance="Synthetic opening only", timing=timing, source_fingerprint="a" * 64, selection_fingerprint="b" * 64,
    )
    wire = notice.model_copy(update={"schema_version": f"synthetic_opening_notice.v{version}"}).model_dump_json()
    if error is None:
        restored = OpeningNoticeSource.model_validate_json(wire)
        assert restored == notice
        assert restored.resolved_dates(entry_position(clock, 4))["main_close"].ordinal == 1
    else:
        with pytest.raises(ValueError, match=error):
            OpeningNoticeSource.model_validate_json(wire)
