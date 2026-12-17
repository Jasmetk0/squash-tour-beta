# Gen II Phase 10I: staggered 256-player synthetic campaign

This is a distinct, supervised Linux run using the normal native Gen II
Admin HTTP endpoints and its actual SQLite/MatchEngine, not mocks. It uses
reviewed input fields, not player AI or automatic admission. The untouched
product source is `f0a27cce39bc53725ba549cfa4b545c9b78966d4`. Exact
measurement harness checkout is `356f1f4f45ddb8d35537331484dbe1e08a7bf506`.

S1 schedules windows at W4/12/28/52 and S2 at W6/18/35/52. This deliberately
differs from the prior one-year trials, producing staggered point-expiry
edges. Shared-slot, cross-week and padded compositions each go through the
signed real product lifecycle. The qualifier witness matches real Q-final
winner IDs to Main participants at their exact calendar coordinates. Unit
tests reject a substituted winner or overlapping Q/Main coordinates.

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.observe_campaign \
  --progress PROGRESS.jsonl --trace RESOURCES.jsonl --log SERVER.log -- \
  python -m tools.gen2_controlled_bench.reviewed_three_seasons \
  --players 256 --played-seasons 2 --stagger-two --progress PROGRESS.jsonl
```

| First season checkpoint | Elapsed | Actual games cumulative | Actual Q winners appearing in Main in window | Saved revisions |
| --- | ---: | ---: | ---: | ---: |
| W4 | 21.307 s | 12 | 2 | 9 |
| W12 | 47.822 s | 24 | 2 | 24 |
| W28 | 83.643 s | 39 | 3 | 46 |
| W52 | 146.532 s | 79 | 8 | 74 |

W52 signed clean head `gen2-saved-13e1e7026c39476794a4dbba70bf1cfe`,
root `437eacfb7bc0c4be98fbfb7be4f285a76a9ab5d03136c70ae5f4bbb4b7a6118f`,
SQLite 28,999,680 B. These are milestones, not the terminal replay signal.

## First season publication and cold reopen

At cumulative **195.784 s**, S2 W1 reopened with exactly the saved sporting
projection, S1 in completed seasons, 79 games across 8 editions, and 87
official active ranking contributions. The 29,437,952 B clean benchmark
checkpoint has a separate local WAL-aware snapshot of the same head
`gen2-saved-3b1da553b75a4ca485796c5c0e65be5d` and signed root
`86f11cc1c286c94ed00035c91a0980d7d50f21a4376eec2291f753ed0fcdcb56`;
SQLite quick check passed and no drafts were left. Source SQLite SHA-256:
`4aa5b9277e8ccd9a254f9b74370748613320b9078e2a763f327ebc0830b823cb`.
Only generated benchmark metadata is tracked.

## Exact annual expiry witness

The same 14 signed player/edition awards from the two S1 W4 events were
counted at S2 W4, were all preserved as expired source contributions at
S2 W6, and counted as zero active awards then. This passed at cumulative
226.950 s. The S2 W6 clean checkpoint at 227.267 s contained 91 actual
games, with both Q-final winners for the new window present in Main.

## Played second season to W52

| Second season checkpoint | Elapsed from launch | Actual games cumulative | Actual Q winners appearing in Main in window |
| --- | ---: | ---: | ---: |
| W6 | 227.267 s | 91 | 2 |
| W18 | 271.866 s | 103 | 2 |
| W35 | 329.800 s | 118 | 3 |
| W52 | 405.431 s | 158 | 8 |

All 16 editions completed across two different calendars, with every one
of the 30 Q entrants who won a qualifying spot actually appearing in Main.
W52 signed clean SQLite: 58,634,240 B, SHA-256
`e0c1254653dbeba65aa4e78965c8a10cf5bc213a75e330931886781119b9cc54`.

## S3 W1 Save and exact cold continuation

At cumulative **477.498 s** a new native server reopened the exact S3 W1
sporting projection and signed head. Both seasons were visible as closed,
with 16 editions, 158 real games, and 87 currently counted contributions;
the completed S1 results no longer contributed active ranking points.
Between signed S2W1 and S3W1 cold boundaries, all 256 players had aged by
exactly one year and 23 had changed form. This checks evolution across
boundaries, not the eligibility behavior of every retired athlete.

The terminal SQLite was 59,080,704 B with 149 signed revisions, head
`gen2-saved-b185f75018a840c0a8bd1429d7a40d35`, root
`cb865d1b4969224a0ebf962835be2ae1fd08a5e3c47c8a0d4fda6d593ab9d43a`,
SHA-256 `f52bc182b4897e3b21d02fc443dacdd58836c9934976362509ae345a845812c2`.
SQLite quick check passed and no drafts or pending WAL frames remained.

## Anchor-free replay and resources

**Passed independently** in a fresh CLI process, reproducing the exact
signed S3W1 head from the opening revision through 180 committed commands
and 148 descendant revisions. SQLite hash stayed unchanged. Verification
completed 111.716 s after the prior cold milestone; whole observer exit
was clean at 597.785 s with 592.992 s reaped CPU. Sampled total live RSS
peaked at 909,064 KiB (888 MiB); maximum reaped child RSS was 690,984 KiB.
Peak sampled WAL was 6,946,352 B. Host available memory stayed above
5,623,700 KiB; RSS can include shared pages twice. No cgroup counters were
available, and process-exit I/O counters do not measure physical disk writes.
Both this run and the 1,000-player trial used Linux x86_64, CPython 3.11.18,
SQLite 3.55.0, SQLAlchemy 2.1.6, Pydantic 2.14.2, FastAPI 0.162.0 and
Uvicorn 0.54.0. Population, workload and season geometry differ between
the trials, so their times are measurements, not a paired speedup claim.

[Machine-readable exact evidence](evidence/gen2-phase10i-256-staggered-seasons.json).

## Independent signed sporting projection on a temporary backup

A separate normal Admin API read matched all 16 editions' signed Q/Main
outcomes: 66 Q games, 92 Main games, 8,405 rallies and all 30 qualifiers
appearing in Main with the expected signed Q award. All 87 S1 awards
remained as expired history and all active S2 ranking contributions
matched the signed event awards (87 awards, 2,147 combined points).
Sporting outcome projection SHA-256:
`260f3c6d3370ec3bac22e2e0cc95d109e1707f07bb367aea125763f0a4ebc61e`.

## Disposable Fork, historical Restore, and retirement witness

**Passed independently on a temporary SQLite backup.** Fork from S3 W1,
review/confirm Restore via the real Admin API to S1 W4, then reopen from a
fresh process. The child retained the same 12 signed early game outcomes;
cold child startup plus read took 6.520 s. The separate original branch
still returned its S3 W1 head and rejected the child-only Restore revision
with HTTP 409. All 149 original raw signed revision headers on the copy
matched exactly; the physical source SHA-256 stayed unchanged, and the copy
passed SQLite quick check with zero drafts. The probe took 106.501 s from
the first HTTP start through the final checks. This is not a second
replay of the child branch.

The cold historical and terminal player projections retained all 256
identities; six players who were active at S1 W4 were retired at S3 W1.
This verifies their persisted lifecycle transition, not every possible
retired-player eligibility rule.

[Exact disposable probe evidence](evidence/gen2-phase10i-256-disposable-fork-restore.json).
