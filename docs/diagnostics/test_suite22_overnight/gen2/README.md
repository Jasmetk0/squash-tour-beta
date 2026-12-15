# Saved v2 and L5 across the first W6 season boundary

See the [subsequent ranking and Restore checks](ranking/README.md) for the latest test code, the 58 proposed path filters and the limits of the comparison. Earlier measurements below retain their original scope.


**Preserve the full season, compatibility and recovery gates.** The added smoke test establishes a shared sporting contract through a saved S2W1, followed by Restore and independent continuation from S1W5. A separate diagnostic exposes an Admin projection error after the next ordinary Save at S2W2. Both the reviewed source and the pinned #2189 production tree reproduce it.

[Evidence and exact node IDs](evidence.json) include the contract map, workflow triggers, fixture dependencies, measurements, fault outcomes, code hashes and commands. The records cover a specific W6 fixture. They carry no approval to merge or remove a gate.

## Source and verification scope

| SHA | Role |
| --- | --- |
| `642e209574408af660c8c44713e6e6133812aad9` | Verified buuk source |
| `77c2d8f802e85ab1abf9390e04fae84da6495f24` | Initial local parity test before review changes |
| `618a03c6816a942c348f7145e0d8f4d11199274a` | Reviewed test, workflow and diagnostic executed locally |
| `60c378bf209b559c3809a7a6c0225aba5ee52089` | Separate detached #2189 production comparison |
| `57186b0e21f3a6490db45bb807e7461f4b6b5cb0` | Recovered GitHub code before documentation, tree `50cf39a00f11894eeccb7b2e73fc0f1845098f02` |

> **Historical snapshot.** See the [subsequent verification and exact reproduction](FOLLOWUP.md) for the completed history fault, second-season plan, hosted pilot, additional checks and current test pins.

The execution host disconnected during the last planned fault check. This handoff was recovered from retained command output. SHA-256 confirmed byte-for-byte recovery of the four tested code and workflow files. The archive documents are new. A reconstructed branch has a separate commit identity and requires checks on its actual final SHA. GitHub results for that new commit are outside this archive.

These commands check the recovered code files against the hashes observed on the tested pin, and compare the Git root outside `docs` with that original snapshot. They check the archived pilot commit in a repository that contains its Git objects. Neither check runs pytest or verifies a live deployment.

```sh
python - <<'PYTHON'
import hashlib
import json
import subprocess
from pathlib import Path

record = json.loads(Path("docs/diagnostics/test_suite22_overnight/gen2/evidence.json").read_text())
pilot = "944c7439a5705a848cdde7b443e202aa556470a7"
for path, digest in record["files_sha256"].items():
    content = subprocess.check_output(["git", "show", pilot + ":" + path])
    if hashlib.sha256(content).hexdigest() != digest:
        raise SystemExit("Different source in " + path)
entries = subprocess.check_output(["git", "ls-tree", "-z", pilot]).split(b"\0")
selected = [entry for entry in entries if entry and entry.split(b"\t", 1)[1] != b"docs"]
actual = hashlib.sha256(b"\0".join(selected)).hexdigest()
if actual != record["tested_git_root_excluding_docs_sha256"]:
    raise SystemExit("Different committed source outside docs")
print("Committed source matches the archived checksums")
PYTHON
```

The [paired test](../../../../tests/api/test_gen2_season_parity.py) and [fixture and comparison helpers](../../../../tests/api/gen2_season_pair.py) use eight synthetic players, the built-in `official_fax_world` package and a three-season calendar with six weeks per year. Existing setup helpers perform real creation, health, sporting, Tour and draw operations. The two servers use private SQLite files. An actual backup supplies the stock copy and migration source. The test rechecks the original backup digest throughout the paired run.

- Standard Admin uses Gen I and `saved_v2.rope.1`. The internal migration imports through L2 and materializes `g2.ledger.l5.v1`. L5 inherits from L2Runtime and uses K-27 history.
- The procedure rejects an actual older source HEAD and an invalid length in an older Saved v2 envelope. Neither failure may publish the destination.
- Two global slots play four and two actual matches. Both runtimes must agree on Preview impacts, full Execute values, six matches with rallies, two confirmations, contributions, ranking publication and the S2W1 transition. W4 awards await activation. W5 publishes two 100s, two 60s and four 30s.
- Every Save verifies the previous HEAD, the distinct new child, the clean draft and a separate GET. The checks reject premature and late transitions, invalid Preview confirmation, a stale draft version, a wrong Tour fingerprint and a changed payload on the same closed command ID. Each Tour conflict is followed by an independent unchanged GET.
- After restarting, both engines replay the latest command and an older W5 receipt. The stock HTTP Restore binds its safety checkpoint and rejects a stale request. Gen II uses `L5Runtime.restore` in a fresh interpreter, rejects a nonexistent ancestor and preserves the authenticated chain. Both return to the exact S1W5 state, continue to W6, save and restart.
- At rollover and after continuation, the test compares complete checkpoint hashes, accepted matches including rallies, every Lifecycle and Health state, ranking rows, editions, transitions, command order and results. The CLI audit replays eight steps across nine post-migration revisions including Restore.

Each history has its own new IDs, draft versions and Tour digests. The live L5 window is compared to the corresponding stock suffix. Closed records are verified separately. At S2W1, the cold restart changed the stock/L5 draft counters from `[21, 7]` to `[21, 0]`. L5 initializes its process-local counter in `_decode`. The test requires zero there and full equality of every other field across the restart.

## Runtime issue to investigate

Run the [standalone diagnostic](../../../../tools/probe_gen2_completed_seasons.py) in a locked environment separately from the green smoke test. The probe performs an ordinary transition from S2W1 without scheduling further editions.

| `saved_completed_seasons` | Gen I with Saved v2 | Gen II L5/K-27 |
| --- | --- | --- |
| S2W1 after Save | `[0]` | `[0]` |
| S2W2 draft before Save | `[0]` | `[0]` |
| S2W2 after Save | `[0]` | `[]` |
| S2W2 after cold restart | `[0]` | `[]` |
| Persisted boundaries | `[0]` | `[0]` |

The ordinary inspection path is `GET /admin/runs/run/branches/branch/calendar-tour`. On both pins, the authenticated prefix grew from four to five transitions while the signed window kept one. The season boundary moved into that prefix. Concatenating the prefix and live window reproduced the complete stock transition sequence. All eight commands passed separate replay verification. On #2189 with `SQUASH_GEN2_READ_V2=1`, a request to `/v2/verified` for the same HEAD and snapshot also returned `[]`. The active-only reply omits that field by design. The verified response describes completeness of edition evidence and explicitly reports no full replay.

On the reviewed code, `L5Runtime._close_history` moves older transitions into the closed prefix. `api/gen2_admin.py` supplies `runtime.signed` to `CalendarTourService._inspection_from_context`. Its call to `completed_season_indices` scans transitions in that signed state. `EditionInspection._combine` reattaches edition evidence and contributions. The runtime owner should recover completed boundaries from authenticated Saved history while preserving the previous Saved view during an unsaved draft. Recheck restart, Restore, a damaged prefix, foreign branch identity, repeated rollovers and concurrent writes.

One earlier screen used the same physical backup across both production pins. All eight Preview impacts, Execute results and checkpoint hashes agreed. The S2W2 checkpoint was `c6a66420bd743de0f904ff4136c279a7abf6c020bd204857470d2ca12937cb4d`. The two standalone reruns each created new synthetic identities. They reproduced the discrepancy with `mismatch=true` and exit code 1 in 288.005 and 278.789 local seconds. A failure without the structured output line needs separate investigation.

```sh
PYTHONPATH=src:. BETA_ENGINE_MATCH_WORKERS=0 python tools/probe_gen2_completed_seasons.py
```

To test the detached #2189 production source, set `CANDIDATE` to the absolute path of the tested package. From an independent checkout of the exact #2189 pin run the command below.

```sh
PYTHONPATH="$PWD/src:$CANDIDATE:." BETA_ENGINE_MATCH_WORKERS=0 \
  python "$CANDIDATE/tools/probe_gen2_completed_seasons.py"
```

The original `plan_second_season` path with two newly scheduled editions remained unverified at disconnection. The [completed plan and the shorter probe](FOLLOWUP.md) now cover both variants.

## Compatibility decisions

Keep the original W6/W52/W61/W80 gates. They cover two entire seasons, changed point tables, country deltas, signed archive reads, explicit horizon extension and the second-season Restore. Physical rope nodes, digest reuse, Saved v1 routing, downgrade refusal, rollback, migration, fallback and competing writes also retain their existing checks. The W52/W80 closure test exercises a distinct v8 checkpoint and a separate closure operation.

On private S2W1 copies, the complete-season archive, records, Viewer and Restore preflight returned HTTP 200 on standard Admin and HTTP 404 on L5. The incomplete season returned 409 and 404 respectively. Both refused the incoming Best 12 Preview on the v13/v5 native path. Standard Admin restricts native competition edits and Gen II reports the L2 policy action as unsupported. Keep the v10/v2 W4 policy override and rollback tests.

## Regression detection

Independent static review requested direct Save and Restore trigger paths, explicit conflict codes and unchanged GET checks following each refusal. The reviewed revision adds these controls and a changed-seed rejection for a closed receipt. A second review found no blocking issue for the additive scope.

In a separate detached checkout, each completed mutation was tested with both earlier integration commands and the new smoke under the same change. The harness checked file identities, restored the changed file and required a clean tree between cases. The fixture mutation affects only the new pair. The other four exercise defects in the disposable production copy.

| Isolated fault | Prior integration checks | Additional smoke failure |
| --- | ---: | --- |
| Create a v1 source instead of v2 | 35 passed | Actual storage format |
| Return the Save revision as its own parent | 35 passed | Parent identity |
| Add one point to the first L5 ranking row | 35 passed | Rankings |
| Allow an older draft version on Save | 35 passed | HTTP 201 instead of 409 |
| Restore the former HEAD instead of the selected ancestor | 35 passed | Checkpoint after reopening |

These findings apply to that internal workflow only. The connection was lost during a sixth isolated history-read mutation. The [subsequent run](FOLLOWUP.md) verifies detection and cleanup. The reviewed code includes no production mutation.

Additional offline checks accepted eight original inspection pairs and rejected the observed S2W2 discrepancy plus 17 altered projection and award cases. Independently deriving each player's awards from semifinal and final winners caught a common identity swap in both rankings. This extra check used recorded responses. The live test checks paired equality and the fixed distribution. Two private SQLite copy orders, two concurrent backups, rollback, confined corruption, interruption after one page and rebuilding from the same seed also passed.

## Cost and selection

The [internal workflow](../../../../.github/workflows/gen2-internal.yml) retains its 12 old pull-request patterns, Draft behavior, push branch, timeout, dependency installation and both earlier commands. It adds 18 direct patterns, manual dispatch, one separate smoke invocation and a tracked-file write check. These additions can cause more work, including on Drafts. The path list covers named direct dependencies. It provides no transitive selection guarantee.

| Local invocation on the reviewed code | Passed | Wall s | Pytest s |
| --- | ---: | ---: | ---: |
| Existing K-27 checks | 11 | 2.410 | 1.30 |
| Existing Admin and migration checks | 24 | 261.129 | 255.94 |
| Added paired W6 smoke | 1 | 435.239 | 430.21 |

The paired step used 337.126 CPU seconds with 801260 KiB peak RSS. The three invocations totaled 698.778 wall seconds and 543.817 CPU seconds. That left 381.222 seconds against the 18-minute job timeout before CI-specific setup and teardown. This is a local budget check on one CPU of a shared Linux host. The archived reports distinguish wall time, pytest time and child-process CPU time. Separate acceptance policy and preflight wiring tests passed 51/51. The new smoke reported 196 warnings, including a SQLAlchemy `PoolEvents.reset` callback signature deprecation. The storage owner should review `saved_v2_hooks.py` and preserve pool invalidation tests.

[Historical job 151979353643 on #2192](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009744/job/151979353643) reports 242 seconds workflow elapsed, 108 seconds from job creation to start, and 132 seconds job runtime or 2.20 runner-minutes before this addition. No candidate billing, hosted runtime or savings are inferred. Re-run the commands in [evidence.json](evidence.json) on the final checkout using the locked Linux requirements and CPython 3.11.16. Removing the additive files and restoring the previous workflow requires no conversion of live data.
