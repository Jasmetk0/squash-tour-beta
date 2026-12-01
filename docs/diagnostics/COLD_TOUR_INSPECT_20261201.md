# Cold Tour Inspect — preliminary diagnostic handoff (2026-12-01)

## Status and scope

#1959 HEAD `af3762cbaded50fc8b3422394d4f7a639365ecfa` is Ready for review, not merged at last verification; `buuk` remains `4394afc6da0307b7889eb69c4553b49971ae43bf`. No new production branch or patch until #1959 is actually integrated. This diagnostic branch was already preserved separately from #1959. Existing source and tests remain untouched. Re-read AGENTS and PRE_ALPHA_TEST_POLICY / PRE_ALPHA_PERFORMANCE_MEASUREMENT. No change to 120s acceptance limit.

Prior #1959 evidence: cold GET 145.713s after-W15 and final restart 172.010s after W16; earlier inclusive lineage/world phases 89.255/129.291s (cold wall 98.691/141.043s) for after-W12/15. The wide lineage phase is not an exclusive bottleneck and must be decomposed. Peak RSS 4372/5416.5 MiB vs after-response 1949/2317.8 MiB. No cold improvement claimed.

## Verified inputs

Original source artifact 15245414522, run 46076041064, ZIP SHA-256 `00d901d41d70ab196d462e5770f469e3e95c4d44e90dc31d75edd365e3e2be60` (149394100 bytes). Original expires 2026-12-05 03:18:15 UTC. An independent downloaded archive was verified in the private chat environment and backed up to the owner's private file library. No database was committed, uploaded to public storage, or published anew. The runner currently uses the original artifact; after expiry an authorized private transfer mechanism will be needed. No later verified snapshot found in the giant 46530037050 log-only artifacts.

| after week | players | revisions | bytes | SHA-256 |
| --- | ---: | ---: | ---: | --- |
| 09 | 1020 | 53 | 287657984 | 917941ef571783d971cb67fe87c742d123364bde3181b9bbfd55469aa7ad5977 |
| 12 | 1020 | 76 | 424906752 | 08442ef033da0df1571c80a35f32f145460fea03cfddcfa74f851d17c4dde9ee |
| 15 | 1040 | 95 | 532959232 | 3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304 |

All three were independently extracted, each hash/size/HEAD checked against manifest, SQLite quick_check returned ok. Runner repeats these checks on independent copies; exact physical Saved v2 revisions/nodes/audit/storage are compared before/after read-only GET. Inputs remain unchanged.

## Coordination / overlaps

#1875 (47beee7a) covers physical graphs, canonical layout sharing, streaming hashes; isolated synthetic improvements did not establish real cold end-to-end benefit. #1907 (1372c318) is exclusive manual Save decode ownership, not cold reader. #1953 (b933fa9d) is segmented live storage, not this optimization. #1957 is merged, already skips ineligible Saved/live fingerprint probe. #1959 is independent compact historical origin reuse. Reviewed additional open #1840 (bounded-memory cold lineage, review record of #1841), #1838 (deferred historical payload), #1837 (oversize resident checkpoint), #1830 (wide DAG flatten), #1829 (readiness/slot projection); do not duplicate these changes. Coordinate if actual observed bottleneck belongs to those tasks.

Source route under examination: admin_calendar_tour.inspect -> CalendarTourService.inspect/_context -> CalendarStandaloneMatchService._context -> SimulationPersistenceRepository._validated_branch_revision_state_in_session -> _validated_branch_revision_lineage_core_in_session -> _prevalidate_cold_global_lineage -> canonical proof prewarm, HEAD replay, oldest-first ancestor validation, ordinary lineage walk. Then decode_prevalidated_calendar_sources, load_checkpoint, live and origin gates, projection. Within lineage there are existing transaction-local proof scopes, decode sharing and explicit historical text release; do not remove or bypass authentication and do not assume repeated visits are redundant.

## Preliminary runs launched

Run [46657992279](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46657992279) at diagnostic workflow `dde675339da32bf49aadad62b12c85f812482cb4`; engine pin `af3762c`, harness `c1513a52ab725c67764ca693c4e262efd7612253`, diagnostics `be9ef7e237a8844b05ab366bf5e7e81f8db5d6b3`. Five independent jobs in progress at last inspection:

- W09 phases 142679543079
- W12 phases 142679543580
- W15 phases 142679543430
- W15 cProfile 142679543734
- W09 tracemalloc 142679543648

Driver: from separate checkouts `engine`, `harness`, `diag`, call `bash diag/scripts/run_cold_inspect_diagnostic.sh w15-phases` (or any of five case names), with runner environment and read token for original artifact. `scripts/diagnose_cold_tour_inspect.py` has observed-inclusive and self-relative-to-observed-child spans, SQL trace counts, returned node-body lengths, direct text/byte argument lengths, strict parse raw/decoded/proven call counts, chunked diagnostic hashes of large raw checkpoint input to group actual identical strings, RSS samples, startup-to-ready/response, exact complete response digest. No diagnostic hashes become authority. Profile mode uses separate service cProfile and exports pstats. Alloc mode separately measures Python traced peak/current. Direct string lengths are lower bounds (not recursively sized dictionaries/models); ASCII bytes exact where applicable; instrumentation overhead and nested spans are not additive. SQL trace counts actual statements, not bytes transferred at the disk layer. No raw database body or response is uploaded. Only report artifacts on public repository; no private backup data uploaded to Actions.

## Next verified checkpoint

Inspect job conclusions and downloadable artifact digests, independently compare response hashes across all modes at each snapshot and physical before/after. Investigate actual hottest functions/exclusive CPU and repeated bytes, not simply inclusive phase ranking. If profiler/alloc fails, preserve failure and use a bounded sample/memory method. Before starting production branch, verify #1959 merged and fetch actual buuk. Recheck all overlapping PRs. Pin integrated baseline A, run uninstrumented A/A fresh processes on one host, compare the pre-merge diagnostic source tree to new base, then select ONE independent safe candidate only with supporting evidence. Record fresh A/B, Save/restart/corruption and unchanged HTTP/history. No benchmark or production patch in this stage establishes a cold speedup yet.
