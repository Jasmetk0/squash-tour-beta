"""Compare two synthetic Saved careers on pinned S, S+F, S+M or S+FM.

Run from each worktree with PYTHONPATH=src:. and a new output directory.
Use the same Python-generated reference directory and interpreter build
for comparisons. The legacy contract uses the platform's math and sum.

    python -m tools.phase2_s.determinism python /tmp/ref
    python -m tools.phase2_s.determinism native /tmp/on --compare /tmp/ref
    python -m tools.phase2_s.determinism fallback /tmp/no --compare /tmp/ref

"verify" also requires the compiled module. Add --require-reader-scope on
trees with F. Unpatched trees can validate closed events under legacy math
even for a v3 career. The script records that separately from byte equality.
Process profiling observes the actual generators and arithmetic during play
and inspection. This probe is for correctness, not a performance benchmark.
"""

import argparse
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sys


def configure(mode):
    for key in list(os.environ):
        if key.startswith(("G2_", "SQUASH_GEN2_")):
            del os.environ[key]
    os.environ.update(
        SQUASH_GEN2_NATIVE="1" if mode in ("native", "verify") else "0",
        SQUASH_GEN2_NATIVE_MATCH_RNG={"python": "0", "verify": "verify"}.get(mode, "1"),
        SQUASH_GEN2_CPP_CANONICAL={"python": "off", "verify": "verify"}.get(mode, "on"),
        BETA_ENGINE_MATCH_WORKERS="0",
    )
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()


@contextmanager
def observe():
    """Observe return values and context without replacing any engine functions."""
    from beta_engine.core import numerics_v3, rng, sport_arithmetic

    generators, arithmetic = set(), set()
    factory = rng.match_rng.__code__
    power = sport_arithmetic.stamina_power.__code__

    def sample(frame, event, result):
        if event == "return" and frame.f_code is factory:
            generators.add(type(result).__name__)
        if event == "call" and frame.f_code is power:
            ops = sport_arithmetic._ops.get()
            arithmetic.add("legacy" if ops is None else "v3-python" if ops is numerics_v3 else "v3-native")

    previous = sys.getprofile()
    sys.setprofile(sample)
    try:
        yield generators, arithmetic
    finally:
        sys.setprofile(previous)


def arithmetic_samples(stream):
    """Exact binary64 probes, including cancellation and rounding boundaries."""
    from beta_engine.core import sport_arithmetic as math
    from beta_engine.experiment_gen2.match_rng import active_match_rng

    with active_match_rng(stream=stream):
        values = [
            math.exp(-0.41), math.log(0.6875), math.cos(2.1), math.sqrt(3.0),
            math.total((1.0, 2**-54, -1.0)), math.round_places(2.675, 2),
        ]
        for exponent in (0.7, 2.2):
            values.extend(math.stamina_power(n / 64, exponent) for n in range(65))
    return [value.hex() for value in values]


def create_career(path, v3):
    from beta_engine.application.run_calendar_initial_pool_preview_service import (
        RunCalendarInitialPoolPreviewRequest,
    )
    from beta_engine.core import numerics_v3
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.run_packages import CanonicalPackageDocument
    from beta_engine.experiment_gen2.native_creation import create
    from tests.support.gen2_native import NativeScenario, RankedMain

    scenario = NativeScenario(seed=803, population=24)
    package = RankedMain().document(scenario.calendar)
    inputs = dict(
        name="Phase II S Cup",
        clock=RunCalendar(52, 1, 2030, 2),
        generation=RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world", seed=scenario.seed, target_pool_size=scenario.population,
        ),
        edition_package=CanonicalPackageDocument.model_validate_json(json.dumps(package)),
        weekly_rng="sport-rng.v3" if v3 else None,
        numerics=numerics_v3.VERSION if v3 else None,
    )
    preview = create(path, **inputs)
    result = create(path, **inputs, confirmation=preview["preview_fingerprint"])
    return result["run_id"], result["branch_id"], package["entities"][0]["payload"]


def draw(rt, edition):
    from tests.support.gen2_legacy_rng import CUP, step

    step(rt, "create-edition", "schedule", data=edition)
    rt.save("scheduled")
    for week in (2, 3):
        step(rt, "transition", f"open-{week}")
        rt.save(f"week-{week}")
    players = [p.player_id for p in rt.lifecycle[2].players if p.tour_entry_week][:4]
    step(rt, "submit", "submit", data={"player_ids": players}, edition_id=CUP)
    for action in ("approve", "draw"):
        step(rt, action, action, edition_id=CUP)
    rt.save("drawn")


def play(rt):
    from tests.support.gen2_legacy_rng import CUP, step

    ids = []
    with observe() as (generators, arithmetic):
        for command in ("semis", "final"):
            ids.extend(step(rt, "next-slot", command)["match_ids"])
    assert len(set(ids)) == len(ids) == 3
    rt.save("matches")
    step(rt, "confirm-result", "confirm", edition_id=CUP)
    rt.save("confirmed")
    step(rt, "transition", "open-4")
    rt.save("published")
    return ids, generators, arithmetic


def inspect(rt, ids, path):
    from beta_engine.experiment_gen2.edition_inspection import EditionInspection
    from tests.support.gen2_legacy_rng import CUP, digest

    with observe() as (_, inspection):
        view = EditionInspection().attach(rt, {"edition_evidence": {}, "contributions": {}})
    assert CUP in view["edition_evidence"] and inspection
    matches = []
    with path.open("xb") as file:
        for mid in ids:
            detail = rt.match_detail(mid)
            log = detail.result.rally_log
            assert log.events
            file.write(detail.model_dump_json().encode() + b"\n")
            matches.append(dict(
                id=mid, rallies=len(log.events), sha256=sha256(log.model_dump_json().encode()).hexdigest(),
            ))
    return dict(view=digest(view), matches=matches), inspection


def probe(output, contract, mode, require_scope):
    from beta_engine.domain.players.sport_rng_v3 import world_stream
    from beta_engine.experiment_gen2.native_math import accelerator
    from tests.support.gen2_legacy_rng import L5Runtime, L5Store, audit

    path = output / f"{contract}.sqlite"
    v3 = contract == "sport-rng.v3"
    run, branch, edition = create_career(path, v3)
    with closing(L5Store(path, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, branch)) as rt:
            stream = world_stream(rt.world)
            assert bool(stream) == v3 and rt.world.bootstrap_seed == 803
            samples = arithmetic_samples(stream)
            draw(rt, edition)
        with closing(L5Runtime.open(store, run, branch)) as rt:
            ids, generators, arithmetic = play(rt)
    lineage = audit(path, run, branch, 10)
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
        proof, inspection = inspect(rt, ids, output / f"{contract}.jsonl")
        assert rt.head_root == lineage["revisions"]["published"]["root"]
        print(contract, run, branch, rt.head_root, "rng", generators, "play", arithmetic, "read", inspection)
    expected = "PortableRngV3" if v3 else "DeterministicRng"
    if mode == "native":
        expected = "MatchRngV3" if v3 else "MatchRng"
    elif mode == "verify":
        expected = "CheckedRng"
    assert generators == {expected}, (generators, expected)
    accelerated = accelerator(stream, replay=False) is not None
    math = ("v3-native" if accelerated else "v3-python") if v3 else "legacy"
    assert arithmetic == {math}, (arithmetic, math)
    if arithmetic != inspection:
        print(f"{contract} inspection used a different arithmetic policy", file=sys.stderr)
        if require_scope:
            raise AssertionError((arithmetic, inspection))
    return dict(run=run, branch=branch, lineage=lineage, samples=samples, **proof)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("python", "native", "verify", "fallback"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--require-reader-scope", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions must be enabled")
    if args.compare and not (args.compare / "proof.json").is_file():
        parser.error("--compare must point to a completed reference run")
    args.output.mkdir()
    configure(args.mode)
    from beta_engine.experiment_gen2.native_module import native_status

    print(args.mode, native_status())
    proof = {
        contract: probe(args.output, contract, args.mode, args.require_reader_scope)
        for contract in ("checkpoint.v1", "sport-rng.v3")
    }
    summary = json.dumps(proof, indent=2, allow_nan=False).encode()
    (args.output / "proof.json").write_bytes(summary)
    for name in ("proof.json", "checkpoint.v1.jsonl", "sport-rng.v3.jsonl"):
        actual = (args.output / name).read_bytes()
        print(name, len(actual), sha256(actual).hexdigest())
        if args.compare and actual != (args.compare / name).read_bytes():
            raise SystemExit(f"{name} differs from {args.compare}")


if __name__ == "__main__":
    main()
