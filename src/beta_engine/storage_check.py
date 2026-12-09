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

from beta_engine.infrastructure.db.storage_health import INTEGRITY_MODES, inspect_storage

EXIT_CODES = {"ok": 0, "warning": 1, "critical": 2}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Read-only Squash Engine storage health check")
    parser.add_argument("database", help="Path to the engine SQLite database file")
    parser.add_argument("--integrity", choices=INTEGRITY_MODES, default="full",
                        help="SQLite integrity check depth (default: full)")
    args = parser.parse_args(argv)
    try:
        report = inspect_storage(args.database, integrity=args.integrity)
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 3
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    return EXIT_CODES[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
