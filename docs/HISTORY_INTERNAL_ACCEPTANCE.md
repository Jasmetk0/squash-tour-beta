# Saved-history internal acceptance

## Continuation and scope

This slice continues the actually verified calendar candidate
`9223fd180fb2ee7d70f9c89209c4a69db0602873` in #2099. Its completed collection
[48963101212](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48963101212)
produced **12 passed / 14 pending / 5 blocked**, with the whole gate incomplete.
The integration base is
`buuk 68b5da690a168493edf48e617c9918ead5cf940f`, including merged #2093.

The nearest missing row is `history_scope_corruption`. The existing seven HTTP
tests alone do not cover its complete lineage, identity and read-only scope.
This layer therefore executes three existing production-backed contracts and
requires all of them. It changes acceptance tooling, its own guards and
documentation only. Existing production code and production tests are unchanged.

Master §§31.3, 31.37 and 31.41, AGENTS and the pre-alpha test policy remain the
authority. This source checkpoint makes no new runtime PASS claim. Final-head
execution results belong in the PR and retained workflow artifacts.

## Exact executable map

The complete node identities are versioned in
`tools/release_calendar_history.py`, included by `tools/release_calendar_plan.py`.
Their unchanged source files and imported fixture helpers are copied into every
input bundle and checked against the exact checkout.

| Component | Existing selected source | Cases | Retained SQLite | Evidence scope |
| --- | --- | ---: | ---: | --- |
| `history-api` | `tests/api/test_saved_revision_history_api.py` | 7 | 7 | Real HTTP: shared ancestry, chronological/paged history, historical fork, Run/Branch rejection, corrupt summary rejection, explicit restore/checkpoint/audit, ranking restore and stale command rejection. |
| `history-service` | `tests/application/test_saved_revision_history.py` | 15 | 16 | Real services/repository: read non-mutation, fork origin, changed payload/summary/sequence/owner/component, cached validation, hidden ancestors and 151-revision lineage. |
| `history-source-guards` | Only `test_corrupt_actual_source_lineage_cannot_be_exported[foreign_head]`, `[bad_hash]`, `[cycle]` from `tests/api/test_run_branch_archive_boundaries.py` | 3 | 3 | Real HTTP export preview rejects a foreign Run HEAD, bad hash or correctly rehashed self-cycle with 409 and unchanged complete SQL dump. |

The service fixture creates 150 ordinary explicit Saves, resulting in 151
Saved Revisions. Its immutable `source.db` is copied using SQLite backup into
four separate long-lineage test databases. Each case then tampers a different
old ancestor field and checks rejection after successful reads. This is a
small history fixture, not 150 sporting weeks or seasons.

Two existing service tests instrument decoder calls to count actual decoding
or fail if unnecessary decoding occurs. They retain the production repository
and SQLite; they do not supply mock authoritative results.

The three source-guard cases intentionally exercise the existing export
**preview rejection** boundary. They do not execute a successful archive
transfer and cannot close any export or independent-recovery row owned by #2055.

## Repeating a component

Use a clean checkout at the exact full SHA and the reviewed Python 3.11 Linux
wheel lock already installed by the calendar workflow. Give each invocation
a fresh output directory outside the source checkout.

~~~bash
python -m tools.run_calendar_acceptance --expected-sha FULL_40_CHARACTER_CHECKOUT_SHA --component history-api --output /tmp/squash-history-api-001 --environment-note "Actual host CPU, RAM, storage and runtime"
python -m tools.run_calendar_acceptance --expected-sha FULL_40_CHARACTER_CHECKOUT_SHA --component history-service --output /tmp/squash-history-service-001 --environment-note "Actual host CPU, RAM, storage and runtime"
python -m tools.run_calendar_acceptance --expected-sha FULL_40_CHARACTER_CHECKOUT_SHA --component history-source-guards --output /tmp/squash-history-source-001 --environment-note "Actual host CPU, RAM, storage and runtime"
~~~

The wrapper executes the exact selected pytest nodes with verbose output,
JUnit and a retained basetemp. It supplies
`GITHUB_EVENT_NAME=internal_calendar_acceptance` to bypass unrelated PR test
deselection and `PYTHONOPTIMIZE=0` to retain assertions. Each new component has
a 600-second command bound; existing transport timeouts remain unchanged.

Neither the seven history HTTP cases nor the three source guards reopen the
application: each uses one real Uvicorn/application/thread context per database.
The service suite uses real repositories and SQLite backup. None of these
three components claims a new OS-process restart or browser result. The
previous independently measured restart and Chromium rows are rerun separately.

## Evidence contract and adversarial guards

Each component retains its exact SHA, clean source checks before and after,
configuration, copied source/helper files, input identity, command argv and
environment overrides, start/finish times, return code, elapsed time, pytest
log, exact JUnit and hashed database artifacts.

JUnit must contain all and only the planned cases, without skips, duplicates,
failures or errors. The pre-existing bounded UTF-8/XML checks remain active.
The exact database basename multiplicities are part of the pinned configuration.
Validation checks all **26 SQLite files** across the three components, including
the additional long-lineage source and each isolated parameterized copy.

Some retained databases are deliberately corrupt post-test evidence. Collection
checks their identity, retention and SQLite header without repairing or
normalizing their contents. The assertions establish the expected rejection.
A logical before/after SQL dump comparison is not a raw database-byte equality
claim.

Observed HTTP codes and state comparisons are established by the actual
execution of the pinned assertions, evidenced by JUnit and source. They are
not separately captured HTTP response transcripts. Schema-valid synthetic
bundles used by tooling tests are not runtime provenance. The workflow obtains
real component artifacts from its own run and exact SHA; an arbitrary externally
constructed bundle cannot become a product execution merely by passing format
and hash validation.

Focused guards independently lock all 25 selected cases and exercise omitted
or substituted negative cases even after JUnit counters and hashes are updated.
They also reject missing, renamed or duplicated SQLite fixtures after rehash.
Failure or absence of any history component leaves the other independently
validated matrix rows visible and never approves release.

## Same-SHA composition and remaining gate

The existing calendar workflow gains these three components. Its original
nine calendar components and fresh Windows bootstrap/browser/W30 baseline
remain intact. The full composition now includes **38 pytest cases**:
23 real HTTP/SQLite and 15 production application/SQLite, plus the separate
1,000-player Chromium scenario. It does not change ordinary Fast CI.

| Collected history evidence | History row | Other independent rows |
| --- | --- | --- |
| All three exact components pass | Passed | Their own same-SHA results remain required. |
| At least one component fails | Failed | W80/extension passes remain visible. |
| A component is absent, with no history failure | Pending | No earlier candidate's history PASS is imported. |

After all required components and the fresh baseline actually succeed, the
expected collection is **13 passed / 13 pending / 5 blocked**. Until that occurs,
this number is a conditional expectation. The known manual-pair browser
production blocker remains separate. Collection exit zero means that the
defined evidence collection completed; the layer remains blocked, the entire
gate remains incomplete and `release_approved=false`.

The aggregate preserves the existing artifact naming and same-workflow download
boundary. Each new artifact is named `calendar-COMPONENT-FULL_SHA`; the aggregate
`internal-calendar-acceptance-FULL_SHA` contains the new matrix, summary and
copied validated raw bundles. Retention remains 30 days.

The next unproven layer is the complete calendar-semantics row under §31.37.
Full regression, actual package-backed ATP with eight Slams, reference FAX W61
and 25 complete seasons, all three successful exports, independent recovery
and Windows reference performance remain separately required.

Hosted Linux history results do not satisfy the four-physical-core, 8 GB RAM,
SSD Windows reference. The Windows baseline records its actual machine; the
reference early/late comparable load, peak RAM and storage growth remain pending.

No external dataset, dependency or distribution scope is added. Work's
independent release clearance still applies. Radim owns merge and release;
no technical evidence grants either automatically.
