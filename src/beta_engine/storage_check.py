"""Offline storage check: ``python -m beta_engine.storage_check DATABASE``.

For the moment after a crash, a full disk or a failed start, when the engine
itself may not run. Read-only (SQLite ``mode=ro``): it never repairs,
checkpoints, migrates or deletes. Exit status: 0 ok, 1 warning, 2 critical,
3 invalid invocation. Prints one JSON report.
"""

from __future__ import annotations

import argparse
import json
import sys

INTEGRITY_MODES = ("none", "quick", "full")

try:
    from beta_engine.infrastructure.db.storage_health import (
        INTEGRITY_MODES as _GEN1_INTEGRITY_MODES,
    )
    from beta_engine.infrastructure.db.storage_health import (
        inspect_storage,
    )

    INTEGRITY_MODES = _GEN1_INTEGRITY_MODES
except ModuleNotFoundError as _exc:
    if _exc.name != "sqlalchemy":
        raise
    inspect_storage = None  # type: ignore[assignment]

EXIT_CODES = {"ok": 0, "warning": 1, "critical": 2}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Read-only Squash Engine storage health check")
    parser.add_argument("database", help="Path to the engine SQLite database file")
    parser.add_argument("--integrity", choices=INTEGRITY_MODES, default="full",
                        help="SQLite integrity check depth (default: full)")
    parser.add_argument("--gen2-l5", action="store_true",
                        help="Inspect a Gen II-L5 store (gen2_l5_storage_health.v1)")
    parser.add_argument("--verify-blobs", action=argparse.BooleanOptionalAction, default=True,
                        help="With --gen2-l5, decompress and SHA-256 verify blobs (default: enabled)")
    parser.add_argument("--run-id", default=None,
                        help="With --gen2-l5, require l5_meta.run_id to match this Run identifier")
    args = parser.parse_args(argv)
    if not args.gen2_l5 and (args.run_id is not None or args.verify_blobs is False):
        print(
            json.dumps(
                {
                    "status": "error",
                    "message": "--verify-blobs/--no-verify-blobs and --run-id require --gen2-l5",
                }
            ),
            file=sys.stderr,
        )
        return 3
    try:
        if args.gen2_l5:
            from beta_engine.experiment_gen2.l5_storage_health import inspect_l5_storage

            report = inspect_l5_storage(
                args.database,
                integrity=args.integrity,
                verify_blobs=args.verify_blobs,
                run_id=args.run_id,
            )
        else:
            checker = inspect_storage
            if checker is None:
                from beta_engine.infrastructure.db.storage_health import (
                    inspect_storage as checker,
                )

            report = checker(args.database, integrity=args.integrity)
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 3
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    return EXIT_CODES[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
