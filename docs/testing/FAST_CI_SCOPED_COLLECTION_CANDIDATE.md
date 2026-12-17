# Fast CI opt-in scoped collection candidate

**Review-only. No workflow uses this option.** The current Fast CI remains
the authority, including its whole-suite planner, 5,159-case frozen witness,
execution phase checks, allowed conditional skips and exact runner identity.
This prototype narrows repeated shard discovery, not the assigned cases.

## How it works

- `run_pr_critical_shard.py --audit --write-scoped-plan …` runs normal full
  collection and uses its existing weighted whole-module allocation. It
  writes ordered node IDs per shard and a digest over node IDs, resolved
  fixture names/provider identities and marker names in observed order.
- A fresh shard validates the expected plan SHA-256, full witness, disjoint
  whole-module assignment and regular tracked paths. It runs pytest with
  the assigned file list only. The actual collection hook stops before any
  test case if the ordered node list or structural digest differs. The
  existing telemetry plugin records actual fixture setups and test phases;
  the aggregate verifier still needs each valid report. A quick
  `--scoped-collect-only` check cannot emit execution telemetry.
- The plan is immutable and bound to the exact clean worktree, lock,
  measured weights, test settings, installed package versions, Python,
  pytest, SQLite and architecture. Actions additionally binds run, attempt,
  ordered PR merge parents, head/base and runner image. A retry can use an
  explicitly attested older successful planner attempt in the same run
  (`--scoped-plan-producer-attempt`); no implicit fallback to an older plan
  or different environment. The ordinary full planner is unchanged by
  default.

```bash
PY=/path/to/locked-venv/bin/python
T=$(mktemp -d)
export PYTHONPATH="$PWD/src" GITHUB_EVENT_NAME=pull_request PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$PY" tools/run_pr_critical_shard.py --audit \
  --write-scoped-plan "$T/plan.json" --telemetry-dir "$T/audit"
sha=$(sha256sum "$T/plan.json" | cut -d' ' -f1)
for shard in $(seq 0 12); do
  "$PY" tools/run_pr_critical_shard.py --partition "$shard" \
    --read-scoped-plan "$T/plan.json" --scoped-plan-sha256 "$sha" --scoped-collect-only || exit
done
```

For intentional execution, inspect the plan's selected partition first,
then omit `--scoped-collect-only` and add a fresh `--telemetry-dir`.
The two-case shard 0 in the 13-shard plan is a **long closure scenario**,
not the inexpensive representative request used below.

## Validation

- Code/test checkpoint `b7fbfd584fae8556e8dd043d73ae0c651fb0a00a`, tree
  `4f537aff3887b12f01c6d21c5b2f009b4f9f1a14` (parent line starts at `f3c1d94b`).
  Locked local CPython 3.11.18, pytest 9.2.0; dependency lock check, pip check and
  **82** focused planner, collection, telemetry-verifier and opt-in contracts
  passed. The fixture-start sentinel was executed by real pytest: a matching
  plan entered fixture setup, and a mismatch failed before the fixture ran.
- The full planner retained all **5,159** frozen IDs with **5,303**
  selected cases from **582** modules. All **13** real narrowed
  discoveries matched ordered IDs, fixture/provider and marker signatures,
  without running any cases. The manifest was 663,171 bytes
  (97,844 bytes locally deflated; not an actual transfer).
- Diagnostic timing on one shared Linux host, fresh process per leg. Timing
  includes Python startup and plan preparation/verification. The full audit
  overlapped other local work; the row-to-row comparison is not a controlled
  trial, hosted elapsed time, total concurrent RAM or billing data.

| Collection | Cases | Modules | Process wall (s) | CPU user+kernel (s) | Peak child RSS (KiB) |
|---|---:|---:|---:|---:|---:|
| Unpartitioned audit | 5,303 | 582 | 59.316 | 59.173 | 358,720 |
| Scoped shard 0 | 2 | 1 | 9.451 | 9.459 | 209,740 |
| Scoped shard 1 | 346 | 36 | 13.935 | 13.936 | 250,188 |
| Scoped shard 2 | 401 | 50 | 15.921 | 15.892 | 260,644 |
| Scoped shard 3 | 410 | 47 | 16.956 | 16.968 | 255,208 |
| Scoped shard 4 | 858 | 47 | 20.237 | 20.212 | 324,132 |
| Scoped shard 5 | 572 | 49 | 17.824 | 17.837 | 263,676 |
| Scoped shard 6 | 347 | 50 | 14.828 | 14.806 | 253,836 |
| Scoped shard 7 | 387 | 49 | 16.499 | 16.494 | 259,340 |
| Scoped shard 8 | 317 | 52 | 14.466 | 14.461 | 234,244 |
| Scoped shard 9 | 344 | 50 | 15.608 | 15.558 | 257,164 |
| Scoped shard 10 | 400 | 51 | 19.395 | 19.408 | 260,920 |
| Scoped shard 11 | 504 | 50 | 17.898 | 17.882 | 252,644 |
| Scoped shard 12 | 415 | 50 | 20.318 | 20.322 | 262,780 |

Scoped process wall median **16.499s** in these discovery-only legs.

One execution comparison used the same tree under a local synthetic merge
with ordered base/head parents, a local Actions-shaped environment and an
alternate planner width of 582, so the actual selected partition
was just the two real Saved v2 HTTP/SQLite tests: digest reuse and rejection
of damaged Saved history, and warm Tour reads without full history
materialization. The unchanged strict verifier accepted the full audit and
each arm's shard evidence.
The no-binding attempt-2 read rejected the attempt-1 plan; after supplying
the exact successful producer attempt and digest, attempt 2 executed the same
two cases. Both arms passed and all 13 ordered selection, fixture and
test-phase events matched once their durations were omitted.

| Representative execution | Collection (s) | Process wall incl. startup (s) | CPU user+kernel (s) | Peak child RSS (KiB) |
|---|---:|---:|---:|---:|
| A: full discovery then partition (local attempt 1) | 51.189 | 117.077 | 116.343 | 634,832 |
| B: exact planned modules only (local attempt 2) | 7.447 | 75.990 | 75.405 | 545,692 |

This is one local A/B with the filesystem potentially warmed by A, not a
full execution-parity or partial-retry acceptance matrix.

## Adoption boundary

The prototype intentionally changes neither CI YAML nor branch protection.
Marker-name and fixture-definition identity parity does not compare the
arguments or semantics of markers (such as skip/xfail predicates), prove
that a fixture returns the same value, or rule out side effects when
unassigned modules are no longer imported. Runtime phase parity observed on
one representative module is not full matrix parity. The implementation uses pytest 9.2.0's fixture
introspection under the existing lock; treat an upgrade as another parity gate.
The strict image check is unchanged and real cross-runner compatibility
remains unproven.

If the coordinator chooses to pilot it, first add the opt-in unit tests to
planner preflight. Emit the raw plan checksum, producer-attempt and artifact identity
as outputs only from a successfully verified audited job, and download that
precise artifact; the provider archive digest is separate from the plan checksum.
Use a separate artifact name outside the current `pytest-*-attempt-*`
telemetry pattern. Retain the current aggregate checks. Test retained partial
retry, same-run earlier plan, absent/stale/mismatched plan and cancellation
locally, then seek approval for a paired ordinary HTTP/SQLite and broad shard
on one exact hosted checkout. Only consider replacing broad discovery after
representative hosted phase outcomes, skip reasons, settings, CPU/wall/RSS,
transfer costs and no relevant conftest/import differences are verified.
Neither passing scoped collection nor a PR-authored artifact is independent
authorization for required protection.
