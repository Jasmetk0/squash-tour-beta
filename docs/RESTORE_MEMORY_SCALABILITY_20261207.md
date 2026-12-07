# Saved v2 Restore memory scalability — 7 December 2026

Status: implementation + measurements for a Draft PR. Nothing here changes a
sporting rule, a Saved schema, a fingerprint or a transport timeout. The owner
decides the merge.

## Result in one paragraph

A production Restore decoded the old HEAD, the target, the source projections
and the new payload, and kept all of them reachable while the flushed new HEAD
was decoded and replayed once more. Peak RSS therefore scaled with several
copies of the HEAD. The Restore transaction now drops each decoded copy at its
last read. On a long Saved v2 Run (substitute for W16, HEAD 181.7 M characters
= 0.83x the W16 HEAD of #2031) the peak RSS fell from 10.6 GiB to 7.0 GiB (-34 %)
with byte-identical results; the Restore wall time is unchanged within +2-3 %.
Extrapolated to the full W16 HEAD the peak is about 8.2-8.4 GiB, i.e. slightly
**above** the 8 GiB ambition. A second, separate problem was found and is **not**
fixed: a cold process cannot reopen a Run whose HEAD is a Restore revision
(see "Cold reopen after Restore").

## Fixtures and provenance

The authentic W16 database of #2031 is not available in this environment (no
snapshot artifact). The substitutes are built with the pinned harness
`giant_native_five_season_load.py` (commit 51dbde8; `--profile compatible
--saved-v2`) on repository tree `0d7064e` (current `origin/buuk` at the start).
They are substitutes, not the original W16 data.

| Fixture | Content | SHA-256 |
|---|---|---|
| `p300w10` | 300 players, week 10, 60 revisions, 111.6 MB | `31fc1ff5b918af558bc1d9facaf1701051cdf98af80d2b3dcde96c00da1af5a5` |
| `w12clean` | about 1 040 players, week 12, 80 revisions, HEAD 181.7 M chars (0.83x W16) | `2b2d9bda40078d309ac010bc34e4f8b9ced1cf012551d1ad932877dde3ea1bab` |

`w12clean` is a snapshot of the harness taken at week 12 followed by one
explicit Save (a snapshot taken between an executed Tour command and its Save
is correctly refused by Restore with 409 "Live Tour differs from current Saved
HEAD"). The full W16 build was abandoned: weeks 13-15 alone needed about two
hours and competed for the 15 GB container.

[the pinned profiling client](https://github.com/Jasmetk0/squash-tour-beta/blob/87bcc7ed1a48f25b3908eb284de119343cc8f335/scripts/profile_native_restore.py) runs the real HTTP server over SQLite
(`ApiServer` of the API tests), copies the fixture to a fresh directory, and
records per phase wall, CPU, I/O, RSS and peak RSS plus a 0.2 s RSS timeline.
Only the measuring client uses a 3 h read timeout (the helpers' 120 s would end
a 450 s Restore); no product timeout is changed. `--deterministic-ids` replaces
only this process's id factory so two source trees produce comparable Restore
revisions.

## Diagnosis

Measured on `w12clean` before the change (`origin/buuk`): Restore wall 443-452 s,
peak RSS 10.6 GiB, 1.9 GiB resident before and 4.0 GiB after the request.

* Live objects are about 60 B per HEAD character per decoded copy. The Restore
  held: the old HEAD payload, the target payload, the decoded source
  projections (Tour/checkpoint/lifecycle), the new payload, its JSON text, and
  then, during the post-flush verification, the replay of the new HEAD with all
  of the former still referenced from the frames of the Restore method.
* The allocator adds on top of the live objects: pymalloc arenas stayed
  fragmented (about 820 arenas for 286 MB of live blocks in the 300-player
  case) and glibc kept about 430 MB of free chunks. `malloc_trim`,
  `MALLOC_ARENA_MAX`, `MALLOC_MMAP_THRESHOLD_` and `PYTHONMALLOC=malloc` were
  tried: no gain or worse (`PYTHONMALLOC=malloc` was +50 % slower). The
  retention is object lifetime, not allocator behaviour, so the fix is
  lifetime.
* Pydantic, caches, canonical proofs and lineage are not the dominant
  retainers (tracemalloc top lines are decoded `dict`/`str` of the payloads).
* Time is dominated by repeated decode and fingerprint work (`cProfile`:
  `load_saved_calendar_sources`, `saved_checkpoint`, `verify_saved_global_origins`
  run for the target, the old HEAD and the new HEAD). That overlaps the
  separate Restore time work of #2013/#2025/#2033 and is not touched here.

## Change

`SimulationPersistenceRepository.restore_branch_saved_revision_atomically`
(`src/beta_engine/infrastructure/db/repositories.py`, +55/-19 lines):

* reads the few scalar facts it still needs from the target
  (`run_calendar`, origin, initial-world schema, season closure, native-birth
  schema, revision id) before the payload copy and then releases the target
  record, the decoded content dicts and the source projections;
* clears the payload of the intermediate `state` and the local payload/JSON
  references right after `session.flush()`, before the new HEAD is
  verified, so the decoded HEAD, target and sources are not alive while the
  flushed HEAD is decoded and replayed;
* every check, hash, lineage and receipt is unchanged: the verification of
  the new HEAD still runs in full, inside the transaction, before commit.

Regression tests: `tests/application/test_saved_revision_restore_memory.py`
(fails on the base, passes here): no decoded old-HEAD/target payload is
reachable when the flushed HEAD is verified (non-vacuous, weak references), and
two disposable Runs restore to byte-identical revisions.

## Measurements (alternating A/B, fresh process each, identical inputs)

Peak is `VmHWM` of the server process (HTTP, SQLite). Base = `origin/buuk`
`0d7064e`, candidate = this branch.

`w12clean` (0.83x W16 HEAD), Restore one revision back, two runs each:

| | Restore wall | CPU | Peak RSS | RSS after | first Inspect after |
|---|---|---|---|---|---|
| base | 451.7 s / 443.4 s | 453.8 / 445.8 s | 10 629 / 10 636 MiB | 4 010 / 3 954 MiB | 19.7 / 19.3 s |
| candidate | 461.7 s / 458.8 s | 463.3 / 460.9 s | 7 047 / 7 027 MiB | 3 388 / 3 333 MiB | 20.1 / 20.5 s |

Peak -34 %, wall +2-3 % (likely the extra reference bookkeeping and the
slightly more frequent collection; not further investigated). I/O is
identical (read 1.65 GB, write 0.53 GB logical per Restore).

`p300w10` (300 players), Restore 1 back / 20 back:

| Case | base peak | candidate peak | base wall | candidate wall |
|---|---|---|---|---|
| depth 1, two runs | 4 046 / 4 037 MiB | 2 852 / 2 825 MiB | 140.0 / 141.8 s | 143.3 / 143.3 s |
| depth 1 + step + Save | 4 133 MiB (Restore), 2 536 MiB (step) | 2 919, 2 503 MiB | 148.1 s, 36.6 s, 27.1 s | 151.7 s, 36.7 s, 27.5 s |
| depth 20 | 3 244 MiB | 2 252 MiB | 107.1 s | 109.7 s |

Equivalence (base vs candidate, same ids): the Restore revision `content_hash`
is identical in every case (`dbc5f6aa6a5defdf…` w12clean,
`e585c97be6f3ad5f…` depth-1, `f2a4558ecd70bced…` depth-20,
`3fd43598d769477d…` after step+Save); the Tour fingerprint, the final revision
count (62), the head id and the digest over all revision rows
(`00ffe4a6f25e201d…`) are identical after the follow-on sporting operation and
Save. The history HTTP body differs in its SHA-256 between the trees
(e.g. `ab407285…` vs `2687de10…`); the stored revisions it is built from are
identical, so the difference lies in the response only (probably request-time
fields). That cause is **not verified**.

Interrupted operation: the server process was killed (`os._exit(137)`) 20 s
into the Restore. A cold restart found the original HEAD (revision count
unchanged, no restore revision), Inspect worked, and a repeated Restore
completed with the identical `content_hash` `3fd43598…` on base and candidate.

Not measured / limitations:

* The baseline did **not** OOM on the 0.83x fixture (10.6 GiB < 15 GiB), so the
  OOM of #2031 at full W16 was not reproduced; it is extrapolated.
* Full W16 was not run; the 8.2-8.4 GiB figure is linear extrapolation of the
  0.83x measurement and misses the 8 GiB ambition. The remaining spike is in
  `verify_saved_global_origins` of the new HEAD (parent, target prefix and new
  payload decoded at once); lowering it needs a redesign of that validator,
  outside this change.
* Restore after a native Fork uses a separate service
  (`NativeForkRuntimeService.restore`) that is unchanged.
* Wall time is not reduced.

## Cold reopen after Restore (found, not fixed)

A fresh process that opens a Run whose HEAD is a Restore revision (or whose
chain contains one) and calls Inspect does not complete on either tree:

* `p300w10` + one Restore (`r4-*-y`): after 200 s the process had validated 45
  of 61 revisions at 2.5-9 s each (`load_saved_calendar_sources` 46 calls,
  about 4 s each) and RSS grew about +400 MB per revision to 6.6 GiB;
* the same database after a following step and Save (62 revisions): the
  process was OOM-killed at 13.9 GiB RSS (cgroup limit 15 GiB) on base and on
  the candidate (`r4-base-b`, `r4-cand-b`, `cold2`);
* control: the fixture itself (no Restore) is reopened cold in 43 s at
  2.1 GiB, where the same cold lineage prevalidation validates every
  ancestor in 0.01-0.5 s;
* a cold reopen of the `w12clean` Restore result was not measured (it would not fit the remaining time); the 0.83x database is larger by the same mechanism.

Stack of the growth (`faulthandler`, `PROFILE_TRACE_STREAM`):
`_prevalidate_cold_global_lineage` -> `_prevalidate_oldest_first` ->
`_prevalidate_unproven_oldest_first` -> `_validated_saved_revision_in_session`
-> `_to_branch_saved_revision` -> `load_saved_calendar_sources` ->
`saved_checkpoint` (full strict parse and fingerprint of the sporting
checkpoint of every ancestor). With a Restore HEAD the cold walk apparently
cannot reuse the ancestor evidence of the HEAD replay (the restore revision's
global log is not a plain append extension of its parent's), so every ancestor
is verified from scratch and the per-revision decodes stay reachable. I did
not locate the retention itself. This is an independent, pre-existing defect
(base and candidate are identical) and may be the real cause of the production
failures after Restore; it should be the next task.

## Next dependency

1. Cold reopen after Restore (above): reuse the verified ancestor evidence for
   a Restore HEAD, or release each ancestor's decode, with a bounded-memory
   test on a Run that contains a Restore. Needs the owner's decision on the
   proof design (canonical proofs are an authority, not a cache).
2. A single-decode `verify_saved_global_origins` for the new-HEAD verification
   (target for the full W16 under 8 GiB).
3. Rerun this A/B on the authentic W16 database if it can be provided
   (`scripts/profile_native_restore.py case --fixture <db> --expect-sha <sha>`).

## Model and effort

The task ran on `claude-sonnet-5-5` at high effort (read from the session).
For the next work, the cold-reopen defect and the validator change are
proof-design work: recommended Opus 5.5 at high effort; Sonnet 5.5 at medium
is sufficient for rerunning the measurements and for documentation. A paid
upgrade is not a precondition.


## Independent W16 comparison — 7 December 2026

The same authenticated 1,040-player input as the overnight Full Simulation run
(`41755a18d5b72fd0bf4c04b571c3dd5ba3f4f3d41100975e72d33797ca9baf36`)
was copied separately for each arm. The diagnostic runner used the exact
`0d7064e` base and `87bcc7e` Restore implementation, fresh HTTP servers
and one sample per arm on the same runner, candidate first.

| Restore only | Current buuk | Candidate |
|---|---:|---:|
| Wall seconds | 481.024 | 493.215 |
| CPU seconds | 477.808 | 492.369 |
| Peak RSS MiB | 13,909 | 9,207 |

Peak RSS fell 33.8%, with a 2.5% wall increase in this single pair. The
selected HTTP Inspect fields, exact stored revision envelopes and authenticated
node bytes matched. This check measured Inspect in the same process after
Restore. The independent cold-restart issue remains separate. The Restore
request exceeded 120 seconds on both arms.

[Workflow, exact-input check and raw measurements](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47853600513/job/146748495141).
