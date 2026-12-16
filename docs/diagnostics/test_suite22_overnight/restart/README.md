# Calendar W80 restart evidence

Both the full-simulation worker and the final-week extension retain a real
database. After pytest exits, each probe starts and stops two fresh backend
processes. We keep all four starts, the actual HTTP reads and the unchanged
120-second per-request timeout. These are legacy Native fixtures. They do
not establish Gen II parity or release approval.

| Input | Commit |
| --- | --- |
| Integration base | `642e209574408af660c8c44713e6e6133812aad9` |
| Saved request binding | `c23742fc7cd39ed944aa564e04f9b44ca87f53b7` |
| GET and individual points | `ed8fcb77a1c8e42779435d42b8fb0ba8810a13aa` |
| Source fingerprints | `6e59cfb535bffa89a24bced8d5ed20153924127f` |
| WAL retention | `d9ce55da300e365a8f78dd9f95a319a295f35db3` |
| Closure and execution interval | `59a90edd857a906d4a2250f21ae5b8fc21deac0a` |
| Exact process inventory | `28861361f1983e231b020cb93e4990b9545c7107` |
| First Git package comparison | `a4b6f66a9223dbf1bef15418fb82788efd8ea71f` |
| Final code, exact Git objects | `fe444abbda0394a22e25be3e8d015a80edc79616` |

## What a coherent pair of wrong responses can hide

The original validator accepted 33 of 36 deliberately invalid comparisons.
These include nine of twelve swaps that returned another real, correctly
hashed Saved detail from the same fixture at the requested URL. Both phases
returned the same wrong answer. All four unchanged controls passed. The new
reader rejects all 36 faults and keeps the four successes. These probes
compare each pin's own synthetic documents. An independent common-fixture
review additionally exercised the ordered detail substitutions on identical
input bytes. The sets overlap and must not be added together.

The validator now binds each response to the requested Run, Branch and
revision and to its recorded origin. It checks the complete reachable parent
chain, identifiers, ordinal positions, HEAD and shared flags. A shared
ancestor may belong to a different originating Branch. The two valid W80
closure mechanisms also differ. The extension's original terminal marker
and closing ranking must survive later boundary creation. The worker uses
its signed transition. A weekly publication can precede the final.

The four-person Cup check follows the saved draw and the three match results
to their participants, exact places and points. A correct total alone
cannot show that the losing finalist received 60 points. These exact amounts
apply to the fixture and introduce no sporting rule.

## SQLite and process boundaries

A standalone main file digest missed a committed WAL-only change. The
existing outer manifest catches changes made after it is sealed if the
WAL is included. It cannot establish that the database was unchanged
between the two server runs. The new probe compares the main file and
WAL before opening and after each stop. The final manifest also covers
the SHM file. Revalidation opens a private byte-checked SQLite copy so
that a reader cannot change the retained shared-memory index.

The component verifies the original execution root, process intervals,
command and probe clocks, server-specific logs and numbered GETs. The
restart directory must contain exactly the expected files. It remains
relocatable as a whole. Separate files are required for the retained
SQLite files and restart artifacts. Instantaneous observations cannot
catch a transient write restored between them.

The independent reviewer found that changing both World copies and
recomputing their manifests could preserve agreement. Full component
validation now checks both copies against the pinned Git commit. A first
version used an archive. A tree ID and Git export attributes can change
what that operation proves. The final comparison reads the actual tree
and exact blobs with replacement objects disabled. All 58 paths, 32
different objects and 6,396 bytes in the current package matched an
independent per-file read. The standalone reader establishes agreement
inside the bundle. The full component check requires the commit and
objects locally. Neither authenticates the producer of a completely
fabricated bundle. Keep the clean-checkout, CI identity and release gates.

## Local test results on the final code pin

The previous module contributed 77 cases. All 77 keep their IDs, fixture
requirements and marks. All earlier assertions survive. The port limits
test now also renames its fixture log when changing the process port.
The new checks add 173 critical cases. A pilot that enforced capture
order too early masked the intended failure reason of the truncated
history test. The final reader verifies ancestry first. That earlier
negative still fails specifically on the incomplete parent chain.

| Selection | Passed | JUnit s | Parent wall s | CPU s | Peak RSS KiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Restart module | 250 | 16.915 | 19.251 | 10.558 | 65108 |
| Exact reverse node order | 250 | 17.114 | 18.416 | 9.959 | 66252 |
| Eight Calendar evidence modules | 582 | 66.829 | 72.039 | 38.415 | 160032 |

The independent reviews include all 39 prior negative controls in each
fixture, six previously missed file and time changes, six supplementary
changes and the later World and hard-link checks. The review files record
which pin and which synthetic input were used for each observation.

## Actual component controls collected during development

| Pin | Operation | pytest s | Wall s | CPU s | Peak RSS KiB | Result |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| c23742fc | Worker | 1186.10 | 1535.320 | 1205.164 | 3315536 | Passed, 15 plus 15 GETs |
| c23742fc | Extension | 1450.05 | 1949.796 | 1540.010 | 3864272 | Failed, second process GET timed out |
| c23742fc | Reopen only on a separate retained copy | — | 149.651 | 118.231 | 2752212 | Failed, first process GET timed out |
| d9ce55da | Worker with WAL check | 1196.50 | 1644.697 | 1308.716 | 3364036 | Passed, 15 plus 15 GETs |

On c23742fc the active Branch Calendar Tour read took 119.673257 seconds
in process one and timed out at 120.101157 in process two. The independent
retry timed out at 120.104143. A passing underlying pytest case did not
make the extension component green. The worker report at d9ce55da also
passed a read-only consistency check using the final reader and the
original SHA. Only the original checkout earns execution evidence.

These are unpaired, contended Linux runs using the reviewed Fast CI Python
lock. They measure process time and resource usage. They provide no
measurement of runner billing, speedup, Windows behavior or final PR-head
acceptance. Source trees, the lock, timings and I/O counts are recorded.
The code changes are limited to evidence readers, the probe, fixtures,
tests and documentation. No release blocker was removed. Existing reports
remain tied to their original validator and checkout. Obtain fresh v2
evidence for a new build.

## Reproduction and data

Follow [Calendar internal acceptance](../../../CALENDAR_INTERNAL_ACCEPTANCE.md)
from a clean full checkout. For each of `w80-worker` and
`extension-final-w80`, run the existing `tools.run_calendar_acceptance`
entry point with the exact current SHA and a new output directory outside
the checkout. Keep failed attempts. Production paths, clocks, pytest node
IDs and release conditions are unchanged.

- [guards.json.gz](guards.json.gz) has the original and new rosters and
  twenty recorded module or guard runs, with ordered IDs and measured costs.
- [saved-probes.json.gz](saved-probes.json.gz) gives all eight sets of
  forty paired decision inputs and actual outcomes.
- [reviews.json.gz](reviews.json.gz) contains eight independent reviews,
  including the findings that motivated later revisions.
- [controls.json](controls.json) records original commands by role, JUnit
  and log digests, measured CPU and wall time, process identities, HTTP
  roles, errors and hashes. The local receipts omit database files and
  full response bodies. Use the original same-SHA artifacts for acceptance.

Each compressed file contains one UTF-8 JSON document. The work uses
synthetic internal data. No external distribution is authorized.
