# Phase 10I · 1,000-player reviewed W52 stress fixture

The fixture expands Phase 10H’s 36-game 1,000-player W52 from six to
sixteen reviewed synthetic editions. It exercises eight real scheduling
windows across W4, W10, W16, W22, W28, W34, W40 and W52, including
cross-week Qualification, shared Qualification/Main slots, multiple approved
Q/Main geometries and two padded final-week fields. The signed engine runs
through the real loopback Tour API and SQLite. A new real server starts at
each review window. These are approved manual reviewed fields, not player
AI or fully automatic Entry; this is not FAX, ATP, or graphical acceptance.

Runtime at `f0a27cce39bc53725ba549cfa4b545c9b78966d4`. Workload + observer
at `a13138c2c0dde5fba74de0a915e45f5ae41f6f86` change no runtime.
Use fresh paths and the existing locked Linux dependencies:

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.observe_campaign \
  --progress PROGRESS.jsonl --trace RESOURCES.jsonl --log SERVER.log -- \
  python -m tools.gen2_controlled_bench.reviewed_three_seasons \
  --players 1000 --played-seasons 1 --review-eight --progress PROGRESS.jsonl
```

The supervisor samples summed live RSS (shared pages may be counted twice),
system available memory, SQLite/WAL sizes and cgroup indicators where
available. It makes no writes to the app database and changes no HTTP
limits. The runner records SQLite integrity, clean state and signed head
at each window; the last checkpoint additionally records ranking publication,
season closure and exact cold reopening. The source lineage is independently
audited once. Use only a separate SQLite backup for any Restore/Fork tests.

Early signed checkpoints on the original supervised run (not whole-year
acceptance):

| Stage | Elapsed | Actual games | Revisions | Main file |
| --- | ---: | ---: | ---: | ---: |
| Generated root | 10.517 s | 0 | 1 | 598,016 B |
| W4 | 33.980 s | 12 | 9 | 6,897,664 B |
| W10 | 82.966 s | 24 | 22 | 19,361,792 B |

The W10 checkpoint has an independent WAL-aware frozen synthetic backup.
SQLite quick check passed with zero drafts and signed head
`gen2-saved-ca17845de0634599a69dbf5db502fa46`, root
`c111dcbe9909bb0361b464e9f5e620f130ae3e87a69eaeac3d96be2cc3cf1cb5`.
No SQLite files or private data should be committed.

## Additional gated work

The separately runnable `--stagger-two` fixture plans 256 players, 16
editions and 158 matches across two intentionally different W52 calendars
(S1 W4/12/28/52 and S2 W6/18/35/52). It requires a real before/after
expiry witness for the two early S1 events and records whether the shared
players’ ages and form evolve at subsequent authenticated cold season
boundaries. It must not be run concurrently with memory-intensive
integration checks by default. This is a prepared verification target, not
yet runtime evidence. Run with `--players 256 --played-seasons 2 --stagger-two`
when resources permit.

## Played W52 checkpoint

The final actual W52 matches and both padded fields were solved and
confirmed at **511.588 seconds** on the first attempt. All 130 matches
were unique and generated actual rally results. Signed clean W52 SQLite
held 96 revisions / 95,956,992 B; head
`gen2-saved-d5c3b9e4491248f0b8f13488e5c93623`, root
`7916b4871c09763bc290b951c00b044622d2d8386efd94ee58fa8c29f8e86e12`.
The seventh W40 window had an independent WAL-aware frozen copy:
90 games, 79 revisions, 73,641,984 B, head
`gen2-saved-841807abf35f48688c092fc6ca3397df`, root
`0a62273135656b009dee7237fbf7aec0d02f7a33b86511aea95f2249faa91479`,
zero drafts and SQLite quick check OK.
