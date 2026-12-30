"""Run a serial, paired Windows experiment in a new private workspace."""

import argparse
import json
import os
from pathlib import Path
import sys

from .accounting import run_process
from .prepare import BASE, LAB, ROOT, require, checkout, sha


def environment(home, work, mode, native, verify):
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {
            "SYSTEMROOT",
            "WINDIR",
            "COMSPEC",
            "PATH",
            "PROCESSOR_ARCHITECTURE",
            "PROCESSOR_IDENTIFIER",
            "NUMBER_OF_PROCESSORS",
            "PROCESSOR_LEVEL",
            "PROCESSOR_REVISION",
            "SYSTEMDRIVE",
        }
    }
    deps = [p for p in sys.path if Path(p).name == "site-packages"]
    env.update(
        PYTHONPATH=os.pathsep.join([str(home / "src"), str(home), str(ROOT), *deps]),
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONHASHSEED="0",
        BETA_ENGINE_MATCH_WORKERS="0",
        TMP=str(work),
        TEMP=str(work),
        TMPDIR=str(work),
        SQUASH_GEN2_PROFILE="fast",
        SQUASH_GEN2_SLOT_WORKERS="1",
        SQUASH_GEN2_NATIVE="1" if native else "0",
        SQUASH_GEN2_MATCH_WORKERS="0"
        if mode == "serial"
        else "verify"
        if verify
        else "1",
    )
    if mode.startswith("cap"):
        env["SQUASH_GEN2_MAX_READERS"] = mode[3:]
    return env


def verify_engine(home):
    require(
        home.is_absolute() and home == home.resolve() and ROOT not in home.parents,
        "private engine required",
    )
    pin = json.loads((home / "pin.json").read_text())
    require(pin["base"] == BASE, "wrong base")
    files = pin.pop("files")
    for rel, expected in files.items():
        path = home / rel
        if path.suffix in {".py", ".pyd", ".hpp", ".cpp"}:
            require(
                home in path.resolve().parents and sha(path) == expected,
                "engine file changed",
            )
    return pin


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("home", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--cases", nargs="+", default=["cup"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[802])
    parser.add_argument("--modes", nargs="+", default=["serial", "stock"])
    parser.add_argument("--pairs", type=int, default=2)
    parser.add_argument("--interval", type=int, default=20)
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    require(
        all(
            mode in {"serial", "stock", "cap1", "cap2", "cap3", "cap4"}
            for mode in args.modes
        ),
        "unknown mode",
    )
    require(all(case.isalnum() for case in args.cases), "invalid case")
    head = checkout()
    home, out = args.home, args.out.resolve()
    require(
        ROOT not in out.parents and home not in out.parents and args.pairs >= 1,
        "external fresh output",
    )
    pin = verify_engine(home)
    out.mkdir(parents=True, exist_ok=False)
    with (out / "rows.jsonl").open("x", encoding="utf-8") as log:
        for case in args.cases:
            for seed in args.seeds:
                reference = None
                for block in range(args.pairs):
                    modes = args.modes if block % 2 == 0 else args.modes[::-1]
                    for order, mode in enumerate(modes):
                        plan = dict(
                            pin,
                            schema="r.v1",
                            head=head,
                            case=case,
                            seed=seed,
                            block=block,
                            order=order,
                            mode=mode,
                            profile=args.profile,
                            verify=args.verify,
                        )
                        work = out / f"{case}-{seed}-{block}-{order}"
                        work.mkdir()
                        output = work / "leg.json"
                        cmd = [
                            sys.executable,
                            "-B",
                            "-P",
                            "-S",
                            "-m",
                            LAB.replace("/", ".") + ".leg",
                            json.dumps(plan),
                            str(output),
                        ]
                        env = environment(
                            home, work, mode, pin["backend"] == "zig", args.verify
                        )
                        run = run_process(
                            cmd,
                            cwd=home,
                            env=env,
                            timeout=60,
                            interval_ms=args.interval,
                        )
                        row = dict(
                            plan,
                            metrics=run["metrics"],
                            status="FAIL",
                            reason=run["reason"],
                            code=run["exit_code"],
                        )
                        if (
                            run["reason"] == "exit"
                            and not run["exit_code"]
                            and output.exists()
                        ):
                            row.update(json.loads(output.read_text()))
                            if reference is None:
                                reference = row["signature"]
                            if reference != row["signature"]:
                                row.update(status="FAIL", reason="sporting difference")
                        log.write(json.dumps(row, allow_nan=False) + "\n")
                        log.flush()
                        print(
                            case,
                            seed,
                            block,
                            mode,
                            row["status"],
                            round(row["metrics"]["wall_ms"]),
                            row.get("spawned"),
                            row.get("accepted"),
                            row.get("free_before_mib"),
                            flush=True,
                        )
                        if row["status"] != "PASS":
                            print(run["excerpt"], file=sys.stderr)
                            raise SystemExit(1)


if __name__ == "__main__":
    main()
