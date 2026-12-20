# Native FAX v0.3 multi-season benchmark v4

Stacked on #2322: opt-in real native multi-season package generation. No engine rule changes and no mutation of the original reference career.

## Run and resume

```bash
PYTHONPATH=src:. python tools/bench_fax_v03_full_season.py \
  --planned-seasons 2 --players 1040 --seed 2030001 --start-year 2030 \
  --target-ordinal 64 --db /private/isolated/fax-multi.sqlite \
  --json-out /private/isolated/fax-multi-w4.json
```

With two sporting seasons the Run includes a preceding Season 0 and Seasons 1/2 (183 Run weeks; target ordinal 183 if omitted). Target is exclusive processed ordinal; target 64 processes Season 1 W3 and saves Season 1 W4. Resume with identical frozen settings and retained independent DB/metadata; change only target and choose an unused report path. For example target 183 processes through the last in-horizon week. No prehistory is manufactured. The last in-horizon week has no transition; a repeat invocation can inspect that terminal week but cannot count an already Saved match again. Only the diagnostic runner sees this option. `--planned-seasons` accepts 1..49, multi-season requires native Finals and chronological closure. `--chronological-closure` enables the reviewed opt-in for a new single-season native Finals career; omitting it with one season preserves the original v3 package/report/digest shape. Existing single-season or ordinary-only DB cannot be resumed as multi-season. The user must choose a new destination; no forced migration.

v4 uses per-Edition Saved `finals_reservations` with season/cutoff provenance, exact played identities and counts; total ordinary counts subtract all owned Finals exactly once from authenticated closed+open counts. Distinguishes persisted sporting totals from session ordinary/Finals counts and insufficient-field outcomes. `session_by_season` aggregates the phase timings/counters for weeks observed in the invocation, NOT cumulative historical per-season timings. Mixed slots are never charged entirely to Finals. Reopen and authenticated checkpoint audit preserve original HEAD; Restore on SQLite backup targets the latest admitted Finals and labels its Edition. Saved digest includes every Finals without session telemetry; compare same frozen identities only. CPU and peak RSS are main-process scope, not worker aggregate.

## Planned verification

- Focused count, duplicate identity, mixed slots, session aggregation and path/config safety.
- Existing actual single-season benchmark resume/backup Restore.
- Actual generated 72-player synthetic two-Finals career: pause after first Finals, resume through second cutoff, run second Finals, reopen, restore latest cutoff on copy, no-op resume, compare uninterrupted new DB under same source against segmented result.
- Generated W61 real FAX 1,040-player two-season package early match smoke through S1 W3 (not full reference run). No private data/artifacts uploaded; retain only report aggregates in Actions logs. Full reference acceptance remains private; local executor unavailable.
