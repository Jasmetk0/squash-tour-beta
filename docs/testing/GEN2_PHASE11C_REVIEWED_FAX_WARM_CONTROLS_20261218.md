# Phase 11C: bounded warm position read for reviewed FAX W3

This adds an opt-in small backend projection for an already fully authenticated
reviewed FAX W3 only. It does not shorten cold verification or replace the
normal full read when roster, Draws, or match/history evidence is needed.
The existing browser bundle does not yet request the new projection.

GET the branch's `/calendar-tour/reviewed-controls` without query arguments.
The response supplies the existing Managed Snapshot header and exact
Saved/draft position, current week and slot, full Tour and checkpoint
fingerprints needed by the ordinary write routes, and no roster/results
projection. The use of the token grants no new command policy. The handler
checks exact owned Saved header, journal tail and SQLite data version
before/after projection and refuses external writes. It is not available
for ordinary or hidden careers.

Real disposable clone of the exact prior 1,000-player Managed test catalogue,
at W3 post-Restore slot 2 (root
`e1d3c3229b412960011f61d65a5597338daf39ee278a31a7622fcf50dd5ca79a`).
The existing-profile request used the real verified registry. Same warm child,
position and hardware, 4 A and 4 B samples in ABBA/BAAB; A = full GET, B =
minimal GET. Both returned byte-stable projections in their own arm and
exactly equal position tokens, owner, fingerprints, week, slot and Draft
status. The read-only benchmark did not modify any primary file. Then the
minimal response actually drove normal Preview/Execute, played four approved
new matches and explicitly Saved revision
`gen2-saved-f161f49bd3a7447f8c01dd52ed30fdee`; a stale token could not Save.

| Metric | A: full GET | B: control GET |
|---|---:|---:|
| Median loopback elapsed | 444.052 ms | 5.635 ms |
| HTTP body bytes | 1,875,472 | 508 |
| Median observed warm server RSS | 839,740 KiB | 839,740 KiB |

445 ms versus 6 ms is a route/payload-specific local observation, not an
end-to-end Admin, cold-start, RAM or season improvement. Largest child RSS
973,552 KiB including cold startup. Read-phase on-disk primary total
26,218,496 B (source unchanged); the subsequent playing proof wrote only
the disposable clone. Eight focused position and admission controls green.

```bash
PYTHONPATH=src:. python -m tests.api.gen2_managed_fax_controls_benchmark \
  --source-catalogue EXACT_CLOSED_MANAGED_TEST_CATALOGUE --destination NEW_PRIVATE_COPY \
  --review APPROVED_W3_REVIEW_JSON --name 'Phase 11C Generated Four-Edition Witness' \
  --expected-root EXACT_PRETEST_MANAGED_ROOT
```
