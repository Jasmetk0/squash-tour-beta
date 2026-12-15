# W6 parity after the review

**Keep the independent legacy gates.** The added check compares the two real runtimes through S2W1, restores S1W5 and continues to S1W6. An additional diagnostic reproduced an incorrect completed-season list in Gen II from S2W2 through S2W4. The internal workflow compiles the separate diagnostic and runs the paired S2W1 test. The S2W2 diagnostic is run separately and currently exits 1 on the discrepancy. No production code, existing test command, approval rule or release requirement changed.

The [machine-readable record](followup.json) separates the hosted pilot, the reviewed local code, the separate #2189 comparison and the new local checks. The [first handoff](README.md) records the earlier snapshot. The table identifies the code used for each result.

| Pin | Evidence |
| --- | --- |
| `642e209574408af660c8c44713e6e6133812aad9` | Original production baseline |
| `618a03c6816a942c348f7145e0d8f4d11199274a` | Six isolated faults and the stock season-two probe |
| `60c378bf209b559c3809a7a6c0225aba5ee52089` | Detached #2189 production comparison with the same test package |
| `944c7439a5705a848cdde7b443e202aa556470a7` | Draft #2221 pilot, same Git tree outside docs as the reviewed code |
| `d3773cca99131a1033a2678a25e56a579e541e1d` | GitHub test merge for the pilot, same Git tree as its PR head |
| `8778d32553057ed8c6c3767a40e1ff46b2e3c9d7` | Reviewed checks, isolated stale HEAD controls and first local rerun |
| `61a3664553f2bc01d981f61e7db2a49a81870678` | Named command and replay inputs, intermediate trigger scope |
| `ddf2869057c80dc197577abdf4dc5ee458473a87` | Added three production paths, final code measured locally below |

<details>
<summary>Verify the Git tree, source files and collection identities</summary>

This check compares a clean checkout with the candidate Git tree outside documentation, verifies five source hashes and checks the collection identities recorded on both local pins. It runs no tests. Matching hashes do not authorize reuse of any prior test result.

```sh
python - <<'PYTHON'
import hashlib
import json
import subprocess
from pathlib import Path

def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args])

def identity(nodes):
    return hashlib.sha256("\n".join(sorted(nodes)).encode()).hexdigest()

folder = Path("docs/diagnostics/test_suite22_overnight/gen2")
record = json.loads((folder / "followup.json").read_text())
pilot = (folder / "evidence.json").read_bytes()
pins = record["pins"]
collection = record["collection_check"]
review = record["independent_static_review"]["report"]
if pins["candidate"] != collection["source"] or pins["candidate"] != review["source_commit"]:
    raise SystemExit("Wrong source commit")
if len(pins["candidate_files_sha256"]) != 5 or pins["candidate_files_sha256"] != review["input_sha256"]:
    raise SystemExit("Different reviewed source list")
if hashlib.sha256(pilot).hexdigest() != collection["previous_archive_sha256"]:
    raise SystemExit("Different pilot record")
groups = json.loads(pilot)["collection"]["nodes"]
workflow = [item for group in groups.values() for item in group]
legacy = collection["legacy_ids"]
if len(set(workflow)) != 36 or len(workflow) != 36 or len(set(legacy)) != 16 or len(legacy) != 16:
    raise SystemExit("Unexpected collection")
intersection = sorted(set(workflow) & set(legacy))
if len(intersection) != 2 or intersection != collection["intersection"]:
    raise SystemExit("Changed overlap")
for key, revision in (
    ("candidate_measurements", pins["candidate"]),
    ("before_named_inputs", record["argument_refactor"]["source"]),
):
    run = record[key]
    if run["pin"] != revision or run["workflow_ids_sha256"] != identity(workflow):
        raise SystemExit("Wrong workflow identity")
    if run["legacy_ids_sha256"] != identity(legacy):
        raise SystemExit("Wrong legacy collection")
if git("status", "--porcelain", "--", ".", ":(exclude)docs"):
    raise SystemExit("Local source changes")
entries = git("ls-tree", "-z", "HEAD").split(b"\0")
selected = [row for row in entries if row and row.split(b"\t", 1)[1] != b"docs"]
if hashlib.sha256(b"\0".join(selected)).hexdigest() != pins["candidate_root_without_docs_sha256"]:
    raise SystemExit("Different Git tree outside docs")
for path, digest in pins["candidate_files_sha256"].items():
    if hashlib.sha256(git("show", "HEAD:" + path)).hexdigest() != digest:
        raise SystemExit("Different source in " + path)
print("Source and collection records match")
PYTHON
```

In a local negative check, changing only the record directory in this command allowed us to test disposable copies. The original records passed before and after the trials. All fourteen inconsistent copies were rejected, including a swapped ID with the original count, a stale commit and a changed file digest in both records. This is a consistency check. It cannot authenticate an untrusted archive.

</details>

## Checks added since the pilot

The [award check](../../../../tests/api/gen2_season_awards.py) derives the score from each point winner, including point-free replays, and checks both sides of each score update. It verifies completion under the real W6 fixture's best-of-five, first-to-11 and win-by-two settings. Each set feeds a match winner. Each edition has two semifinals in slot 4 and its two winning players meet in slot 5. All six published outcomes must agree with the corresponding rally histories and both stores. The champion earns 100, the finalist 60 and each semifinal loser 30. The checks bind each award to its player, edition, publication time, contribution, counted result and published W5 rank. At first publication W4 has no prior ranks, all eight players have one result of equal age and no disciplinary zeros. The independent W5 order check hashes each run, branch and player identity using sorted compact UTF-8 JSON, verifies the W4 application token and orders equal-point players by that token. This applies only to the fixture's application-based roster. The earlier full-result comparisons and fixed point distributions still run.

The [paired scenario](../../../../tests/api/gen2_season_pair.py) reuses the real prior Saved HEAD for the second slot and for the season boundary. The first is the shared migration source. The latter is each runtime's own saved W5. In both paths the valid Preview token, command ID and current fingerprints stay intact while only `expected_saved_head` changes. Preview and Execute must each return 409, `calendar_tour_conflict` and the specific source-change message. A separate GET after each refusal must exactly equal the preceding inspection. The original valid request must then succeed.

The two lengthy functions identified in review now delegate checkpoint, history, Restore and continuation checks. Of 124 earlier Python assertions, 123 retain identical syntax trees. The complete sequence check moved from a local closure to `_complete(runtime, key)` with the same equality and key. The new total is 180. Syntax and counts supplement the execution evidence.

The offline controls use synthetic W4 and W5 recordings on the baseline and #2189. All eight inspections passed when combined with the six corresponding results. Each of 24 in-memory changes preserved equality between the affected fields in both paths and the two sorted point distributions. All failed the new check, including a common swap of two tied ranking rows with updated ranks, a corrupted application token, a different winner, one replay receiving a point and changed pre-rally or post-rally scores. The individual cases and rejecting functions are in the JSON record. These controls assess the comparison logic on recorded inputs.

A separate comparison on the final source enumerated every ordering of players within the three equal-point groups. There are 2 × 2 × 24 = 96 permutations. We moved full rows and reassigned ranks on both sides, preserving the awards, counted results, player identities and all points. The earlier helper's pair and distribution checks accepted all 96 on each of the two production captures. The individual award checks also accepted them. Only the original order passed the additional token check. On each capture both runtimes rejected all 95 alternatives at the same assertion. Both captures use the same synthetic seed. This comparison tests the recorded views. It gives no result for a complete mutated HTTP or replay run.

The score check starts with each recorded rally winner. It does not simulate the rallies a second time. An unchanged GET after a refusal covers the visible inspection. It cannot prove byte-level immutability of every database page.

The pilot’s CodeScene review flagged complexity and argument counts. The revised helpers use `TourOperation` for the action, command ID and optional edition and `ReplayCounts` for the expected number of steps and revisions. The three functions `commit`, `advance` and `audit_replay` now take at most four parameters. A separate local check verified both record definitions, unpacking and the ten calls. It expanded the named arguments back to the earlier form and compared all four Python modules with the prior code. Every resulting syntax tree matched. All 180 test and helper assertions plus the four standalone diagnostic assertions matched directly. An independent read-only review of the final Git objects confirmed the same 184 assertions and the ten calls. It separately verified the original replay expectations of eight steps over nine revisions with Restore and eight over eight in the standalone diagnostic. The record includes the review and its limits. The remote code quality check still needs to run on the updated PR head.

## Selection and cost

The [workflow](../../../../.github/workflows/gen2-internal.yml) keeps Draft and Ready behavior, the existing push branch, manual dispatch, locked environment, 18-minute timeout, commands and tracked-file check. The follow-up only adds paths. No Draft exclusion or custom pull request activity filter is present. The default opening, reopening and synchronization activities still apply. Marking a PR Ready by itself is outside those activities. The pilot added `workflow_dispatch` to the file. Live dispatch on the default branch was not verified. A static walk from the test, probe and two conftest files found 26 top-level test and tool modules in the pilot. Nine already had triggers. Ten missing modules execute during preparation. Seven are imported at collection or startup. All 27 modules including the new award helper now have triggers, plus both package initializers, `pyproject.toml` and the built-in FAX world input. The two ranking modules used for first publication are explicit triggers too. An independent whole-job review found no missing paths among 33 test and tool files including package initializers. This bounded audit excludes function-local imports unless the static call review identified their use. It gives no general guarantee for dynamic imports or unrelated production dependencies.

A separate offline check compared the workflow with the pilot after removing only the path lists. The intermediate workflow had 54 paths. After reviewing the production imports, we tested each of the 57 final paths by deleting it once and misspelling it once in memory. All 114 changes and eight structural mistakes were rejected. These include dropping manual dispatch, filtering out Drafts and suppressing a failed step. This validates the reviewed specification. It does not simulate GitHub path filtering for incomplete diffs.

| Replay of 118 first-parent integrations | Additional matches | Cumulative |
| --- | ---: | ---: |
| 12 original paths | 11 | 11 |
| 18 pilot additions | 16 | 27 |
| 10 called helpers | 0 | 27 |
| FAX input, pytest settings, package initializers and new helper | 0 | 27 |
| 7 collection and startup imports | 1 | 28 |
| 2 ranking dependencies | 1 | 29 |
| Canonical digest helper | 0 | 29 |
| Global match calculation | 3 | 32 |
| Sporting checkpoint | 2 | 34 |

The exclusive start is `4e6302193bfb4e8f941a710c7697f3d24f164e0e` and the inclusive endpoint is the baseline above. We compared each first-parent diff using the fixed workflow versions in the table, including deletions and both sides of renames. No diff exceeded 300 paths. Of the 16 additional pilot matches, 13 included `repositories.py` and 10 had that path as their only new trigger. Import paths matched #1827, already selected, and #2156, where `tests/conftest.py` was the sole new reason. The additional #1889 hit changed both `domain/rankings/calendar_official.py` and `domain/tournaments/calendar_tour.py`. That PR reused snapshot and authority fingerprints and the published edition results inside a replay scope. It left the tie rule intact. A change to either module now selects the paired contract.

A second audit resolved 18 directly imported production modules in the six workflow test modules, the two new Python helpers and the diagnostic. This includes function-local imports. Two lacked explicit coverage at the intermediate pin. `domain/run_packages.py` provides the canonical checkpoint digest. `domain/tournaments/calendar_global_slots.py` supplies match calculation and is imported by the existing serial result encoding test. The additional indirect dependency `infrastructure/db/calendar_sporting_checkpoint.py` supplies Save and checkpoint decoding. The first path had zero historical hits, the second added #1883, #2025 and #2039, and the third added #1921 and #1957 after accounting for #2025. All 18 resolved imports are covered by final paths. String imports, arbitrary package initialization and the complete production call graph remain outside this check.

One concrete gap is `domain/matches/match_engine.py`. The triggered slot module calls `MatchEngine`, but changing only its implementation falls outside the internal workflow paths. The #1882 integration changed this module and ten other files and did not match the final internal paths. Run the internal workflow manually when validating indirect sporting dependencies. Separate critical and equivalence gates remain necessary.

A line-level review of the ten `repositories.py` matches used both versions of every edited function. The modified areas include cold lineage and content hashing in #1834, #2013, #2038 and #2043, validated HEAD admission in #1970, Save in #1945 and #2049, direct revision access in #2037 and Restore in #2034. The #1943 integration changed fork handling and module-level code. The W6 pilot does not establish full fork coverage. The JSON record identifies the edited functions. This static review cannot justify suppressing any of the ten cases.

Three intermediate matches show why a single apparent trigger cannot prove redundancy. In #2016 the matched router changed a Full Simulation task handler and in #2041 the matched router added a Save status endpoint. The same diffs changed checkpoint handling and the database engine respectively. In #2047 only the body and marker of a different test in `test_calendar_global_slots.py` changed in the matched module. The PR also changed checkpoint capture. The JSON record lists the other production files in each integration. Keep the existing paths.

Future PR diffs, pushes and reruns may differ from this replay. The model below assumes one job per extra matching integration at the pilot's measured 410 s. It excludes the cost of the new step on the original 11 matches, runner variability and queue or billing effects. No spending reduction is claimed.

| Fixed scopes compared | Extra matches | Modeled job seconds | Modeled runner-minutes |
| --- | ---: | ---: | ---: |
| Intermediate against pilot | 2 | 820 | 13.67 |
| Final against intermediate | 5 | 2,050 | 34.17 |
| Final against pilot | 7 | 2,870 | 47.83 |
| Final against baseline | 23 | 9,430 | 157.17 |

[GitHub job 152161956754](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49432802764/job/152161956754) on the pilot passed. Creation to workflow update was 495 s. The job waited 84 s between creation and start, then ran 410 s, or 6.83 runner-minutes. Pytest reported 11, 24 and 1 passed in 2.68, 139.58 and 238.37 s. The new step took 240 s, including 234.64 s in the test call. The preceding two test steps took 4 and 141 s. GitHub returned Git tree `969b4fc9cc9b1afc01488c246419539a772c6882` for the checkout recorded in the job log. It matches the pilot head. The older [#2192 job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009744/job/151979353643) ran 132 s with the two earlier steps taking 1 and 108 s. The executions used different revisions and conditions. No savings, billed time, hosted CPU or hosted memory are inferred.

## Measured overlap with Fast CI

We checked the complete collection, phase records and merged results from Fast CI [49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552) and [49432802783](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49432802783). Both contained 5,154 passes, the same five planned skips and no duplicates across 13 shards. Ordered collection, shard assignment and outcomes matched. The JSON record lists the 29 earlier node IDs shared with this workflow. Eight come from directory validation and 21 from Admin and migration modules. The new paired node is outside the critical matrix.

**Keep those checks independent.** The pilot Fast CI and internal jobs used the same merge checkout, but Fast CI recorded Python 3.11.18 and all three internal pytest logs recorded 3.11.16. The focused preflight also uses a different event override and runs the migration module separately for early feedback. Across the 29 selected IDs, Fast CI measured 37.260 s setup, 1.330 s call and 0.010 s teardown on #2221. The W52 seed alone took 34.758 s, nested inside setup. In the internal workflow that seed also serves the full migration test. The 38.600 s phase total cannot be treated as potential savings.

## Candidate checks

Before changing the arguments, `8778d325` passed all 36 workflow tests and 51 policy checks. Its three workflow commands took 643.633 wall seconds, 502.910 CPU seconds and 632.40 pytest seconds. Its two separate probes reproduced the discrepancy on both production pins in 265.742 and 299.465 wall seconds. The candidate results below use the final source pin from the table. The workflow node IDs, 16 legacy collection IDs and ordered HTTP routes match the prior local run.

The local run used CPython 3.11.16 and the same hash-locked Linux dependencies. The three workflow commands retained the same 36 distinct node IDs. Collection preserved all 16 referenced legacy node IDs. Two are among those 36 tests. The remaining 14 were checked only for collection in this run. The probe module compiled, the tracked source remained unchanged and Ruff and actionlint passed. The two policy and preflight wiring modules separately reported 51 passed in 7.11 pytest seconds.

| Workflow command | Passed | Wall s | CPU s | Pytest s | Peak RSS KiB | Input blocks | Output blocks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K-27 directory | 11 | 1.739 | 1.371 | 0.95 | 59864 | 32 | 12232 |
| Admin and migration | 24 | 239.351 | 188.437 | 234.75 | 733644 | 952 | 627184 |
| Paired W6 | 1 | 438.955 | 350.445 | 434.56 | 812452 | 704 | 317960 |

The commands totaled 680.045 local wall seconds, 540.253 CPU seconds and 670.26 pytest seconds. The wall total leaves 399.955 seconds against the 18-minute limit before CI setup and teardown. Queue time is separate from the job timeout. Each command ran on one shared-host CPU. Linux wait4 includes waited children, reports the largest process RSS in KiB and provides raw block counts. Separate invocations use fresh generated revision identities. Runner speed and contention can differ. These results establish a local budget check only.

Relative to the prior local pilot, the HTTP logs record four additional Preview refusals, four additional Execute refusals and eight additional verification GETs. The pilot’s 128 Tour routes matched the hosted sequence exactly. Inserting a four-response challenge after pilot requests 17, 22, 79 and 90 yielded the 144 measured candidate routes in order. The comparison retains method, path, query and status and excludes ports and response bodies.

The two separate standalone probe runs took 290.842 and 277.492 wall seconds on the candidate and pinned #2189 production source respectively. Both printed the expected discrepancy and returned exit 1. Neither run contributes to the green workflow total.

## Focused stale HEAD checks

After one clean HTTP execution of the first global slot, we backed up the saved L5 store. Each of six trials used a separate copy and a new process. The earlier helper and the version that challenges an outdated HEAD operated on the same second slot. One intentional change allowed a stale Preview and a separate change allowed a stale Execute by substituting the current HEAD during revalidation. Both faults affected `L2Runtime` as used by L5. Each trial was isolated in a detached checkout. Source hashes and clean checkouts were verified after each trial.

| Production condition | Pilot helper on `618a03c6` | Reviewed helper on `8778d325` |
| --- | --- | --- |
| Clean | Valid command saved | Two explicit 409 responses, two unchanged inspections and the valid command saved |
| Stale Preview accepted | Valid command saved | Assertion failed on HTTP 200, HEAD and inspection unchanged |
| Stale Execute accepted | Valid command saved | Preview correctly refused, assertion failed on HTTP 201, HEAD unchanged with a dirty draft |

The pilot helper submitted only the valid command. Its three results and the reviewed clean result had identical hashes and checkpoints. The two failures required the specific unexpected acceptance. The JSON record contains every focused route, process exit, patch hash and timing. Including the initial preparation, the seven invocations took 113.646 local wall seconds and 90.304 CPU seconds, with a largest process RSS of 265372 KiB. These measurements belong to the two listed helpers before the argument refactor.

Three new invocations on the final source used separate copies of the same saved backup. The clean command and both intentional faults gave the same HTTP statuses, inspections after the clean refusals and final Save outcomes. The clean result and checkpoint hashes matched the earlier controls. These three invocations took 58.672 wall seconds and 46.756 CPU seconds, with a largest process RSS of 266208 KiB. No earlier trial time was counted again.

## Completed fault campaign on the earlier reviewed code

The initial interrupted attempt received no result or timing credit. After recovery the sixth fault was repeated from the start in a clean detached checkout. It returned Lifecycle and Health week one when ordinal zero was requested. The earlier directory and Admin checks passed in 2.09 and 233.73 pytest seconds. The paired test failed on the exact ordinal zero mismatch in 241.21 pytest seconds. The original source SHA-256 and clean Git state were verified after restoration.

All six faults on the earlier reviewed code passed the two earlier commands and failed the paired test at the expected assertion. The complete 18 invocations took 2797.980 local wall seconds and 2184.642 CPU seconds, with a largest process RSS of 797180 KiB. This one-time experiment includes a wrong fixture, wrong parent, ranking change, stale Save, wrong Restore and the history-read defect. The fixture change affects only the new node. These results belong to the measured pin and internal workflow. Other gates may catch some faults independently.

## Storage compatibility to monitor

SQLAlchemy 2.1.6 reported the old `PoolEvents.reset` signature in all 28 warning groups from the earlier Admin command and all 24 groups from the paired test on the final source. They account for 255 and 196 warnings respectively. SQLAlchemy expects `reset(dbapi_connection, connection_record, reset_state)`. At the measured pin [saved_v2_hooks.py](../../../../src/beta_engine/infrastructure/db/saved_v2_hooks.py) registers one callback with two named arguments and additional positional arguments for six pool events.

A separate process on `8778d325` used identical production and storage fixture bytes. Two `engine.raw_connection()` returns on a fresh in-memory SQLite engine produced no warning before importing the hooks. Repeating on another engine after import produced this exact warning twice. On a private SQLite file from `tests/infrastructure/test_saved_v2_store.py::_sqlite_store`, a one-connection pool reused a verified payload within a transaction. Returning the connection rolled back the transaction and cleared authentication. After an independent connection altered one synthetic child, the same driver connection correctly raised `SavedV2IntegrityError`. The observed cache epochs were 0, 2 and 4.

This is a future compatibility risk. The current invalidation behavior passed this limited check. The storage owner should verify the supported reset signature together with check-in, close, invalidation and detach. Preserve independent rollback and tamper tests. The low-priority scheduling time of this separate probe has no benchmark use.

## Season two and Phase 8

On disposable backups of the original S2W1 pair, both production pins ran the unmodified `plan_second_season` helper to S2W4. Each runtime completed 11 commands and seven explicit Saves. A client-side trace captured 61 aligned pairs per pin. The checks validate each store's HEAD and receipt separately. For each response they report its first differing field. On both pins 34 pairs had a difference, with 7 first seen in `state.editions`, 6 in Preview edition data and 21 in `saved_completed_seasons`. A first difference can hide later fields, including Preview impact. The report makes no broader equality claim.

The fourth response was the first difference. It was an inspection GET immediately after `s2-a:create`. The two closed editions stay in the standard collection. L5 has moved them to history. Reconstructing both lists with the new authority and each local HEAD reproduced both full SHA-256 values exactly. The new authority differed only in its correct `created_saved_head`. These identities are expected.

**The completed-season discrepancy persists.** At saved S2W1 both returned `[0]`. At saved S2W2, S2W3 and S2W4, standard Admin returned `[0]` and Gen II returned `[]`. Restart at S2W4 preserved that discrepancy. Both checkpoint fingerprints agreed. The L5 audit replayed 18 commands across 14 revisions from the migration root and the stock integrity check read 27 Saved v2 revisions. The [standalone S2W2 probe](../../../../tools/probe_gen2_completed_seasons.py) remains the shorter reproduction. It prints `GEN2_COMPLETED_SEASONS` and exits 1 on this discrepancy.

The static Phase 8 comparison covers the 21 pinned Draft heads in the JSON record. No reviewed diff touched `completed_season_indices` or `CalendarTourService._inspection_from_context`. The six changes to `runtime_l5.py` retained `_close_history` and `save` from #2189. Some drafts change decoding, attachment or Restore. Their runtime behavior still needs separate checks. The runtime owner should recover the authenticated completed boundaries while preserving the previous Saved view during an unsaved draft. Recheck a damaged closed prefix, restart, Restore, alternate branches and repeated rollovers.

## Exact diagnostic for the runtime owner

The probe builds two temporary stores from one newly prepared synthetic Saved v2 source. It needs no live career, historical database, credentials, web service or test fixture directory. Use Linux with CPython 3.11.16, OpenSSL libcrypto, free loopback ports and the repository's hash-locked Linux dependencies. Use a clean interpreter environment with default engine settings. Keep Python assertions enabled. Start at the clean root of the candidate code commit in the table. Later documentation-only revisions can be checked against the five recorded source hashes.

```sh
export CANDIDATE="$PWD"
test "$(git rev-parse HEAD)" = ddf2869057c80dc197577abdf4dc5ee458473a87 &&
  test -z "$(git status --porcelain)" &&
  printf '%s  %s\n' 4602ae214a9ad7a72dc975767e064e9a8034f8b5b28780cb7a843ca9bed38b4f .github/requirements/fast-ci-linux.lock.txt |
  sha256sum -c - &&
  python -m pip install --only-binary=:all: --require-hashes -r .github/requirements/fast-ci-linux.lock.txt &&
  python -m pip check
```

With those prerequisites verified, the reproducer on the unchanged baseline production code is one command.

```sh
PYTHONPATH=src:. BETA_ENGINE_MATCH_WORKERS=0 python tools/probe_gen2_completed_seasons.py
```

For the independent #2189 comparison, retain `CANDIDATE` and the same Python environment, then change directory to a separate clean detached checkout of `60c378bf209b559c3809a7a6c0225aba5ee52089`. The current checkout provides the production package. The candidate supplies all test modules. The short import check omits Python's implicit current-directory entry so its search order agrees with running the probe by file path.

```sh
test "$(git rev-parse HEAD)" = 60c378bf209b559c3809a7a6c0225aba5ee52089 &&
  test -z "$(git status --porcelain)" &&
  test "$(git -C "$CANDIDATE" rev-parse HEAD)" = ddf2869057c80dc197577abdf4dc5ee458473a87 &&
  test -z "$(git -C "$CANDIDATE" status --porcelain)" &&
  cmp .github/requirements/fast-ci-linux.lock.txt "$CANDIDATE/.github/requirements/fast-ci-linux.lock.txt" &&
PYTHONPATH="$PWD/src:$CANDIDATE:." python -P - <<'PYTHON'
import importlib.util
import os
import sys
from pathlib import Path

if not __debug__ or sys.version_info[:3] != (3, 11, 16):
    raise SystemExit("Use CPython 3.11.16 with assertions enabled")
for package, directory in (
    ("beta_engine", Path.cwd() / "src"),
    ("tests", Path(os.environ["CANDIDATE"])),
):
    if Path(importlib.util.find_spec(package).origin).resolve().parent != directory / package:
        raise SystemExit("Unexpected import location for " + package)
PYTHON
```

The check must complete without errors before running the probe.

```sh
PYTHONPATH="$PWD/src:$CANDIDATE:." BETA_ENGINE_MATCH_WORKERS=0 \
  python "$CANDIDATE/tools/probe_gen2_completed_seasons.py"
```

On both measured pins the probe ends with one `GEN2_COMPLETED_SEASONS` JSON record, `mismatch=true` and process exit 1. Verify all of the following fields. A generic failed process without this record does not reproduce the discrepancy.

| Field | Observed value |
| --- | --- |
| `s2w1` | `{"l5":[0],"saved_v2":[0]}` |
| `s2w2` and `s2w2_restarted` | `{"l5":[],"saved_v2":[0]}` |
| `persisted.closed_seasons` | `[0]` |
| `persisted.life_health_weeks` and `persisted.matches` | 8 and 6 |
| `replay.steps`, `replay.revisions`, `replay.anchor` | 8, 8 and `not-used` |
| `draft_versions.before_restart` and `draft_versions.restarted` | `[22,8]` and `[22,0]` in standard and internal order |

Each run creates new revision identifiers. Check the printed hash identities within that run. After a successful production fix, both S2W2 responses should retain `[0]` in both runtimes, the persisted boundary and replay evidence should remain intact and the diagnostic should return `mismatch=false` and exit 0.

No actual career, external data, dependency, sporting rule or runtime behavior changed. The independent stock archive, migration, fallback and release gates still apply. The owner retains merge and policy decisions.
