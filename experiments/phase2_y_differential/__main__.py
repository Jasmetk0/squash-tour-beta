"""Run from the Y checkout root with python -m experiments.phase2_y_differential."""

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from .build import BASE, DISABLE, LAB, WORK, build, environment
from .compare import digest, unique
from .performance import summarize
from .phase_report import summarize_phases
from .native import NativeUnavailable
from .runner import FAULTS, MODULE, Lab, load, save, verify_telemetry
from .scenario import generate, valid
from .shrink import minimize

CODES = {
    "PASS": 0,
    "FAIL": 1,
    "NOT RUN": 2,
    "UNSUPPORTED": 3,
    "INFRA ERROR": 4,
    "INCONCLUSIVE": 5,
}
TRIGGERS = {
    "result": "semis",
    "rally": "semis",
    "order": "semis",
    "rng": "semis",
    "command": "semis",
    "ranking": "publish",
    "event": "schedule",
    "revision": "week2",
    "reread": "week2",
}


def parse(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "case", help="quick, medium, replay, long or a scenario JSON file"
    )
    parser.add_argument(
        "--generate", type=int, help="generator seed for quick, medium or replay"
    )
    parser.add_argument("--print-case", action="store_true")
    for side in ("a", "b"):
        parser.add_argument(
            f"--{side}-engine", choices=("python", "msvc", "zig"), default="python"
        )
        parser.add_argument(f"--{side}-disable", choices=DISABLE)
    parser.add_argument(
        "--without-pool",
        action="store_true",
        help="hold MATCH_WORKERS=0 constant on both fast profiles",
    )
    parser.add_argument("--a-ref", default=BASE)
    parser.add_argument("--b-ref", default=BASE)
    parser.add_argument("--a", default="off")
    parser.add_argument("--b", default="off")
    parser.add_argument(
        "--fault", choices=FAULTS, default="none", help="instrument B only"
    )
    parser.add_argument("--pairs", type=int, default=1, help="2 pairs = ABBA")
    parser.add_argument(
        "--timeout", type=int, default=60, help="wall seconds per leg, 1..60"
    )
    parser.add_argument("--disk-mib", type=int, default=256)
    parser.add_argument(
        "--name", default="local", help="local report namespace under Y/work"
    )
    parser.add_argument(
        "--resume", action="store_true", help="reuse sealed matching PASS pairs"
    )
    parser.add_argument("--shrink", type=int, help="maximum fresh pair calls")
    parser.add_argument("--diff-bench", action="store_true")
    return parser.parse_args(argv)


def get_case(args):
    if args.generate is not None:
        if args.case not in ("quick", "medium", "replay"):
            raise ValueError("unknown generator size")
        case = generate(args.generate, args.case)
    else:
        source = (
            LAB / "corpus" / (args.case + ".json")
            if args.case in ("quick", "medium", "replay", "long")
            else Path(args.case)
        )
        if source.stat().st_size > 16384:
            raise ValueError("scenario exceeds format")
        case = json.loads(source.read_bytes(), object_pairs_hook=unique)
    if not valid(case):
        raise ValueError("invalid scenario or command dependency")
    return case


def restore_pair(path, key, case, order, ctx=None):
    """Detect partial writes, mismatched build/input and incomplete coverage."""
    try:
        record = load(path)
        pair = record["pair"]
        if (
            record["seal"] != digest([key, pair])
            or pair["status"] != "PASS"
            or pair["order"] != order
        ):
            return None
        if pair["case_sha256"] != digest(case) or pair["compared"] != len(
            case["operations"]
        ):
            return None
        for side in "AB":
            run = pair["runs"][side]
            if ctx is not None:
                verify_telemetry(ctx[side], run, case)
            if (
                run["status"] != "PASS"
                or run["reason"] != "exit"
                or run["exit_code"] != 0
                or [s["operation"] for s in run["samples"]] != case["operations"]
            ):
                return None
        return pair
    except (OSError, KeyError, ValueError, TypeError):
        return None


def series(lab, case, args, folder, key):
    pairs, reused = [], []
    for index in range(args.pairs):
        entry = folder / f"pair-{index}.json"
        order = "BA" if index % 2 else "AB"
        pair = (
            restore_pair(entry, key, case, order, lab.context) if args.resume else None
        )
        if pair:
            reused.append(index)
        else:
            pair = lab.pair(case, reverse=order == "BA", diff_bench=args.diff_bench)
            save(entry, dict(pair=pair, seal=digest([key, pair])))
        pairs.append(pair)
        if pair["status"] != "PASS":
            break
    status = pairs[-1]["status"]
    output = dict(status=status, pairs=pairs, reused=reused, expected_pairs=args.pairs)
    if status != "PASS":
        output["reason"] = pairs[-1].get("reason")
    if status == "PASS":
        # A=A drift across complete repetitions is never a fresh PASS.
        if (
            len({r["trace_sha256"] for pair in pairs for r in pair["runs"].values()})
            != 1
        ):
            output.update(status="INCONCLUSIVE", reason="repetition drift")
        else:
            output["performance"] = summarize(pairs)
            output["phase_costs"] = summarize_phases(pairs)
    return output


def shrink_case(lab, case, args, folder, context):
    def evaluate(trial):
        pair = lab.pair(trial)
        with (folder / "attempts.jsonl").open("a", encoding="utf-8") as file:
            print(json.dumps(dict(case=trial, pair=pair), allow_nan=False), file=file)
        return pair

    result = minimize(
        case,
        context=context,
        evaluate=evaluate,
        valid=valid,
        cache=folder / "cache",
        budget=args.shrink,
    )
    if result["status"] == "FAIL":
        witness = folder / "witness.json"
        save(witness, result["scenario"])
        result["reproduce"] = [
            "python",
            "-B",
            "-m",
            MODULE,
            witness.relative_to(LAB.parents[1]).as_posix(),
            "--a-ref",
            args.a_ref,
            "--b-ref",
            args.b_ref,
            "--a",
            args.a,
            "--b",
            args.b,
            "--fault",
            args.fault,
            "--timeout",
            str(args.timeout),
            "--disk-mib",
            str(args.disk_mib),
        ]
        if args.without_pool:
            result["reproduce"].append("--without-pool")
        for side in ("a", "b"):
            result["reproduce"].extend(
                [f"--{side}-engine", getattr(args, side + "_engine")]
            )
            if setting := getattr(args, side + "_disable"):
                result["reproduce"].extend([f"--{side}-disable", setting])
    return dict(status=result["status"], shrink=result, reason=result["stop_reason"])


def run(args, case, argv):
    if not re.fullmatch("[a-zA-Z0-9_-]{1,48}", args.name):
        raise ValueError("invalid report name")
    if not (
        1 <= args.timeout <= 60 and 1 <= args.pairs <= 10 and 1 <= args.disk_mib <= 1024
    ):
        raise ValueError("invalid resource limits")
    if args.shrink is not None and not (1 <= args.shrink <= 100 and args.pairs == 1):
        raise ValueError("shrink needs a 1..100 budget and no series")
    if TRIGGERS.get(args.fault, "create") not in case["operations"]:
        raise ValueError("fault target not exercised by this case")
    ctx = dict(
        schema="Y.2",
        environment=environment(),
        fault=args.fault,
        A=build(
            args.a_ref,
            args.a,
            disable=args.a_disable,
            engine=args.a_engine,
            without_pool=args.without_pool,
        ),
        B=build(
            args.b_ref,
            args.b,
            disable=args.b_disable,
            engine=args.b_engine,
            without_pool=args.without_pool,
        ),
        limits=dict(timeout=args.timeout, disk_limit=args.disk_mib << 20),
    )
    # Resolve the actual binary before choosing any result or shrink cache.
    started = time.perf_counter()
    report = None
    try:
        with Lab(ctx) as lab:
            key, folder, report, metadata = report_target(args, case, ctx, argv)
            save(report, dict(**metadata, status="NOT RUN"))
            result = (
                series(lab, case, args, folder, key)
                if args.shrink is None
                else shrink_case(lab, case, args, folder, ctx)
            )
    except NativeUnavailable as error:
        result = dict(status="NOT RUN", reason=str(error))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        result = dict(
            status="INFRA ERROR", reason=type(error).__name__, detail=str(error)[:512]
        )
    except KeyboardInterrupt:
        result = dict(status="INCONCLUSIVE", reason="cancelled")
    if report is None:
        _, _, report, metadata = report_target(args, case, ctx, argv)
    save(report, dict(**metadata, **result, elapsed_s=time.perf_counter() - started))
    return dict(
        status=result["status"],
        report=report.relative_to(LAB.parents[1]).as_posix(),
        first=result.get("pairs", [{}])[-1].get("first"),
        witness=result.get("shrink", {}).get("reproduce"),
        reason=result.get("reason"),
        slow=result.get("performance", {}).get("first_slow"),
    )


def report_target(args, case, ctx, argv):
    key = digest([ctx, case, args.diff_bench, args.shrink is not None])
    folder = WORK / args.name / key
    folder.mkdir(exist_ok=True, parents=True)
    metadata = dict(
        context=ctx,
        case=case,
        case_sha256=digest(case),
        experiment=key,
        command=["python", "-B", "-m", MODULE, *argv],
    )
    return key, folder, folder / "report.json", metadata


def main(argv):
    args = parse(argv)
    try:
        case = get_case(args)
        if args.print_case:
            print(json.dumps(case, indent=2))
            return 0
        summary = run(args, case, argv)
    except (ValueError, subprocess.CalledProcessError) as error:
        summary = dict(status="UNSUPPORTED", reason=str(error)[:256])
    except OSError as error:
        summary = dict(status="INFRA ERROR", reason=type(error).__name__)
    print(json.dumps(summary, allow_nan=False))
    return CODES[summary["status"]]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
