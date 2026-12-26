"""Paired native Cup. Each phase has a fresh interpreter and an isolated SQLite file."""

import argparse
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from tools.gen2_benchmark_memory import peak_rss_kib


@contextmanager
def measured(report, name):
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        yield
    finally:
        row = report.setdefault(name, [0, 0.0, 0.0, 0])
        row[0] += 1
        row[1] += time.perf_counter() - wall
        row[2] += time.process_time() - cpu
        row[3] = peak_rss_kib()


def _play(rt, report, season):
    from beta_engine.experiment_gen2 import match_workers
    from tests.experiment_gen2.test_gen2_sport_rng_v3 import _draw, _snapshot, _newcomer
    from tests.support.gen2_legacy_rng import CUP, digest, step

    def save(name):
        with measured(report, "save"):
            rt.save(name)

    with measured(report, "draw_week"):
        _draw(rt, "bench")
    if os.environ.get("SQUASH_GEN2_MATCH_WORKERS") == "verify":
        from tests.experiment_gen2.test_gen2_match_workers import _wait

        workers = match_workers._WORKERS
        assert workers and len(workers.children) == 2, "Two child workers unavailable"
        _wait(workers)
    ids = []
    for stage in ("semis", "final"):
        with measured(report, "slots"):
            ids.extend(step(rt, "next-slot", stage)["match_ids"])
    assert len(set(ids)) == 3
    save("matches")
    step(rt, "confirm-result", "confirm", edition_id=CUP)
    save("confirmed")
    step(rt, "transition", "open4")
    save("published")
    report["sport"] = digest(_snapshot(rt, ids, _newcomer(rt))[0])
    report["worker_matches"] = getattr(match_workers._WORKERS, "played", 0)
    width = rt.clock.weeks_per_year
    for ordinal in range(4, width + 1 if season else 9):
        action = "season-transition" if ordinal == width else "transition"
        with measured(report, "weekly"):
            step(rt, action, f"advance-{ordinal}")
        save(f"rev-{ordinal}")
    if season:
        assert rt.cp.week.week == 1 and rt.cp.week.season_index == 1
    report["players"] = len(rt.cp.players)
    report["end"] = digest([p.model_dump(mode="json") for p in rt.cp.players])


def _validate_request(request):
    stage, width, season = request["stage"], request["width"], request["season"]
    if stage not in ("create", "play", "audit"):
        raise ValueError("Invalid trial stage")
    if width not in (52, 61) or type(season) is not bool:
        raise ValueError("Invalid trial request")
    owners = request["owners"]
    if len(owners) != (0 if stage == "create" else 2):
        raise ValueError("Invalid trial owners")
    return stage, width, season, Path(request["path"]), owners


def _child(request):
    stage, width, season, path, owners = _validate_request(request)
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.players.sport_rng_v3 import world_stream
    from beta_engine.experiment_gen2.match_rng import NativeSportMatches
    from beta_engine.experiment_gen2.native_math import accelerator
    from tests.experiment_gen2.test_gen2_sport_rng_v3 import _create
    from tests.support.gen2_legacy_rng import L5Runtime, L5Store, audit

    report = {}
    if stage == "create":
        with measured(report, "opening_through_birth"):
            report["owners"] = _create(path, "bench", width, True)[:2]
    elif stage == "play":
        with measured(report, "cold"):
            store = L5Store(path, run_id=owners[0])
            rt = L5Runtime.open(store, *owners)
        with closing(store), closing(rt):
            stream = world_stream(rt.world)
            match = NativeSportMatches(stream, replay=False)
            report["native_rng"] = match.make is not match.reference
            report["native_math"] = accelerator(stream, replay=False) is not None
            _play(rt, report, season)
    else:
        with measured(report, "root_replay"):
            result = audit(path, *owners, width + 7 if season else 15)
        report["steps"] = result["audit"]["steps"]
        report["bytes"] = path.stat().st_size
    return report


def sample(width, season, native, workers):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_GEN2_"))}
    env.update(SQUASH_GEN2_NATIVE=str(int(native)), SQUASH_GEN2_MAX_READERS="2",
               SQUASH_GEN2_MATCH_WORKERS="verify" if workers else "0",
               SQUASH_GEN2_NATIVE_MATCH_RNG="1", BETA_ENGINE_MATCH_WORKERS="0",
               SQUASH_GEN2_CPP_CANONICAL="on" if native else "off")
    report = {"width": width}
    with tempfile.TemporaryDirectory() as directory:
        path = str(Path(directory) / "cup.sqlite")
        for stage in ("create", "play", "audit"):
            payload = dict(stage=stage, path=path, width=width, season=season, owners=report.get("owners", []))
            result = subprocess.check_output(
                [sys.executable, "-m", "tools.rng_v3.career_trial", "--child"],
                input=json.dumps(payload).encode("ascii"), env=env,
            )
            report.update(json.loads(result))
    del report["owners"]
    assert report["native_rng"] == report["native_math"] == native, report
    assert (report["worker_matches"] > 0) == workers, report
    return report


def main():
    if sys.argv[1:] == ["--child"]:
        print(json.dumps(_child(json.load(sys.stdin))))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=int, choices=(52, 61), required=True)
    parser.add_argument("--season", action="store_true")
    parser.add_argument("--mode", choices=("python", "native", "workers", "pair"), default="pair")
    args = parser.parse_args()
    modes = ("python", "native") if args.mode == "pair" else (args.mode,)
    previous = None
    for mode in modes:
        result = sample(args.width, args.season, mode != "python", mode == "workers")
        if previous:
            for field in ("sport", "end", "steps", "players"):
                assert result[field] == previous[field], field
        print(json.dumps(result), flush=True)
        previous = result


if __name__ == "__main__":
    main()
