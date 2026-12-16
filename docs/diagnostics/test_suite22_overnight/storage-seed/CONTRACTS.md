# W6 storage and evidence contracts

## Why W6 remains in scope

The four W6 modules exercise the Gen I HTTP and SQLite stack. The usual
format stores Saved revisions inline. Opting into `saved_v2.rope.1`
still uses Gen I. “Resilience v2” and “Resilience v3” describe fault and
backup coverage. They do not identify the runtime. The independent native
fork parser test checks `native_fork_saved_root.v2`. None of these proves
Generation II L5 behavior.

A Gen II equivalent would need to exercise the same public error status,
transaction boundaries, repeat requests, restart semantics, history
and storage diagnostics. The old format would still need compatibility
coverage. No case here is retired or substituted. The contract count
comes from resolved fixture membership and actual bodies.

| Module under tests/api | W6 IDs | Distinct checks kept |
| --- | ---: | --- |
| `test_storage_fault_resilience_http.py` | 3 | Health reads every table before and after, quick integrity and refusal of repair. Execute, Save and Restore encounter real page exhaustion, receive 507 and converge on retry. A competing writer produces 503 with Retry-After 5 and exactly one effect. |
| `test_crash_phase_recovery_http.py` | 7 | Execute and Save interrupted at first write, before commit and after commit. Real child processes, integrity, restart, comparisons to an uninterrupted control and no duplicate effect. Two simultaneous engines race to execute and save. |
| `test_resilience_v2_commit_boundary_http.py` | 6 | Memory and busy failures before and after commit, refusal to promise rollback after a commit, a failed commit itself and a bounded online integrity check. A simultaneous check receives 409 and a cheap health read still responds. |
| `test_resilience_v2_crash_operations_http.py` | 2 | A lost Save response before and after commit, correct status, refusal of duplicate Save, superseded fingerprint and malformed query handling. |

The other 15 IDs from these modules use different setups. Examples include
transition, Restore and fork crashes, Saved v2 read faults and Full Simulation
worker checkpoints. Grouping the four modules still keeps all 33 IDs.
[scope.json](scope.json) gives the 18 consumers, exact marker and fixture
lists, and test declaration AST digests including decorators for all four
modules. [support.json](support.json) bounds the larger helper impact by
whole module. Some counts overlap.

## What crosses the fixture boundary

1. `ready(server, 6)` still initializes eight players, two parallel editions,
   real HTTP commands, Week Transitions and Tour Saves. The calendar starts
   at week 1 in 2030, has six weeks per year and spans two seasons. Neither
   API startup nor the deterministic ID provider is shared with test runs.
2. A final real Inspect must report a saved W6 state. Server shutdown,
   repository disposal and restoration of the ID provider precede capture.
   The existing online SQLite backup and VACUUM still prepare `base.db`.
3. The W52 helper from the prerequisite builds a closed SQLite backup and
   checks quick integrity and the exact Saved HEAD against the receipt.
   The W6 session retains immutable bytes and a SHA-256 digest. The bytes
   are the shared input. The worker fixture receives no shared path. The
   teardown verifies both the image and the original digest even following
   an exception.
4. Each destination must be new. The sealed copy rejects an occupied
   target and existing SQLite sidecars. It checks the image and the
   written bytes, opens the private database without creation, runs
   VACUUM and requires zero free pages. It checks the full W6 calendar
   and current requested storage format on the private copy. This keeps
   the page-limit fault meaningful. An opt-in change cannot silently
   select a seed captured in another format.
5. The unsaved intermediate databases in Save crash tests still use
   SQLite online backup. These paths can have a live WAL. Copying only
   their main files would risk losing committed data. Each control and
   each interrupted run still starts from its own writable copy.

A rejected copy can remain in the private temporary directory.
Every retry must use a fresh path. The seal assumes trusted test code.
An intentional replacement of both image and digest might be read by
another consumer before teardown reports the replacement.

The post-Save Inspect is an additional observation. It does not remove
or cache any check in a consumer. The seal protects against contamination
after capture. It is no general validator for sporting correctness or
every semantically invalid change before capture. SQLite quick integrity
alone can accept a valid earlier HEAD. The exact HTTP receipt is important.

The new component controls cover a committed WAL before capture and a
later change, isolation under concurrent consumption with one failure,
an unsealed or damaged image, occupied destinations and sidecars, W52 or
format drift, interrupted server entry, preparation or inspection, and
replacement including an updated digest. Interruption controls deliberately
use a small server stand-in. The actual fault tests still exercise real
servers, databases and operations. See the [replay guide](REPLAY.md).

## Why literal SQLite paths matter

Interpolating a path into `file:…?mode=ro` allowed `#`, `?` and encoded
percent sequences to change which file supplied the evidence. A healthy
sibling could make a corrupt intended database look healthy. The shared
reader uses a resolved path converted with `as_uri()`, appends exactly
`mode=ro` and closes the connection on exit. The affected sites previously
had only that fixed option. No caller-provided query was removed.

| Original caller | Evidence preserved |
| --- | --- |
| Storage helpers `logical_dump` and `integrity` | Ordered rows from every table and the full SQLite integrity result. |
| `test_storage_faults` | A deliberate write still fails with SQLITE_READONLY. The fault is classified by the original production classifier. |
| `test_native_runtime_canonical_single_pass` | Reads the actual W52 matrix revision for paired native fork parsing. |
| `test_resilience_v3_desktop_backup` | Counts source and restored rows, including interrupted ZIP publication. |
| `test_tour_save_deferred_origin_rows` | Compares both real Saved v2 Save paths, rollback, retry and restart. |
| `test_resilience_v3_verified_backup` | The row comparison, manifest lineage and physically damaged page checks use the intended databases. |

[paths.json](paths.json) records both helper probes and all seven additional
read contexts. With distinct private sibling data the seven sites selected
the wrong row on all three special parents before the change. Each selected
the intended row on all four parents afterward. All new contexts refused
DELETE and closed the connection. In the separate classifier transaction
probe, explicit rollback preserved every intended and sibling file
byte for byte. Normalizing only the fixed reader calls and imports leaves the same ASTs, including 140 assertions across those
five modules. Separate full tests are reported in [runs.json](runs.json).
These results apply to literal local SQLite paths. Windows execution,
network shares and arbitrary SQLAlchemy URLs remain outside the evidence.

## Separate unsealed-path experiment

The W6 candidate still has the older unsealed `Path` branch in
`compact_copy`. A missing origin can be created as an empty database. An
existing destination can be overwritten, including through a symlink.
This concerns per-test path callers and the staging path for setup. Test
paths must remain private and new. It differs from the sealed W6 clones,
which already refuse occupied destinations.

The isolated `ed3a848ab34eb67b75cd1698b12b87c5e7cb152f` experiment on
`suite22/overnight-storage-inputs` opens the origin read-only, requires
pages, reserves a new destination exclusively, checks for existing
sidecars and still uses online backup followed by VACUUM. An interrupted
reservation is retained. Retry requires a new target. It does not attempt
to defend against a hostile process replacing paths during the operation.

[experiment.json](experiment.json) covers 11 new copy controls and the
five literal-path controls on a sparse src/tests checkout. The independent
review also tested missing origin and pre-existing or linked destinations.
On B the four disjoint groups `forward`, `api_rest`, `memory` and
`verified` covered the same seven direct modules. They exercised 62
compact destinations, 24 sealed and 38 path-backed. There were 58 passes
and three bounded-volume skips. [The measured scope](comparison.json)
identifies this as evidence for B alone.

The change remains separate. Before adoption, rerun all 61 original IDs in
the seven directly calling modules on a complete checkout at the proposed
pin, including all W6 cases, the six intermediate Save copies, memory
and recovery faults and verified backup. Confirm Windows and live-journal
behavior where relevant. The 61 are a whole-module bound. The evidence
from another pin cannot satisfy this acceptance.

## Checkpoint fixture compatibility

A separate local checkout at
`c8c72e92f416043758e265114357e86688ce6bef` was assembled from the sealed
candidate and the one changed checkpoint test module from
`87dcded783070056a9a8ea3b4d842a97985da382`. The
[component evidence](checkpoint-component.json) gives the exact Git tree,
file identity and sparse scope. All 38 smoke IDs retain their marker order
and test declaration ASTs. Exactly 23 resolve `raw_checkpoint`. They gain
only `_checkpoint_input` in their dependency sets and none resolve
`storage_fault_seed`.

The component probe exercised real SQLite with two small, synthetic
calendars sharing the same revision label, the real snapshot and backup
helpers, and the actual `raw_checkpoint` signature check on a sentinel.
Both the sealed W52 image and the live file started at user_version 7.
The signature was the same at capture. A later WAL-only commit to 122
invalidated the live receipt and left the retained image at 7. Path,
string and an object implementing both a filesystem path and a clone
method all followed the file route. A literal path containing reserved
URI characters selected the right database.

The guard rejected changes to environment settings across all five
watched prefixes, a different calendar after capture and occupied targets
or sidecars on both routes. Ordinary pytest node changes did not invalidate
reuse. The supplied calendar is still an upstream choice. A consistent
first input alone gives no proof of the caller's intended calendar.
The sparse probe covered no checkpoint build, HTTP service or decoder.
Its results are separate from all standalone W6 receipts.
