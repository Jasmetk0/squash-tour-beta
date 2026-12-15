"""Read-only, project-wide accounting. Never authenticates, uploads or prunes.

Run 'python -m tools.phase8_budget dry-run' with one private JSON document on
stdin matching plan's arguments. Supply all evidence under the publisher lock.
The caller must refresh it before reserving space. This calculation neither
authenticates evidence nor implements a reservation or grants permission.

Every physical file has a stable id, kind, current size, previous_bytes (all
retained noncurrent versions) and charged_bytes (provider total for this ID,
possibly including versions). Do not list versions again as files. Count
separate physical copies even if content matches. Include pending objects,
trash and diagnostics outside the reference folder. If an amount is unknown,
omit the observation or set it to null and leave coverage incomplete.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter

LIMIT = 30_000_000_000
REUSABLE = {"pack", "index", "catalog", "checkpoint"}
KINDS = REUSABLE | {
    "archive", "history", "diagnostics", "backup", "temporary", "unpublished",
    "trash", "other",
}
SCOPES = KINDS | {"versions", "incomplete_transfers", "all_roots", "all_pages"}


def _amount(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected whole nonnegative bytes")
    return value


def _digest(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("Invalid content digest")
    return value


def _file_id(value):
    if not isinstance(value, str) or not re.fullmatch("[a-zA-Z0-9_-]{1,256}", value):
        raise ValueError("Invalid physical file ID")
    return value


def _count(files):
    totals = Counter()
    seen = {}
    versions = 0
    fields = {"id", "kind", "size", "previous_bytes", "charged_bytes", "sha256"}
    if not isinstance(files, list):
        raise ValueError("Expected inventory list")
    for row in files:
        if (not isinstance(row, dict) or row.keys() - fields
                or not isinstance(row.get("kind"), str) or row["kind"] not in KINDS):
            raise ValueError("Invalid file record")
        file_id = _file_id(row.get("id"))
        if "sha256" in row:
            _digest(row["sha256"])
        size = _amount(row.get("size"))
        previous = _amount(row.get("previous_bytes"))
        charged = _amount(row.get("charged_bytes"))
        if file_id in seen:
            if row != seen[file_id]:
                raise ValueError("Contradictory physical inventory")
            continue
        seen[file_id] = row
        totals[row["kind"]] += max(size + previous, charged)
        versions += previous
    return totals, versions, seen


def _changes(candidates, reuse_ids, files):
    if not isinstance(candidates, dict) or not isinstance(reuse_ids, dict):
        raise ValueError("Expected digest mappings")
    if reuse_ids.keys() - candidates.keys():
        raise ValueError("Unknown reuse claim")
    reused = delta = 0
    for digest, size in candidates.items():
        _digest(digest)
        if not _amount(size):
            raise ValueError("Empty transport object")
        if digest not in reuse_ids:
            delta += size
            continue
        row = files.get(_file_id(reuse_ids[digest]))
        if (row is None or row["kind"] not in REUSABLE or row.get("sha256") != digest
                or row["size"] != size):
            raise ValueError("Unsubstantiated reuse claim")
        reused += size
    return delta, reused


def _gate(peak, extra, free):
    if peak >= LIMIT:
        return "project_limit"
    if extra > free:
        return "account_space"
    return "within_budget"


def plan(inventory: dict, candidates: dict[str, int], *, logical_bytes: int,
         local_bytes: int, reuse_ids: dict[str, str] | None = None) -> dict:
    """Charge all new digests, including the immutable catalog and indexes.

    reuse_ids is optional. Only supply IDs independently verified by the caller
    against exact bytes, identity and access scope. Never infer reuse from names.
    reserved_bytes covers other outstanding writes not yet in the file tally.
    staging_bytes covers extra transient copies above this batch, also unbilled.
    Both must fit free account space. logical_bytes and local_bytes are separate
    caller-provided totals. No provider data or private IDs appear in output.
    """
    if not isinstance(inventory, dict) or not isinstance(inventory.get("coverage", {}), dict):
        raise ValueError("Invalid inventory")
    coverage = inventory.get("coverage", {})
    fields = {"coverage", "files", "account_free_bytes", "reserved_bytes", "staging_bytes"}
    if inventory.keys() - fields or coverage.keys() - SCOPES:
        raise ValueError("Unrecognized inventory fields")
    missing = sorted(scope for scope in SCOPES if coverage.get(scope) is not True)
    totals, versions, files = _count(inventory.get("files", []))
    delta, reused = _changes(candidates, {} if reuse_ids is None else reuse_ids, files)
    report = dict(allowed=False, reason="inventory_incomplete", missing=missing,
                  limit_bytes=LIMIT, logical_bytes=_amount(logical_bytes),
                  local_bytes=_amount(local_bytes), delta_bytes=delta, reused_bytes=reused,
                  observed_bytes=sum(totals.values()), by_kind=dict(totals),
                  previous_bytes_included=versions, physical_files=len(files),
                  physical_bytes=None, peak_bytes=None, projected_bytes=None)
    if "files" not in inventory:
        missing.append("files")
    for key in ("account_free_bytes", "reserved_bytes", "staging_bytes"):
        if inventory.get(key) is None:
            missing.append(key)
        else:
            _amount(inventory[key])
    if missing:
        return report
    used = report["observed_bytes"]
    projected = used + delta + inventory["reserved_bytes"]
    peak = projected + inventory["staging_bytes"]
    reason = _gate(peak, peak - used, inventory["account_free_bytes"])
    # These are advisory proposals only. No automatic cleanup or paid increases.
    advisory = "warning" if peak >= 27_000_000_000 else "notice" if peak >= 24_000_000_000 else None
    report.update(physical_bytes=used, projected_bytes=projected, peak_bytes=peak,
                  reason=reason, allowed=reason == "within_budget", proposed_advisory=advisory)
    return report


# Phase 6, 1,000-player migrated FAX. Never mix native prestart or early
# compression ratios with a long L5 career. Growth rates below are hypotheses.
START = 15_933_440
END = 575_021_056
HORIZONS = (1, 2, 5, 10, 25, 50)
CASES = (
    # Career count, timelines after year one per career, saves/year, players.
    (1, 1, 1, 1000), (1, 1, 4, 1000), (1, 1, 13, 1000), (1, 1, 61, 1000),
    (2, 1, 4, 1000), (5, 1, 4, 1000), (1, 3, 4, 1000),
    (1, 1, 4, 500), (1, 1, 4, 2000),
)


def _index_allowance(size):
    return 16_384 + 128 * ((size + 65_535) // 65_536)


def _model(careers, timelines, frequency, players, growth_pct, rewrite_pct):
    size = START * players // 1000
    annual = (END - START) * players // 1000
    payload = size
    overhead = _index_allowance(size)
    result = []
    for year in range(1, max(HORIZONS) + 1):
        active = timelines if year > 1 else 1
        for step in range(frequency):
            increment = annual * (step + 1) // frequency - annual * step // frequency
            payload += active * (increment + size * rewrite_pct // 100)
            size += increment
            overhead += active * _index_allowance(size)
        if year in HORIZONS:
            result.append(careers * (payload + overhead))
        annual = annual * (100 + growth_pct) // 100
    return result


def scenarios():
    """Sensitivity study in bytes only. No write decision may depend on it."""
    return {
        "source": "038348c85d13369fbbd9b2c5f1c0adb5c29e003b/docs/diagnostics/gen2_phase6/fax-verified.json",
        "measured_l5": {"players": 1000, "W2-open": START, "S2-W2": END},
        "assumptions": [
            "All rows are projections. Only the two input sizes were measured.",
            "One W2-open plus evenly spaced snapshots. Each career has one shared first season.",
            "After year one timelines diverge with no further cross-timeline or cross-career reuse.",
            "Growth and initial bytes proportional to players. No compression gains assumed.",
            "Each checkpoint adds new bytes and the stated fraction of previously present bytes.",
            "Index allowance 16384 B plus 128 B per 64 KiB. No catalogs or other project charges.",
            "Steady cases repeat first-year growth. Stress compounds annual additions by 2 percent.",
        ],
        "years": list(HORIZONS),
        "rows": [
            dict(careers=c, timelines_after_s1=t, checkpoints_per_year=f, players=p,
                 append_only_bytes=_model(c, t, f, p, 0, 0),
                 rewrite_1pct_bytes=_model(c, t, f, p, 0, 1),
                 stress_5pct_bytes=_model(c, t, f, p, 2, 5),
                 full_snapshots_bytes=_model(c, t, f, p, 0, 100))
            for c, t, f, p in CASES
        ],
    }


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate input key")
        result[key] = value
    return result


def _main():
    if sys.argv[1:] == ["scenarios"]:
        return scenarios()
    if sys.argv[1:] != ["dry-run"]:
        raise SystemExit("Expected dry-run or scenarios")
    limit = 16 * 1024 * 1024
    raw = sys.stdin.buffer.read(limit + 1)
    if len(raw) > limit:
        raise SystemExit("Oversize inventory")
    try:
        return plan(**json.loads(raw, object_pairs_hook=_unique))
    except (ValueError, TypeError, RecursionError):
        raise SystemExit("Invalid private inventory. Write blocked.") from None


if __name__ == "__main__":
    result = _main()
    print(json.dumps(result, indent=2))
    if result.get("allowed") is False:
        raise SystemExit(1)
