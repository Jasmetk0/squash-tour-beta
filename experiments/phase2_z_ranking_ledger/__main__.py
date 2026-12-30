"""Run with python -B -m experiments.phase2_z_ranking_ledger from the lab root."""
from __future__ import annotations

import argparse
import json
from hashlib import sha256
from pathlib import Path


def check_engine():
    import beta_engine
    root = Path(beta_engine.__file__).resolve().parent
    pins = {
        "experiment_gen2/runtime_l5.py": "d108b242aaf00c194fe3dd19a8697fdd5acfd259d7bacab4e49d803b4ac21be5",
        "domain/rankings/calendar_official.py": "961a7810b7b2023ddbc9bab46f90aa3dc400233700c4413fd52a08c996e13a30",
        "domain/players/calendar_native_ranking_bridge.py":
            "26dd1f2ae7bf96c4b839e506476624813bb45dc50fee7413d296614403c89954",
        "domain/rankings/official.py": "8ecb1e183317c49e6d2e177afe402133518b8a256d24602028fbba805d5f7465",
    }
    for name, digest in pins.items():
        if sha256((root / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() != digest:
            raise RuntimeError(f"Expected I1. Check PYTHONPATH and git archive ({name})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    check = sub.add_parser("check")
    check.add_argument("--seeds", type=int, default=64)
    check.add_argument("--arms", nargs="+", default=["batch", "heap", "ledger"])
    evaluate = sub.add_parser("evaluate")
    evaluate.add_argument("input", type=Path)
    evaluate.add_argument("--arm", default="batch")
    args = parser.parse_args()
    check_engine()
    from . import reference, variants
    if args.action == "check":
        report = reference.run({v: variants.resolve(v) for v in args.arms}, args.seeds)
    else:
        from .inputs import stock, unpack
        raw = args.input.read_bytes()
        expected = stock(**unpack(raw))
        actual = variants.resolve(args.arm)(**unpack(raw))
        reference.compare(expected, actual)
        report = dict(schema="z.output.v1", engine=reference.I1, variant=args.arm,
                      input_sha256=sha256(raw).hexdigest(), fingerprint=actual.fingerprint,
                      snapshot=actual.model_dump(mode="json"))
    text = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if args.out:
        with args.out.open("x", encoding="utf-8") as file:
            print(text, file=file)
    else:
        print(text)


if __name__ == "__main__":
    main()
