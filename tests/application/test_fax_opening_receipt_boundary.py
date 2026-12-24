"""Opening Draw must bind the correct receipt, concurrent applications and WC."""

from types import SimpleNamespace as Record

import pytest

from beta_engine.application.fax_live_entry_draw import (
    _check_cut,
    _opening_receipt,
    _qualification_count,
    _require_draw_owner,
)
from beta_engine.application.fax_opening_history import FIRST_LIVE
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar

pytestmark = pytest.mark.pr_critical


def _receipt():
    command = {"command_id": "w1", "action": "resolve-live-entry"}
    return {
        "command_id": "w1",
        "request": {"command": command},
        "result": {**command, "entry": {"event_id": FIRST_LIVE}},
    }


@pytest.mark.parametrize("target", ["receipt", "request", "result", "action", "cursor", "week"])
def test_draw_rejects_mismatched_opening_receipt(target):
    binding = Record(announcement=Record(event_id=FIRST_LIVE), timing=Record(draw=5))
    receipt = _receipt()
    assert _opening_receipt(receipt, binding, 5, 0)[1] == {"event_id": FIRST_LIVE}
    mutations = {
        "receipt": (receipt, "command_id"),
        "request": (receipt["request"]["command"], "command_id"),
        "result": (receipt["result"], "command_id"),
        "action": (receipt["result"], "action"),
    }
    if target in mutations:
        row, key = mutations[target]
        row[key] = "foreign"
    with pytest.raises(ValueError, match="Missing opening Entry"):
        _opening_receipt(receipt, binding, 4 if target == "week" else 5, int(target == "cursor"))


@pytest.mark.parametrize("key, value", [
    ("event_id", "foreign"), ("entry_window", "qualification"), ("application_count", 2),
])
def test_concurrent_main_cannot_enter_qualification(key, value):
    main = {"event_id": "FAX-ACCEPT-WT-011", "application_count": 1}
    entry = {"schema_version": "fax_opening_week.v1", "main_opening": main, "event_id": FIRST_LIVE}
    command = {"data": {"scope": "fax-opening-week.v1"}}
    q = Record(event_id=FIRST_LIVE, entry_window="qualification")
    other = Record(event_id=main["event_id"], entry_window="main")
    resolution = Record(validations=(q, other))
    assert _qualification_count(command, entry, resolution) == 1
    with pytest.raises(ValueError, match="Live field differs"):
        _qualification_count({}, {**entry, "schema_version": "fax_live_qualification.v1"}, resolution)
    if key == "application_count":
        main[key] = value
    else:
        setattr(other, key, value)
    with pytest.raises(ValueError, match="Invalid concurrent"):
        _qualification_count(command, entry, resolution)


def test_same_draw_week_does_not_authorize_another_branch():
    clock = RunCalendar.fax_default()
    first, draw = entry_position(clock, 0), entry_position(clock, 4)
    slot = Record(run_id="r", branch_id="b", week=first)
    field = Record(run_id="r", branch_id="b", event_id=FIRST_LIVE)
    cut = Record(**vars(field))
    entry = {"week": first.model_dump(mode="json"), "draw_week": draw.model_dump(mode="json")}
    _require_draw_owner(entry, slot, draw, field, cut)
    field.branch_id = "other"
    with pytest.raises(ValueError, match="Live field differs"):
        _require_draw_owner(entry, slot, draw, field, cut)


@pytest.mark.parametrize("key, value", [
    ("wc_policy", "other"), ("submission_batch_fingerprint", None), ("qualification_count", 2),
])
def test_cut_refuses_different_inputs_before_rebuilding_wild_cards(key, value):
    entry = dict(qualification_count=1, submission_batch_fingerprint="batch",
                 wc_policy="fax-next-below-cut.v1")
    entry[key] = value
    with pytest.raises(ValueError, match="Live field differs"):
        _check_cut(entry, 1, Record(fingerprint="batch"), None, None, None)


@pytest.mark.parametrize("change", ["edited", "foreign", "removed", "duplicate", "other_edition"])
def test_opening_draw_binds_a_single_unchanged_source(change):
    from beta_engine.application.fax_native_opening import DRAWS, _original_draw

    original = Record(
        source_package_id=DRAWS, source_entity_id="draw-001", provenance="package",
        content_fingerprint="original", source_baseline_fingerprint="original", payload={"draw": {}},
    )
    packages = Record(entities=[original])
    assert _original_draw(packages, "001") == original.payload
    if change == "removed":
        packages.entities.clear()
    elif change == "duplicate":
        packages.entities.append(original)
    else:
        changes = {
            "edited": ("content_fingerprint", "changed"),
            "foreign": ("provenance", "local"),
            "other_edition": ("source_entity_id", "draw-002"),
        }
        setattr(original, *changes[change])
    with pytest.raises(ValueError):
        _original_draw(packages, "001")


def test_first_live_q_is_not_a_prestart_authority_for_another_edition():
    from collections import Counter

    from beta_engine.application.fax_opening_service import FaxOpeningService

    counts = Counter({(FIRST_LIVE, "main"): 1, ("other", "main"): 1})
    publications = {FIRST_LIVE: "first", "other": "second"}
    with pytest.raises(ValueError, match="Missing opening applications"):
        FaxOpeningService._check_history(None, counts, publications)
    counts[("other", "qualification")] = 1
    assert FaxOpeningService._check_history(None, counts, publications) == "first"


@pytest.mark.parametrize("change", ["wrong_event", "inactive", "main", "duplicate"])
def test_live_entry_proposals_reject_conflicting_authorities(change, monkeypatch):
    from beta_engine.application import fax_first_live_qualification as live

    player = Record(player_id="p", status="active")
    life = Record(players=[player], week=1)
    choice = (player, Record(event_id=FIRST_LIVE), {"value": 1})
    monkeypatch.setattr(live, "require_professional_for_entry", lambda *args: None)
    if change == "wrong_event":
        choice[1].event_id = "other"
    if change == "inactive":
        player.status = "retired"
    proposals = [choice, choice] if change == "duplicate" else [choice]
    main = {"p"} if change == "main" else set()
    with pytest.raises(ValueError, match="Invalid live Entry candidate"):
        live._live_candidates(life, FIRST_LIVE, main, proposals)
