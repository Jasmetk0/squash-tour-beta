# Native FAX v0.3 full-season benchmark v3 (#2318)

Stacked on #2317 at `328398146c0b3f7b9a40426f9aa02be25eb5cff5`.
Implementation head: `a3ac85e7ce0c9df835921f92b2a0e4f74268c4a5`. No merge.

## Scope and compatibility

The default benchmark now creates the exact 76-entity FAX v0.3 portfolio
via `build_fax_v03_portfolio_document`. It drives the same native
`resolve-live-entry` (including Finals admission and Draw), `next-slot`,
`confirm-result` and transition commands as native Admin. No detached
Finals simulation remains in this runner. The frozen package owns the
Finals simulation/topology seeds. The old 75-entity package remains
available via `--no-finals`; switching mode on an existing DB, changing
the frozen source, clock, bootstrap seed or population is rejected.
No career is converted or rewritten.

The v3 report separates ordinary and native Finals Saved totals, including
drawn/confirmed editions. The Finals report uses owned admission/Draw
provenance and the exact schedule's authenticated played-match lookups,
including closed history. Scheduled fixtures, already accepted matches,
and walkovers do not inflate session played counts. Native Finals are
included once in persisted and total matches. The old diagnostic count is
always zero. Per-week ordinary and Finals counts remain distinct. The
Finals timer includes admission/Draw, Finals-only slots and confirmation;
mixed slots are counted only in the global slot timer. The final Run week
is now included in weekly telemetry. The v3 Saved digest includes the
native Finals evidence. This is a digest of a Saved position, not a
claim of independently seeded equivalence across different Run identities.

Restore is measured on a separate temporary SQLite online backup. It
checks both the copied final HEAD and the target header components.
The original retained database stays at the reported final HEAD.
Copy time and Restore time are separately reported; open/audit retain
their own measurement. The temporary Restore copy needs additional local
disk space. The reported CPU/RSS scope is main process only.

## Verification

[Actions run 50620570973](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50620570973)
on workflow-only child `df9eba1f4b5cf912a981e9de5a4ed33345761314`:
- 46 safety/history/package/count tests passed (1.89 s).
- 1 real benchmark driver acceptance passed (27.59 s). Synthetic 72-player
  W52 portfolio, two ordinary editions and a Finals. Stop at W10 cutoff,
  reject an incompatible ordinary-only resume, run all 12 group and 3
  knockout matches, confirm, publish W11 Official ranking, audit, restore
  the pre-admission head on a SQLite backup, reopen the original final
  career, resume without new matches. The persisted totals and digest
  remain unchanged, and the original final HEAD/root match the report.
- Initial workflow configuration run 50620477066 failed before any jobs
  were scheduled; replaced with the previously verified workflow pattern.
  No test result was inferred from that attempt.

The real 1,040-player W61 reference season has not been run on this
candidate. The synthetic test does not prove that the real FAX season
will complete, nor is it a speed benchmark for that season. Execute
locally in a private, isolated environment; do not upload proprietary
career databases, player details or logs to public artifacts.

## Next private acceptance

From this candidate, use a fresh independent directory and retain the
database and its associated metadata:

```bash
PYTHONPATH=src:. python tools/bench_fax_v03_full_season.py \
  --players 1040 --seed 2030001 --start-year 2030 --target-ordinal 122 \
  --db /private/isolated/fax-v03-native.sqlite \
  --json-out /private/isolated/fax-v03-native-v3.json
```

The target is exclusive ordinal 122: Season 0 pre-season (61 weeks)
plus Season 1 through W61, the last in-horizon week. Use the same exact
settings and independent retained DB/metadata to resume an interrupted
run; use a different JSON destination. Keep the existing private
reference checkpoint intact: it has a different frozen package.
Require 75 ordinary confirmed editions, 1 Finals confirmed edition,
12 group + 3 knockout played matches (unless explicit sporting walkovers
are present), Saved W56 publication, final-week integrity and independent
replay evidence. Compare per-phase timing, disk/RAM and cold reopen with
the old 75-edition diagnostic baseline only after accounting for the new
actual Finals work. Exact-tie or commitment blockers are legitimate
sporting failures to investigate, not permissions to fabricate results.
