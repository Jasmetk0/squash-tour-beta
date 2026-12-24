"""Reproducible component benchmark for Gen II interning, canonical encoding and L5 hash.

Run with ``PYTHONHASHSEED=0`` (enforced or warned) and optional ``--with-cpp`` when
``_g2_canonical`` is transiently built. Uses only deterministic ``hashlib``-derived
inputs (no ``random`` module) and writes nothing to disk.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import time
import tracemalloc
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from beta_engine.domain import canonical_records
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.replay_scope import replay_value_scope
from beta_engine.experiment_gen2.intern import StreamShare
from beta_engine.experiment_gen2.l5hash import CheckpointHash

WEEKS = 11
PLAYERS = 1040
JOIN_ITERS = 4000
EVENT_COUNT = 250
CPP_ITERS = 3000
REPEATS = 3


class _BenchWeek(BaseModel):
    model_config = ConfigDict(frozen=True)

    week_index: int
    label: str
    players: tuple[PlayerSportingRecord, ...]


class _BenchCheckpoint(BaseModel):
    model_config = ConfigDict(frozen=True)

    schema_version: str = "bench_cp.v1"
    run_id: str = "run-bench"
    branch_id: str = "branch-bench"
    competition_root: str = "root-bench"
    events: tuple[str, ...] = ()


@dataclass(frozen=True)
class BenchConfig:
    weeks: int = WEEKS
    players: int = PLAYERS
    repeats: int = REPEATS
    with_cpp: bool = False


@dataclass(frozen=True)
class BenchSample:
    seconds: float
    peak_bytes: int
    digest: str
    extra: dict[str, object]


def _det_int(tag: str, modulo: int) -> int:
    raw = hashlib.blake2b(tag.encode(), digest_size=8).digest()
    return int.from_bytes(raw, "big") % modulo


def _build_player_record(week: int, idx: int) -> PlayerSportingRecord:
    # ~70% unchanged relative to baseline week 0; distinct objects simulate cold decode.
    source_week = 0 if week == 0 or _det_int(f"chg:{week}:{idx}", 10) < 7 else week
    attrs = tuple(
        (name, 60 + _det_int(f"a:{source_week}:{idx}:{name}", 121))
        for name in CANONICAL_PLAYER_ATTRIBUTES
    )
    timing_choices = ("Early Bloomer", "Standard", "Late Bloomer")
    timing = timing_choices[_det_int(f"t:{idx}", 3)]
    base_form = 90 + _det_int(f"f:{source_week}:{idx}", 40)
    return PlayerSportingRecord.model_construct(
        player_id=f"p{idx:04d}",
        attributes=attrs,
        potential_ovr=120 + _det_int(f"pot:{idx}", 70),
        potential_identity=f"pot-id-{idx:04d}",
        potential_provenance="bench-fixture",
        development_timing=timing,
        current_form=base_form,
        long_term_form_norm=100,
        match_sharpness=95,
        long_term_fatigue=source_week % 20,
        health_state="unsupported",
    )


def _build_weeks(config: BenchConfig) -> list[_BenchWeek]:
    result: list[_BenchWeek] = []
    for week in range(config.weeks):
        players = tuple(_build_player_record(week, idx) for idx in range(config.players))
        result.append(_BenchWeek(week_index=week, label=f"w{week:02d}", players=players))
    return result


def _run_sample(fn, setup) -> BenchSample:
    prepared = setup() if setup is not None else None
    tracemalloc.start()
    t0 = time.perf_counter()
    digest, extra = fn(prepared) if setup is not None else fn()
    elapsed = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return BenchSample(elapsed, peak, digest, extra)


def _verify_samples(samples: list[BenchSample]) -> tuple[str, dict[str, object]]:
    digests = {s.digest for s in samples}
    if len(digests) != 1:
        raise RuntimeError(f"Non-deterministic digests across repeats: {digests}")
    baseline_extra = samples[0].extra
    for sample in samples[1:]:
        if sample.extra != baseline_extra:
            raise RuntimeError("Non-deterministic stats across repeats")
    return samples[0].digest, baseline_extra


def _measure(fn, repeats: int, setup=None) -> tuple[float, int, str, dict[str, object]]:
    samples = [_run_sample(fn, setup) for _ in range(repeats)]
    digest, extra = _verify_samples(samples)
    med_time = statistics.median(s.seconds for s in samples)
    med_peak = int(statistics.median(s.peak_bytes for s in samples))
    return med_time, med_peak, digest, extra


def _verify_intern_roots(weeks: list[_BenchWeek], root_ids: list[int], expected_first: tuple[str, int]) -> None:
    if [id(w) for w in weeks] != root_ids:
        raise RuntimeError("StreamShare replaced a root object identity")
    if weeks[0].players[0].attributes[0] != expected_first:
        raise RuntimeError("StreamShare changed attribute value")


def _intern_digest(weeks: list[_BenchWeek], stats: dict[str, object]) -> str:
    h = hashlib.sha256()
    for week in weeks:
        for player in week.players:
            h.update(f"{player.player_id}:{player.attributes[0][1]}|".encode())
    h.update(json.dumps(stats, sort_keys=True).encode())
    return h.hexdigest()


def _run_intern(weeks: list[_BenchWeek]) -> tuple[str, dict[str, object]]:
    first_attr = weeks[0].players[0].attributes[0]
    expected_first = (first_attr[0], first_attr[1])
    share = StreamShare()
    root_ids = [id(w) for w in weeks]
    for week in weeks:
        share.root(week)
    _verify_intern_roots(weeks, root_ids, expected_first)
    stats = dict(share.stats)
    return _intern_digest(weeks, stats), stats


def _run_canonical(weeks: list[_BenchWeek]) -> tuple[str, dict[str, object]]:
    h = hashlib.sha256()
    total_bytes = 0
    total_core = 0
    with replay_value_scope():
        for w in weeks:
            raw = canonical_records.model_bytes(w)
            raw2, core = canonical_records.model_bytes_and_core(w)
            if raw != raw2:
                raise RuntimeError("model_bytes and model_bytes_and_core diverged")
            total_bytes += len(raw)
            total_core += len(core)
            h.update(raw)
            h.update(core)
    return h.hexdigest(), {"bytes": total_bytes, "core_bytes": total_core}


def _run_join_object() -> tuple[str, dict[str, object]]:
    keys = [
        "branch_id",
        "competition_root",
        "current_form",
        "development_timing",
        "health_state",
        "long_term_fatigue",
        "long_term_form_norm",
        "match_sharpness",
        "player_id",
        "potential_ovr",
        "run_id",
        "schema_version",
        "é_key",
        "ctrl\nkey",
    ]
    members = {k: f'"{i}"'.encode() for i, k in enumerate(keys)}
    h = hashlib.sha256()
    total = 0
    for _ in range(JOIN_ITERS):
        out = canonical_records.join_object(members)
        total += len(out)
        h.update(out)
    return h.hexdigest(), {"bytes": total, "iters": JOIN_ITERS}


def _make_events() -> list[str]:
    events: list[str] = []
    for i in range(EVENT_COUNT):
        size = 3200 if i % 5 == 0 else 240
        body = json.dumps(
            {
                "seq": i,
                "kind": "slot" if i % 2 == 0 else "week",
                "pad": ("x" * size) + f"-{i}",
                "note": "čéřšž",
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        events.append(body)
    return events


def _run_l5hash(events: list[str]) -> tuple[str, dict[str, object]]:
    cp = _BenchCheckpoint(events=())
    tracker = CheckpointHash.start(cp, lambda ev: ev)
    # Feed in chunks and close partway through to exercise both _extend and close.
    mid = len(events) // 2
    fp_mid = tracker.fingerprint(_BenchCheckpoint(events=tuple(events[:mid])))
    tracker.close(events, mid)
    fp_end = tracker.fingerprint(_BenchCheckpoint(events=tuple(events[mid:])))
    expected_mid = _expected_cp_hash(events[:mid])
    expected_end = _expected_cp_hash(events)
    if fp_mid != expected_mid or fp_end != expected_end:
        raise RuntimeError("CheckpointHash digest mismatch against hashlib.sha256")
    return fp_end, {"events": len(events), "mid_fp": fp_mid[:16]}


def _expected_cp_hash(events: list[str]) -> str:
    prefix = b'{"branch_id":"branch-bench","competition_root":"root-bench","events":['
    suffix = b'],"run_id":"run-bench","schema_version":"bench_cp.v1"}'
    h = hashlib.sha256(prefix)
    h.update(",".join(events).encode())
    h.update(suffix)
    return h.hexdigest()


def _ref_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def _cpp_samples() -> tuple[list[object], dict[str, object]]:
    scalars: list[object] = [None, True, False, 0, -42, 2**62, 0.0, -0.0, 3.1415926535, "hello", "é\n\\\""]
    player_dict = {
        "player_id": "p0001",
        "potential_ovr": 155,
        "development_timing": "Standard",
        "current_form": 102,
        "long_term_form_norm": 100,
        "match_sharpness": 94,
        "long_term_fatigue": 7,
        "health_state": "unsupported",
        "attributes": {name: 60 + i for i, name in enumerate(CANONICAL_PLAYER_ATTRIBUTES[:16])},
        "meta": {"note": "čé\tline", "active": True, "score": -0.0},
    }
    return scalars, player_dict


def _encode_checked(encode_fn, value, expected: bytes) -> int:
    out = encode_fn(value)
    if out != expected:
        raise RuntimeError(f"Encoding mismatch for {type(value).__name__}")
    return len(out)


def _cpp_iteration(
    encode_fn,
    scalar_pairs: list[tuple[object, bytes]],
    dict_pairs: list[tuple[object, bytes]],
) -> int:
    total = sum(_encode_checked(encode_fn, val, ref) for val, ref in scalar_pairs)
    total += sum(_encode_checked(encode_fn, val, ref) for val, ref in dict_pairs)
    return total


def _cpp_digest(player_ref: bytes, repeated_ref: bytes, scalar_refs: list[bytes]) -> str:
    h = hashlib.sha256()
    h.update(player_ref)
    h.update(repeated_ref)
    for ref in scalar_refs:
        h.update(ref)
    return h.hexdigest()


def _run_cpp_encode(encode_fn) -> tuple[str, dict[str, object]]:
    scalars, player_dict = _cpp_samples()
    scalar_refs = [_ref_bytes(s) for s in scalars]
    player_ref = _ref_bytes(player_dict)
    repeated = [dict(player_dict) for _ in range(8)]
    repeated_ref = _ref_bytes(repeated)
    scalar_pairs = list(zip(scalars, scalar_refs, strict=True))
    dict_pairs = [(player_dict, player_ref), (repeated, repeated_ref)]
    total = sum(_cpp_iteration(encode_fn, scalar_pairs, dict_pairs) for _ in range(CPP_ITERS))
    return _cpp_digest(player_ref, repeated_ref, scalar_refs), {"bytes": total, "iters": CPP_ITERS}


def _record(name: str, fn, repeats: int, setup=None) -> dict[str, object]:
    secs, peak, digest, extra = _measure(fn, repeats, setup=setup)
    return {
        "name": name,
        "median_s": round(secs, 6),
        "peak_bytes": peak,
        "sha256": digest,
        "extra": extra,
    }


def _parse_args() -> BenchConfig:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weeks", type=int, default=WEEKS)
    parser.add_argument("--players", type=int, default=PLAYERS)
    parser.add_argument("--repeats", type=int, default=REPEATS)
    parser.add_argument("--with-cpp", action="store_true")
    ns = parser.parse_args()
    return BenchConfig(ns.weeks, ns.players, ns.repeats, ns.with_cpp)


def main() -> int:
    config = _parse_args()
    hashseed = os.environ.get("PYTHONHASHSEED", "<unset>")
    weeks = _build_weeks(config)
    events = _make_events()
    results = [
        _record("intern_stream_share", _run_intern, config.repeats, setup=lambda: _build_weeks(config)),
        _record("canonical_model_bytes_and_core", lambda: _run_canonical(weeks), config.repeats),
        _record("canonical_join_object", _run_join_object, config.repeats),
        _record("l5hash_checkpoint_hash", lambda: _run_l5hash(events), config.repeats),
    ]
    if config.with_cpp:
        from beta_engine.experiment_gen2 import _g2_canonical

        results.append(
            _record("cpp_g2_canonical_encode", lambda: _run_cpp_encode(_g2_canonical.encode), config.repeats)
        )
    payload = {
        "pythonhashseed": hashseed,
        "weeks": config.weeks,
        "players": config.players,
        "repeats": config.repeats,
        "results": results,
    }
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
