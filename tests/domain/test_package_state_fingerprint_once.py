"""One content of a Run Package state is encoded once, and any other content on its own."""

import json
import threading

import pytest

from beta_engine.domain import saved_run_package_component as component
from beta_engine.domain.canonical_records import internal_step
from beta_engine.domain.run_packages import AppliedPackageVersion, RunPackageEntity, RunPackageState


def state(payload, branch="branch"):
    entity = RunPackageEntity(
        run_local_id=1, source_package_id="p", source_package_version=1, source_package_fingerprint="a" * 64,
        source_entity_id="e", entity_kind="country", scope="world", payload=payload,
        source_baseline_fingerprint="b" * 64)
    version = AppliedPackageVersion(
        package_type="World", package_id="p", source_version=1, source_fingerprint="a" * 64, provenance={})
    return RunPackageState(run_id="run", branch_id=branch, entities=(entity,), package_versions=(version,))


@pytest.fixture
def computed(monkeypatch):
    """Every complete computation of a fingerprint, in order."""
    component._fingerprints.clear()
    calls, original = [], RunPackageState.fingerprint
    monkeypatch.setattr(RunPackageState, "fingerprint",
                        property(lambda self: calls.append(self) or original.fget(self)))
    yield calls
    component._fingerprints.clear()


def test_equal_content_is_computed_once_whatever_object_holds_it(computed):
    first, second = state({"ž": [1, 2.5, None, True]}), state({"ž": [1, 2.5, None, True]})
    expected = first.fingerprint
    computed.clear()
    assert component.package_state_fingerprint(first) == expected
    assert component.package_state_fingerprint(second) == expected
    assert len(computed) == 1


@pytest.mark.parametrize("left,right", [
    ({"x": 1}, {"x": 1.0}), ({"x": 1}, {"x": True}), ({"x": 0.0}, {"x": -0.0}), ({"x": None}, {}),
    ({"x": "1"}, {"x": 1}), ({"x": [1, 2]}, {"x": [2, 1]}), ({"x": "NaN"}, {"x": float("nan")}),
])
def test_other_content_keeps_its_own_fingerprint(computed, left, right):
    pair = [state(left), state(right)]
    expected = [item.fingerprint for item in pair]
    assert expected[0] != expected[1]
    assert [component.package_state_fingerprint(item) for item in pair * 2] == expected * 2
    assert component.package_state_fingerprint(state(left, "other")) == state(left, "other").fingerprint


def test_content_changed_in_place_is_noticed(computed):
    item = state({"x": [1]})
    before = component.package_state_fingerprint(item)
    item.entities[0].payload["x"].append(2)
    assert component.package_state_fingerprint(item) == item.fingerprint != before


def test_a_changed_saved_component_is_still_refused_after_the_valid_one(computed):
    item = state({"x": 1})
    saved = {"content": {component.RUN_PACKAGE_COMPONENT_KEY: {
        "fingerprint": item.fingerprint, "state": item.model_dump(mode="json")}}}
    scope = {"run_id": "run", "branch_id": "branch"}
    assert component.load_saved_run_package_state(saved, reuse_fingerprint=True, **scope) == item
    damaged = json.loads(json.dumps(saved))
    damaged["content"][component.RUN_PACKAGE_COMPONENT_KEY]["state"]["entities"][0]["payload"]["x"] = 2
    for reuse in (True, True, False):
        with pytest.raises(ValueError, match="fingerprint mismatch"):
            component.load_saved_run_package_state(damaged, reuse_fingerprint=reuse, **scope)


def test_reuse_has_to_be_asked_for(computed):
    item = state({"x": 1})
    saved = {"content": {component.RUN_PACKAGE_COMPONENT_KEY: {
        "fingerprint": item.fingerprint, "state": item.model_dump(mode="json")}}}
    counts = []
    for reuse in ({}, {}, {"reuse_fingerprint": True}, {"reuse_fingerprint": True}):
        computed.clear()
        component.load_saved_run_package_state(saved, run_id="run", branch_id="branch", **reuse)
        counts.append(len(computed))
    assert counts == [1, 1, 1, 0]


def test_an_internal_step_computes_every_fingerprint_itself(computed):
    item = state({"x": 1})
    component.package_state_fingerprint(item)
    token = internal_step.set(True)
    try:
        component.package_state_fingerprint(item)
    finally:
        internal_step.reset(token)
    assert len(computed) == 2


def test_only_a_bounded_number_of_digests_is_kept_and_text_without_utf8_is_not(computed):
    for number in range(component._KNOWN_FINGERPRINTS + 5):
        component.package_state_fingerprint(state({"x": number}))
    assert len(component._fingerprints) == component._KNOWN_FINGERPRINTS
    known = dict(component._fingerprints)
    with pytest.raises(ValueError):
        component.package_state_fingerprint(state({"x": "\ud800"}))
    assert component._fingerprints == known


def test_threads_agree(computed):
    item, found = state({"x": list(range(1000))}), []
    threads = [threading.Thread(target=lambda: found.append(component.package_state_fingerprint(item)))
               for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert set(found) == {item.fingerprint} and len(found) == 8
