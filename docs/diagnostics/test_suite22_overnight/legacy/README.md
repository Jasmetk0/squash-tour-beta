# Saved v2, the L2 bridge and long acceptance

**Retain the three Saved v2 clocks and their current triggers.** The broad
test glob is the sole match for #2192, but the same change modified product
code executed by the long flow. Removing that glob in isolation would create a
real blind spot. The dormant experiment found no qualifying historical change
in the reviewed window. No CI time is credited to it.

## Which implementation is under test

The [six-module contract table](contracts.json) links 69 collected cases to
their exact original blobs, fixtures, markers, 58 outcomes in Fast CI
49381009552, and a per-family retention decision. Classification is specific
to the production path. All references below use
`642e209574408af660c8c44713e6e6133812aad9`.

* Gen I persists inline Saved revisions or per-run `saved_v2.rope.1` history.
  The SQLAlchemy hooks encode and verify the checked payload and guard
  immutability. SQL reads go through the connection and transaction guards in
  [saved_v2_store.py](../../../../src/beta_engine/infrastructure/db/saved_v2_store.py).
  Keeping the existing v1 run in its format after opt-in, rejecting the wrong
  envelope, revalidating a warm digest and rolling back a failed postwrite
  all exercise different failure modes. A distinct historical row and a
  rehashed ancestor require independent checks. Keep the two digest cases in
  the critical run even for the permitted test-only edit in the experiment.
* The [wide native scenario](../../../../tests/api/test_native_season_archive_wide.py)
  is also called by the [Saved v2 wrapper](../../../../tests/api/test_saved_v2_long_seasons.py).
  The former checks real sporting and product transitions. The wrapper forces
  a different storage implementation and process boundaries. It checks the
  lineage, chooses a historical point in season two, restores, continues,
  saves, verifies two additional revisions and compares a fresh restart.
  Both use W6 and three longer clocks. A smaller week count can exercise a
  transition without certifying the long history.
* Gen II uses `g2.ledger.l5.v1`. Its
  [importer](../../../../src/beta_engine/experiment_gen2/internal.py) requires a
  snapshot at the exact clean Saved head, checks the sporting view, imports
  into L2, converts using `migrate_from_l2(..., semantic=True)`, reopens L5,
  verifies its head and pending state and checks SQLite integrity before
  publishing. [L5Runtime](../../../../src/beta_engine/experiment_gen2/runtime_l5.py)
  inherits directly from `L2Runtime`. These paths remain dependencies of the
  current migration and fallback. Keep the Gen I source readable and
  independent. Neither an isolated layer number nor the word Native in a
  module name establishes that a path is obsolete.
* Common next-slot results, ranking points, ordering, season boundaries,
  stale-head rejection, logical Restore, restart and replay are suitable
  paired checks when both implementations accept the same input. Under
  [draft #2221](https://github.com/Jasmetk0/squash-tour-beta/pull/2221)
  the W6 comparison is additive. At S2W2 a separate diagnostic still sees
  `saved_completed_seasons` change from `[0]` to `[]` in L5 after Save,
  including on the pinned #2189 route. Do not waive cross-season archive,
  bidirectional comparison, extension, the unsupported Viewer or Records
  routes or any old-format corruption test on the strength of the pair.

## Why the historical run was relevant

[Run 49381009290](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009290)
took 3,415 seconds elapsed. The W52, W61 and W80 jobs ran for 2,590, 2,811
and 3,342 seconds. Their sum was 8,743 seconds, 145.72 runner-minutes.
Job waits totalled 254 seconds. Queue intervals overlap. Billing is unknown.
The three jobs ran on the historical PR and cannot certify a later SHA.

[Collection evidence](collection.json) covers the exact long node IDs.
Of 82 changed paths in #2192, only
`tests/api/test_saved_v2_digest_reuse_http.py` matched the old workflow.
The 24 loaded test modules excluded that leaf. Eight changed product or
support modules did load, including the shared API conftest. An independent
[HTTP probe](mixed.json) with a genuine W4 seed executed W5 Preview, Execute,
retry, Save and subsequent reads. It measured 11,620 calls to the match
content hash scoped writer, 2,069 to the canonical record scoped writer
and 36 canonical byte calls inside the incremental result fingerprint.
Those paths had changed. The probe demonstrates relevance. It neither
attributes an individual regression nor predicts an elapsed saving.

[Process file opens](opens.json) supplement collection. A CPython audit
hook recorded de-duplicated repository-relative open events in the parent and
spawned processes. It recorded no digest-leaf open in the original W6 run or
the separate Restore resumption. It cannot prove the absence of all dynamic
dependencies. That W6 run **failed** after 889.67 pytest seconds on a busy
machine at the original 120-second HTTP Restore timeout. The
[resumption](result.json) restored the private backup without loosening the
timeout, saved and checked a cold restart. Revisions increased from 35 to 37,
nodes from 2,486 to 2,509. Partial evidence cannot replace the failed run.

## An isolated, disabled experiment

The experiment exists only at
[`c5f0bd64c4e160c88e29f65c0494ffca8b0a3323`](https://github.com/Jasmetk0/squash-tour-beta/commit/c5f0bd64c4e160c88e29f65c0494ffca8b0a3323).
It uses the existing workflow, keeps manual dispatch and all previous path
patterns and adds direct production, selector and helper inputs. It never
narrows Fast CI. No branch protection, release policy or active workflow was
changed by this study.

| Change or missing evidence | Experiment outcome |
|---|---|
| Exactly one modified digest leaf, private names distinct, same executable AST except for allowed basenames or copy buffer | Scope only the three long jobs, write the old and new blob IDs, input fingerprint and event pins |
| Whitespace or comment changes in that same leaf | Same narrow decision only when every other check succeeds |
| Real persistence, fork projection, acceptance body, shared helper or fixture, dependency, config, marker or dynamic import | Full long selection when the workflow runs |
| Mixed file list, replacement, rename, deletion, mode change, invalid diff, dirty or sparse checkout, missing parent, changed live base, untrusted current file count | Full long selection |
| Manual dispatch | All three clocks |
| A workflow never dispatched by GitHub paths, unavailable Actions infrastructure or an operational job failure | No acceptance evidence |

The AST check compiles the changed file without running it. It allows just
the original two relative database names to vary inside a private directory
and a positive literal copy length from 4,096 to 1,048,576 bytes. It compares
the complete remaining tree, file types and modes and pins the wider reviewed
inputs. Any later input change invalidates the narrow permission until reviewed.
The checkout must have the exact two PR parents and the head's tree. API
answers must agree with the live base, head and file count. A stale base or
failure to inspect Git never counts as a successful test.

* [Four real Git pairs](pairs.json) used disposable local commits with
  synthetic PR metadata. A marker edit, a production-plus-test edit and a
  moved base all required the three clocks. The positive edit only renamed
  `seed.db` to `evidence.db` and set a 65,536-byte buffer.
* [Ordered collection](identity.json) at that exact positive tree retained
  all 7,859 original triples of node ID, resolved fixture names and markers,
  including all 5,159 original critical IDs. The only 58 additional cases
  exercise the experiment. No production tests were removed.
* [Actual HTTP and SQLite cases](digest-http.json) ran in independent
  locked Python 3.11.16 processes. Both tests passed on `642e2095` and
  `fe0a1cb9`. All 12 phase reports passed. The damaged historical node
  still produced HTTP 409 with unchanged revision count and Saved head.
  The warm-read SQL bound also held. The two processes used 402.49 and
  390.23 s wall, 86.30 and 81.75 s CPU, peak RSS 529,884 and 528,248 KiB.
  Each emitted 178 warnings. Inputs were independently generated,
  database file hashes differed and CPU contention varied. These are
  coverage checks only. The experiment remains disabled.
* [Independent shell and Git controls](selector-live-v5.jsonl) cover 51
  variants. Five qualified. All 46 others requested full scope.
  [Twenty isolated live-state responses](selector-current-v5.json)
  exercise the actual shell with simulated API responses. Two matched the
  event pair. These diagnostics do not simulate GitHub's hosted path filter.
* [History replay](history.json) compares both path lists on 118 consecutive
  first-parent diffs from `4e6302193bfb4e8f941a710c7697f3d24f164e0e`
  exclusive to the pinned base inclusive. Each diff used
  `git diff --no-renames --name-status -z <sha>^1 <sha> --`. For each side
  match each slash-delimited component with a case-sensitive shell pattern.
  None of these patterns is negative or recursive. There were no diffs over
  300 paths. PR three-dot histories and historical Draft states can differ
  from this replay. These are potential dispatches only.

The digest leaf changed only in #1836 (7 paths), #1841 (13) and #2192 (82).
**Zero** integrations qualified for narrowing. Broader safety inputs raised
potential matches from 16 to 24. Added matches were #1901 and #2016
(fork projection), #1959 and #1979 (database Tour), #2041 (database engine),
#2047 (global-slot helper), #2156 and #2166 (shared conftests).
This is a poor trade for a new automatic exception. Keep existing execution,
use explicit manual acceptance for uncovered but relevant changes such as
the projection in #2195, and consider adding narrowly justified inputs
separately. Do not extrapolate the three-job costs to these eight changes.

## Reproduction

In a detached checkout of the experiment, use the repository's hash-locked
Linux environment and a fresh private directory per acceptance invocation.
Keep the known positive probe out of real approval evidence.

```bash
PYTHONPATH=src:. python -m pytest -o addopts= -q tests/tools/test_saved_v2_impact.py
PYTHONPATH=src:. python -m pytest -o addopts= -q tests/api/test_saved_v2_digest_reuse_http.py
unset GITHUB_EVENT_NAME
PYTHONPATH=src:.:tests/api python -m pytest -vv -s --maxfail=1 --durations=10 \
  'tests/api/test_saved_v2_long_seasons.py::test_saved_v2_two_closed_seasons_save_restart_restore[w6]'
```

For manual long acceptance choose the original Saved v2 workflow at the
intended SHA or repeat the exact long node separately for each of
`w52`, `w61` and `w80` with its own `SAVED_V2_RESTORE_FIXTURE_DIR`.
Keep the source backups private. The Full Test Suite's existing manual
`not long_season` invocation does not cover these three cases.
