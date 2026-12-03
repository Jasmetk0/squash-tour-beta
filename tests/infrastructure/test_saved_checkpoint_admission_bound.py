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


def read(repository, raw, *, decoder=decode, branch_id="branch", enabled=True, text=None, exact=None):
    return cache.decoded_global_checkpoint_component(repository, raw,
        run_id="run", branch_id=branch_id, decode=decoder, _component_text=text,
        _decoded_saved_json=enabled, _exact_input=exact)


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


# Shape of repositories._saved_revision_validation_signature: row metadata and
# the SHA-256 digests of the exact stored payload/summary bytes.
SIGNATURE = ("revision-1", "run", "branch", 1, None, "initial", "schema", "sha256",
             "content-hash", "2026-12-03T00:00:00", "a" * 64, "b" * 64)


def verdicts(repository):
    return dict(getattr(repository, "_checkpoint_admission_verdicts", {}))


def counting(monkeypatch):
    scans, encodes = [], []
    bound, original = cache._decoded_checkpoint_exceeds_budget, cache.canonical_json

    def scan(component, limit):
        result = bound(component, limit)
        scans.append(result)
        return result

    def encode(value):
        if type(value) is dict and tuple(value) == ("calendar_player_sporting_checkpoint",):
            encodes.append(1)
        return original(value)

    monkeypatch.setattr(cache, "_decoded_checkpoint_exceeds_budget", scan)
    monkeypatch.setattr(cache, "canonical_json", encode)
    return scans, encodes


def test_remembered_excess_is_bound_to_exact_physical_input(monkeypatch):
    raw = component([{"potential_provenance": "x" * 1024, "attributes": [["name", 1]]}])
    monkeypatch.setattr(cache, "MAX_GLOBAL_TOUR_BYTES", 512)
    scans, encodes = counting(monkeypatch)
    decoded = []

    def counted(value):
        decoded.append(1)
        return decode(value)

    repository = repo()
    first = read(repository, raw, decoder=counted, exact=SIGNATURE)
    assert scans == [True] and not encodes
    assert verdicts(repository) == {("run", "branch", 512, SIGNATURE): True}
    first.body["events"].clear()
    # Same exact bytes: neither the scan nor an admission encoding runs again,
    # but the strict decode/check still runs on every read.
    assert read(repository, raw, decoder=counted, exact=SIGNATURE).body == raw["state"]
    assert scans == [True] and not encodes and len(decoded) == 2
    # Different physical bytes (payload digest), revision, Branch or no input:
    # nothing is reused.
    changed_bytes = SIGNATURE[:-2] + ("c" * 64, SIGNATURE[-1])
    read(repository, raw, decoder=counted, exact=changed_bytes)
    read(repository, raw, decoder=counted, exact=("revision-2",) + SIGNATURE[1:])
    read(repository, raw, decoder=counted, exact=None)
    assert scans == [True] * 4
    # A remembered verdict never relaxes the strict scope/hash or decoder checks.
    changed = deepcopy(raw)
    changed["state"]["events"][0]["players"][0]["potential_provenance"] += "!"
    with pytest.raises(ValueError, match="scope/hash"):
        read(repository, changed, decoder=counted, exact=SIGNATURE)
    with pytest.raises(ValueError, match="strict invalid input"):
        read(repository, raw, exact=SIGNATURE,
             decoder=lambda _: (_ for _ in ()).throw(ValueError("strict invalid input")))
    with pytest.raises(ValueError, match="scope/hash"):
        read(repository, raw, decoder=counted, branch_id="foreign", exact=SIGNATURE)
    assert not getattr(repository, "_global_tour_projection_cache", {})


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_remembered_verdict_keeps_exact_cache_boundary(monkeypatch, delta):
    raw = component([{"attributes": [["a", 1]], "potential_provenance": "é" * 100}])
    limit = exact_size(raw) + delta
    monkeypatch.setattr(cache, "MAX_GLOBAL_TOUR_BYTES", limit)
    original, remembered = repo(), repo()
    for _ in range(3):
        assert read(original, raw, enabled=False) == read(remembered, raw, exact=SIGNATURE)
    # Exactly at the limit still fits; one byte above is a miss, as before.
    assert verdicts(remembered) == {("run", "branch", limit, SIGNATURE): delta < 0}
    assert getattr(original, "_global_tour_projection_cache", {}) == getattr(
        remembered, "_global_tour_projection_cache", {})
    scans, encodes = counting(monkeypatch)
    read(remembered, raw, exact=SIGNATURE)
    # A remembered fit still encodes and hashes the actual envelope (cache key).
    assert not scans and encodes == ([] if delta < 0 else [1])


def test_wrong_verdict_cannot_change_value_or_retained_cache(monkeypatch):
    fits = component([])
    big = component([{"potential_provenance": "x" * 1024}])
    monkeypatch.setattr(cache, "MAX_GLOBAL_TOUR_BYTES", 512)
    original, forged = repo(), repo()
    forged._checkpoint_admission_verdicts = {
        ("run", "branch", 512, SIGNATURE): True,             # fitting called oversize
        ("run", "branch", 512, SIGNATURE[:-1] + ("z",)): False,  # oversize called fitting
    }
    assert read(forged, fits, exact=SIGNATURE) == read(original, fits, enabled=False)
    assert read(forged, big, exact=SIGNATURE[:-1] + ("z",)) == read(original, big, enabled=False)
    # The fitting value was decoded strictly without retention; the oversize one
    # was encoded, found too large by its actual size and not retained either.
    assert not getattr(forged, "_global_tour_projection_cache", {})
    assert read(forged, fits) == read(original, fits, enabled=False)


def test_proven_span_records_exact_verdict_without_consulting_it(monkeypatch):
    raw = component([{"potential_provenance": "x" * 1024}])
    monkeypatch.setattr(cache, "MAX_GLOBAL_TOUR_BYTES", 512)
    repository = repo()
    monkeypatch.setattr(cache, "_admission_verdict", lambda *args: pytest.fail("span needs no verdict"))
    read(repository, raw, text=cache.canonical_json(raw), exact=SIGNATURE)
    assert verdicts(repository) == {("run", "branch", 512, SIGNATURE): True}


def test_remembered_verdicts_are_bounded_least_recently_used(monkeypatch):
    raw = component([])
    repository = repo()
    keys = [("revision-%d" % i,) + SIGNATURE[1:] for i in range(cache.MAX_ADMISSION_VERDICTS + 1)]
    for key in keys[:-1]:
        read(repository, raw, exact=key)
    read(repository, raw, exact=keys[0])  # touch the oldest
    read(repository, raw, exact=keys[-1])
    remembered = [key[3] for key in verdicts(repository)]
    assert len(remembered) == cache.MAX_ADMISSION_VERDICTS
    assert keys[0] in remembered and keys[1] not in remembered
