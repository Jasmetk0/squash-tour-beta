"""The admission bound can only turn a proven oversize entry into a strict miss."""

from copy import deepcopy
from threading import Lock
from types import SimpleNamespace
import random

import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db import native_fork_source_projection as cache

pytestmark = pytest.mark.pr_critical


def component(records, *, events=None):
    state = {
        "schema_version": "calendar_sporting_checkpoint.v13",
        "events": [{"players": records}] if events is None else events,
    }
    return {"state": state, "fingerprint": canonical_hash(state)}


def exact_size(value):
    return len(cache.canonical_json({"calendar_player_sporting_checkpoint": value}).encode("utf-8"))


def repo():
    return SimpleNamespace(_revision_validation_lock=Lock())


def test_bound_counts_only_real_json_occurrences_and_never_overestimates():
    rng = random.Random(9381)
    atoms = [None, True, False, 0, -0.0, 123, "", "é☃\n\t", '"\\', {"nested": [1, 2]}, []]
    for _ in range(100):
        records = []
        for i in range(rng.randrange(1, 12)):
            records.append({
                "player_id": str(i),
                "potential_provenance": rng.choice(atoms),
                "attributes": [[rng.choice(["é", "a", "", '"\\']), rng.choice(atoms)]
                               for _ in range(rng.randrange(0, 10))],
                "other": rng.choice(atoms),
            })
        # JSON serializes every occurrence, even if the Python value is aliased.
        raw = component([], events=[{"players": records},
            {"advance": {"completed_players": records, "developed_players": records,
                         "recovered_players": records, "target_players": records}}])
        size = exact_size(raw)
        assert not cache._decoded_checkpoint_exceeds_budget(raw, size)
        assert not cache._decoded_checkpoint_exceeds_budget(raw, size + 1)
        for limit in (0, 7, size // 4, size // 2, size - 1):
            if cache._decoded_checkpoint_exceeds_budget(raw, limit):
                assert size > limit


def test_bound_strict_boundary_and_inconclusive_cases():
    # Key "x": 4 chars incl quotes/colon; value "abc": 5 chars.
    raw = component([{"x": "abc"}])
    assert cache._decoded_checkpoint_exceeds_budget(raw, 8)
    assert not cache._decoded_checkpoint_exceeds_budget(raw, 9)
    assert not cache._decoded_checkpoint_exceeds_budget({}, 0)
    assert not cache._decoded_checkpoint_exceeds_budget(component([], events=()), 0)
    assert not cache._decoded_checkpoint_exceeds_budget(component([], events=[None, {"players": "wrong"}]), 0)
    assert not cache._decoded_checkpoint_exceeds_budget(component([], events=[{"players": [None]}]), 0)
    late = component([], events=[None] * 128 + [{"players": [{"x": "a" * 100}]}])
    assert not cache._decoded_checkpoint_exceeds_budget(late, 1)


def decode(raw):
    return SimpleNamespace(schema_version="calendar_sporting_checkpoint.v13",
        run_id="run", branch_id="branch", fingerprint=canonical_hash(raw["state"]),
        body=deepcopy(raw["state"]))


def read(repository, raw, *, decoder=decode, branch_id="branch", enabled=True, text=None):
    return cache.decoded_global_checkpoint_component(repository, raw,
        run_id="run", branch_id=branch_id, decode=decoder, _component_text=text,
        _decoded_saved_json=enabled)


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_exact_cache_boundary_same_as_original(monkeypatch, delta):
    raw = component([{"attributes": [["a", 1]], "potential_provenance": "é" * 100}])
    monkeypatch.setattr(cache, "MAX_GLOBAL_TOUR_BYTES", exact_size(raw) + delta)
    a, b = repo(), repo()
    assert read(a, raw, enabled=False) == read(b, raw)
    assert getattr(a, "_global_tour_projection_cache", {}) == getattr(b, "_global_tour_projection_cache", {})
    if delta >= 0:
        first = read(b, raw)
        first.body["events"].clear()
        assert read(b, raw).body == raw["state"]


def test_proven_oversize_avoids_full_admission_encoding_not_validation(monkeypatch):
    raw = component([{"potential_provenance": "x" * 1024, "attributes": [["name", 1]]}])
    monkeypatch.setattr(cache, "MAX_GLOBAL_TOUR_BYTES", 512)
    repository = repo()
    # Existing fitting entry is untouched by either oversize path.
    fitting = component([])
    read(repository, fitting)
    before = dict(repository._global_tour_projection_cache)
    original = cache.canonical_json
    calls = []

    def forbid_envelope(value):
        if type(value) is dict and tuple(value) == ("calendar_player_sporting_checkpoint",):
            pytest.fail("oversize cache key was encoded")
        return original(value)

    def counted(value):
        calls.append(value["fingerprint"])
        return decode(value)

    monkeypatch.setattr(cache, "canonical_json", forbid_envelope)
    first = read(repository, raw, decoder=counted)
    first.body["events"].clear()
    assert read(repository, raw, decoder=counted).body == raw["state"]
    changed = deepcopy(raw)
    changed["state"]["events"][0]["players"][0]["potential_provenance"] += "!"
    with pytest.raises(ValueError, match="scope/hash"):
        read(repository, changed, decoder=counted)
    with pytest.raises(ValueError, match="scope/hash"):
        read(repository, raw, decoder=counted, branch_id="foreign")
    with pytest.raises(ValueError, match="strict invalid input"):
        read(repository, raw, decoder=lambda _: (_ for _ in ()).throw(ValueError("strict invalid input")))
    assert len(calls) == 4
    assert repository._global_tour_projection_cache == before
    assert not getattr(repo(), "_global_tour_projection_cache", {})


def test_nonopt_in_and_existing_proven_text_keep_original_path(monkeypatch):
    raw = component([{"potential_provenance": "x" * 1024}])
    monkeypatch.setattr(cache, "MAX_GLOBAL_TOUR_BYTES", 512)
    monkeypatch.setattr(cache, "_decoded_checkpoint_exceeds_budget",
                        lambda *args: pytest.fail("bound should not be called"))
    read(repo(), raw, enabled=False)
    read(repo(), raw, text=cache.canonical_json(raw))
