"""Independent order and lifetime checks for the optional Restore observer."""

import copy

import pytest

from tools.gen2_perf_lab.restore_rows import _check_phases, _check_window


@pytest.mark.parametrize("damage", ["read", "order", "bytes", "lost", "object"])
def test_verify_every_row_and_the_exact_adopted_instances(damage):
    items = [object(), object()]
    ids = ["first", "last"]
    before = (dict(zip(ids, items, strict=True)), None)
    readings, encoded = ids.copy(), ids.copy()
    _check_window(ids, readings, encoded, items, None)
    _check_window(ids, readings, encoded, items, before)
    if damage == "read":
        readings.pop()
    elif damage == "order":
        readings.reverse()
    elif damage == "bytes":
        encoded[-1] = "changed"
    elif damage == "lost":
        items.pop()
    else:
        items[0] = object()
    with pytest.raises(ValueError):
        _check_window(ids, readings, encoded, items, before)


@pytest.mark.parametrize(
    "damage",
    [
        "before_position",
        "events",
        "owner",
        "pointer",
        "reads_sha256",
        "encoded_sha256",
        "borrowed",
        "restore",
        "predecoded",
        "parsed",
        "twice",
        "end",
    ],
)
def test_three_matching_checkpoint_observations_required(damage):
    first = {
        "borrowed": True,
        "restore": False,
        "events": 2,
        "owner": "original",
        "pointer": "b",
        "before_position": 3,
        "reads_sha256": "same",
        "encoded_sha256": "same",
        "extra": {"decoded_events": 2},
        "predecoded": 0,
    }
    adopt = {**first, "borrowed": False, "restore": True, "extra": {}, "predecoded": 2}
    fresh = {**copy.deepcopy(first), "borrowed": False}
    rows = [first, adopt, fresh]
    _check_phases(rows)
    if damage == "twice":
        rows += rows
    elif damage == "end":
        rows.pop()
    elif damage == "parsed":
        adopt["extra"]["decoded_events"] = 1
    elif damage in {"restore", "borrowed"}:
        adopt[damage] = not adopt[damage]
    else:
        fresh[damage] = "other"
    with pytest.raises(ValueError):
        _check_phases(rows)
