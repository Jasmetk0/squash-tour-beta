# Native FAX v0.3 multi-season benchmark v4

Stacked on #2322: opt-in real native multi-season package generation. No sporting rule changes and no mutation of the original reference career.

## Run and resume

```bash
PYTHONPATH=src:. python tools/bench_fax_v03_full_season.py \
  --planned-seasons 2 --players 1040 --seed 2030001 --start-year 2030 \
  --target-ordinal 64 --db /private/isolated/fax-multi.sqlite \
  --json-out /private/isolated/fax-multi-w4.json
```

With two sporting seasons the Run includes a preceding Season 0 and Seasons 1/2 (183 Run weeks; target ordinal 183 if omitted). Target is exclusive processed ordinal; target 64 processes Season 1 W3 and saves Season 1 W4. Resume with identical frozen settings and retained independent DB/metadata; change only target and choose an unused report path. For example target 183 processes through the last in-horizon week. No prehistory is manufactured. The last in-horizon week has no transition; a repeat invocation can inspect that terminal week but cannot count an already Saved match again. Only the diagnostic runner sees this option. `--planned-seasons` accepts 1..49, multi-season requires native Finals and chronological closure. `--chronological-closure` enables the reviewed opt-in for a new single-season native Finals career; omitting it with one season preserves the original v3 package/report/digest shape. Existing single-season or ordinary-only DB cannot be resumed as multi-season. The user must choose a new destination; no forced migration.

v4 uses per-Edition Saved `finals_reservations` with season/cutoff provenance, exact played identities and counts; total ordinary counts subtract all owned Finals exactly once from authenticated closed+open counts. Distinguishes persisted sporting totals from session ordinary/Finals counts and insufficient-field outcomes. `session_by_season` aggregates the phase timings/counters for weeks observed in the invocation, NOT cumulative historical per-season timings. Mixed slots are never charged entirely to Finals. Reopen and authenticated checkpoint audit preserve original HEAD; Restore on SQLite backup targets the latest admitted Finals and labels its Edition. Saved digest includes every Finals without session telemetry; compare same frozen identities only. CPU and peak RSS are main-process scope, not worker aggregate.

## Verification and follow-up

- Focused count, duplicate identity, mixed slots, session aggregation and path/config safety.
- Existing actual single-season benchmark resume/backup Restore.
- Actual generated 72-player synthetic two-Finals career: pause after first Finals, resume through second cutoff, run second Finals, reopen, restore latest cutoff on copy, no-op resume, compare uninterrupted new DB under same source against segmented result.
- Generated W61 real FAX 1,040-player two-season package early match smoke through S1 W3 (not full reference run). No private data/artifacts uploaded; retain only report aggregates in Actions logs. Full reference acceptance remains private; local executor unavailable.

### First benchmark candidate (6c64c13f)

[Actions 50653347115](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50653347115): 44 focused contracts passed, legacy actual benchmark passed. The generated full-size W61 smoke completed at S1 W4 (after S1 W3), with 1,040 players, 152 owned editions, six drawn and three confirmed ordinary editions, 145 persisted matches, both Finals still planned, no insufficient-field outcome. Total wall 146.9938 s (CPU 146.7679 s); S0 preseason 54.4403 s; S1 session 63.7078 s; cold reopen 21.4106 s; checkpoint audit 1.9563 s; process peak 1958.59 MiB; SQLite after checkpoint 109.63 MiB. This is early-season smoke only, not a full-season duration estimate or comparative performance claim.

The actual two-Finals segmented scenario exposed a Restore defect: while pre-validating the second cutoff, recomputation of the previous Finals admission looked up an archived champion using a live-head guard. The detached ancestor necessarily differs from the still-live Branch HEAD. Commit 76d2c503 confines a separate read guard to ancestor decoding, checks the real pointer and SQLite data version before/after closed lookup and at decode completion, requires exact authenticated lineage in native-origin validation, and disables reusable negative match evidence for that scope. Commands and writes retain the original live-head protection. The scope is cleared even on failure. The regression also checks ordinary closed-match access on a detached probe still fails once decoding has ended.

[Corrected candidate Actions 50653828432](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50653828432): all three jobs passed: 44 focused contracts (1.68 s), one legacy actual scenario (26.67 s), one segmented actual scenario (70.90 s). The segmented run verifies 30 Finals matches across two independently owned Finals, restores the second cutoff on a copy, rejects stale closed-match reads after the scoped decode and matches the digest and root of an independently uninterrupted new database. The legacy and segmented tests reported existing SQLAlchemy pool reset deprecation warnings (106 and 300 respectively). The full size smoke above used the pre-fix candidate; the repair changes only detached historical verification and is independently tested on the synthetic two-Finals scenario, not the full-scale reference run.
