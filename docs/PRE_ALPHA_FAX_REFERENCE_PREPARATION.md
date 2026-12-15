# Copied FAX 2000/01 preparation

## Reviewed opening plan on the copied Calendar, 11 December 2026

This follow-up builds on #2075, `066b4fc8d2db2b38aff9bba29b23957d528ea8b6`.
The opt-in test below uses the graded awards, V1 source and the 1,000-player
request described below. An unplanned request still exercises the historical
W1 diagnostic path. Do not count those W1 snapshots as the YW31 publication.

1. For the disposable copy only, pass the **contents** of
   [the approved JSON](../tests/support/fax_reference_opening_v1.json)
   as the optional `opening_plan` field of the existing Preview request.
   The service pins its canonical SHA-256 to
   `a1ebbba477f368c3ee789dae896f1f02ff27e640fd244aa49ffe77dc5fe7cd18`.
   It checks the World and Calendar identities and versions and the two
   ranked W1 Edition IDs, dates and draw sizes. Unknown extra fields,
   changed dates and altered evidence requirements are rejected.
2. Review the returned request and Calendar fingerprint. Pass the returned
   request and canonical hash of the whole new Preview to Materialize.
   Switching plans, including dropping the plan, requires another review.
   A successful copy can have `ready_to_materialize=true` at Preview and
   `ready_for_long_acceptance=false` in the resulting input profile.
3. The captured Calendar Package version stores the plan in
   `provenance.fax_reference_opening`. No event override, early ranking,
   Turn Pro, application, eligibility verdict or announcement is created.
   The initial ranking remains a W1 publication. The copied-FAX W1 ranking
   and Entry helpers reject Preview and Apply. The input gate also blocks
   the FAX probe before starting a Full Simulation parent. Check
   `FAX_PRESTART_EVIDENCE_REQUIRED` after reopening the exact Saved HEAD.

Run the following focused tests from the repository root with Python 3.11.

```bash
GITHUB_EVENT_NAME=fax_reference_preparation python -m pytest -v --maxfail=1 \
  tests/application/test_pre_alpha_fax_reference_materialization.py \
  tests/application/test_pre_alpha_fax_acceptance_profile.py \
  tests/application/test_pre_alpha_fax_current_entry_decisions.py \
  tests/api/test_pre_alpha_fax_reference_preview_api.py \
  tests/api/test_pre_alpha_fax_reference_preparation_api.py
```

The timing sensitivity check on the reopened Calendar assumes, solely for
Preview, notice in S1 W1 and Main opening in W2. Under the existing two-week
Main and one-week Q defaults, Main closes in W3 and Q closes in W4.
`FAX-ACCEPT-WT-003` through `006` play in W2–W4 and need an earlier starting
point with those defaults. `007` in W5 can fit the windows. The W3 ranking
is still missing at W1. No schedules are confirmed by the check, no real
announcement in W1 is assumed, and the approved plan covers only 001/002.

**Shared handoff.** The timing owner can read the stored plan through
`pre_alpha_fax_reference_opening.opening_plan_for` on an authenticated
Run Package snapshot. Verify the actual publication, individual professional
status, decision times and competition identity before replacing the
FAX-only restriction. The current restriction is intentionally unconditional
for the planned W1 pair. Ordinary shared APIs are unchanged. The earlier
unplanned diagnostic remains available for comparison.

## Opening week on the graded test copy, 11 December 2026

Base `buuk b23afeb8f98c57fa02907094b2f16fa046cfddc5` (#2049), Master v90
§§13.9, 15.1, 26.1–26.2, 31.28 and 31.41. These checks cover one editable
copy. The older evidence below uses a different, zero-award test input.

The unmodified source has 80 planned World Tour Editions with missing Q awards.
On fresh SQLite, Preview lists all their IDs and Materialize returns 409 before
creating a Run. There is also a separate false positive. With complete Q tables,
removing only Gold `round_of_32` still returned `ready_to_materialize=true`
on [the unmodified production code](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48870538985/job/150286662603).
The 24 entrants occupy a Main bracket of 32 with eight BYEs.

Preview and the Saved input profile now use the same physical Q/Main stages
as the Saved FAX Draw. The shared Calendar/Entry requirements also stay in
force. Preview sorts `point_blockers` by week and Edition, distinguishes missing
and invalid physical awards, and lists extra Calendar gaps separately. The new
field participates in the review fingerprint. Refresh Preview before confirming
a previously reviewed copy. No historical Calendar bytes or source IDs change.

### Test inputs and reproduction

The owner delegated qualification point calibration for tests only.
`tests/api/fax_reference_points.py` v1 halves the Main R32 loss at each step,
rounding up. Each qualifier receives the Q winner award in addition to the
Main award under the existing rules. These values live in a temporary Category
registry and the copied Calendar. They do not set global FAX defaults.

| W1 Edition | Main / Q | Main R32 | Q winner | Q final loss | Q semifinal loss | Earlier Q loss |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| FAX-ACCEPT-WT-001 Gold | 24 / 16 | 80 | 40 | 20 | 10 | Unreachable |
| FAX-ACCEPT-WT-002 Platinum | 32 / 24 | 140 | 70 | 35 | 18 | 9 |

Gold has four sections of four. The aggregate Calendar check also requires an
authored `qualification_round` value. The isolated test table supplies 5 for
that key. The physical draw never awards it. Platinum has four sections of six
padded to eight places each and really needs this stage.

Use Python 3.11 with the project's test dependencies, from the repository root.

```bash
GITHUB_EVENT_NAME=fax_reference_preparation python -m pytest -v --maxfail=1 \
  tests/api/test_pre_alpha_fax_reference_preview_api.py \
  tests/application/test_pre_alpha_fax_acceptance_profile.py \
  tests/api/test_pre_alpha_fax_reference_preparation_api.py
```

The graded case uses a private copy of `official_fax_world` V1 (semantic tree
`01ea1619cd705318d4294d37b50bb655070e0a1b4c18eeecb3807dee40c2cbc1`),
seed 200001, target 1,000, Best 15, 61 weeks, offset 37, start 2000 and the
50-season horizon. The release endurance requirement is 25 completed seasons.

1. POST `/admin/seasons/2000/2001/category-points/initialize`, then PUT each
   complete table via the Category API in an isolated test server.
2. POST `/run-containers/pre-alpha/fax-reference/preview` and `/materialize`
   bound to the hash of that review.
3. Under the copied Admin branch's `authoritative-simulation/pre-alpha`,
   preview and apply `fax-current-week/ranking-snapshots` and
   `fax-current-entry` for the two W1 IDs together.
4. GET `ranking-candidates/save/preview` on that branch, POST
   `ranking-candidates/save` with its exact draft version and fingerprint.
   Restart the API on the same SQLite file. Verify the new Saved HEAD hash,
   the 1,000 active identities, Calendar tables and frozen Entry decisions.
5. Inspect `fax-entry-validation-policy-gate` and POST
   `fax-long-acceptance/probe`. The [graded Save and restart test](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48871309145/job/150289400848)
   reached `entry_process_required` and `application_validation_policy_unresolved`
   on `5d0491ef28701805a4d98522374b5093cd3cf768`. No application verdict was invented.

### Handoff for Work and the owner

- Both Editions start in W1. Inspect `packages/calendar/calendar-2000-2001/editions/{event_id}/entry-timing`
  on the Admin branch. Preview opening Main at S1 W1 with default 2+1 week
  windows. The windows cannot end before W1 play. There is also no
  `native_announcement_week`. Master §13.9 requires a full week of public
  notice before the earliest operation, including Entry. The current materializer
  uses the legacy lifecycle and cannot certify v87 participation.
- **Owner approved on 11 December 2026 for these two test Editions only.**
  [Opening plan v1](../tests/support/fax_reference_opening_v1.json) uses
  calendar year 2000. Announce in year week 29, open Main in weeks 30–31,
  open Qualification in week 32, draw in week 36 and play in week 37 (S1 W1).
  Require a separately evidenced initial ranking published in year week 31
  and recorded Turn Pro before application or wild card. This is a timing
  input. It supplies no actual publication, ranking rows, eligibility verdicts
  or Draw. The current W1 ranking cannot stand in for the earlier publication.
- Work should assign the shared timing and eligibility work. The current
  `src/beta_engine/domain/tournaments/edition_entry_timing.py` resolver accepts
  only in-Run positions. Keep its ordinary checks. Add an explicitly owned,
  reviewed pre-start source for the approved plan. Reuse validation and its identity
  checks in `src/beta_engine/application/authoritative_run_simulation_driver.py`
  (`commit_explicit_application_validation_slot` requires one decision per
  frozen pair). The FAX gate in `pre_alpha_fax_entry_validation_policy_gate.py`
  must keep blocking until actual validation evidence exists.
- For the redundant Gold key, the shared consumers are
  `src/beta_engine/application/season_entry_batch_service.py` and the driver's frozen point distribution.
  The shared `src/beta_engine/domain/tournaments/models.py` computes stages from field sizes.
  If simplifying this contract, version the use of physical stages for both
  consumers together and preserve existing serialized computed fields.

No match, confirmed result, published tournament award or signed season is
established on this copy. Independent MatchEngine tests exercise both shapes.
The 80 ordinary Gold/Platinum events alone do not supply Finals, Individual
World Championship, lower-Tour execution or a follow-on Calendar. Use #2053
only on actual signed completed seasons with an independently reviewed plan.

---

# Copied-FAX reference preparation — 30 October 2026

## Reproduced blocker

On `buuk` `edd237b7a2d5e1d69cf96aafce13799bf428253b`, actual HTTP
Preview → Materialize created and Saved 1,000 generated players, 80 World Tour
Editions, the initial ranking and authoritative Week 1. The input profile reported
ready. After adopting both current-week Tournament Ranking Snapshots, real Entry
preview failed because every newly generated ranked Edition had an empty points
table. This is a preparation defect, not evidence that the native or legacy
simulation engines cannot handle the copied fixture.

## Corrected boundary

The acceptance Calendar source now snapshots the same Season Category Points
initialization candidate used by an ordinary calendar preview. It does not write
the global Category registry, invent missing stages or consult it during replay.
Existing authored zero awards remain zero; missing qualification awards remain
missing. The Edition payload and source/preview fingerprints bind the entire table.

Reference Preview lists `incomplete_points_event_ids` and cannot be ready while a
World Tour Edition fails its existing points-completeness contract. Materialize
rejects that input before creating any Run. The existing input profile also reports
`FAX_ACCEPTANCE_RANKING_POINTS_INCOMPLETE` for an already-copied incomplete Calendar.
The historical schema names and source version remain; changed contents produce
changed fingerprints and require a fresh review. Stored earlier Runs are not rewritten.

Materialize captures World and Calendar documents once, validates their combined
preview fingerprint and installs those exact captured documents. It no longer
re-reads a possibly changed live source after creating the Run. Changes before
capture invalidate the reviewed preview; changes after capture cannot substitute
unreviewed Package bytes.

## Actual integration evidence

`tests/api/test_pre_alpha_fax_reference_preparation_api.py` uses the real HTTP API,
generator, World/Calendar adapters, ranking publication, shared-snapshot Entry AI,
Full Simulation driver and SQLite. It:

1. Copies the versioned built-in FAX World to an isolated read-only source.
2. Authors complete Category tables using the normal HTTP configuration API. Zero
   qualification awards here are explicitly disposable test inputs, **not FAX canon**.
3. Rejects a stale award/source preview before any Run exists.
4. Materializes and Saves exactly 1,000 generated players and 80 Editions.
5. Changes the live global points table and proves the Run-owned Saved profile stays
   unchanged; the already-copied source does not follow that live change.
6. Adopts the current-week ranking snapshots, including a real identical retry.
7. Freezes actual Entry decisions for the two Week-1 Editions from a shared snapshot.
8. Runs the real long-acceptance probe, which stops at
   `application_validation_policy_unresolved` without fabricating validation.
9. Opens a fresh API server/SQLite connection and verifies the same input profile,
   Entry authority/policy gate, immutable Saved Revision/hash and 1,000 identities.
10. Verifies the copied and original FAX source hashes remain unchanged.

The separate contract tests cover World/Calendar source changes both before
review confirmation and during Run creation, missing-point versus zero semantics,
read-only previews and historical snapshot independence.

`Pre-alpha FAX Reference Preparation` runs these exact bounded contracts and real
HTTP/SQLite scenario on a Ready candidate or manual dispatch. Draft skips do not
count as evidence. It leaves existing native/browser/release gates unchanged.

## Remaining boundary

The repository's baseline Category tables do not define all qualification awards.
This change deliberately reports that missing input rather than deciding it. A
complete disposable test configuration can reach the real automatic application
eligibility/deadline policy boundary; that policy remains OPEN. No Entry Fields,
Draws, results, native population owner or application validation are fabricated.

This proves reference **preparation**, not a played 80-Edition season, a native
reference migration, Save/replay of tournament results, historical intake realism,
lower-Tour aggregation, the mandatory 50-season acceptance or release readiness.
The next dependent sporting slice needs the owner's actual policy decision.
No unrelated Viewer work or pending PR #1662/#1670 files are changed.

### Saved-context readiness follow-up

Input readiness also rejects a read-only Branch and a missing/dirty/foreign Working
Draft, pending changes or a base that differs from the Branch Saved HEAD. Counts
alone cannot advertise an unsaved context as executable. The real API scenario
injects read-only, dirty and stale-base states into its disposable SQLite fixture,
verifies both the read-only profile and probe rejection without database mutation,
then restores the fixture for the remaining preparation assertions. This deliberate
negative test is not evidence of a manually repaired 50-season acceptance.

### Authenticated inputs and concurrent reads

A clean draft flag is not Saved evidence. The profile now uses the existing Run
calendar read authority to authenticate the ORIGINAL entire Saved payload/hash
and clock, then loads its typed InitialWorld and Package components and compares
them with the typed live inputs. Independently rehashed unsaved replacements
produce `FAX_ACCEPTANCE_INPUTS_NOT_SAVED`; damaged Saved bytes fail closed.

An explicit SQLite read transaction anchors all profile reads to one snapshot.
The actual HTTP test commits a dirty draft and a rehashed changed InitialWorld
from another connection after the reader has selected its draft. The in-flight
reader returns its consistent pre-write snapshot; a fresh read sees both changed
inputs and blocks. No locks, writes or cached readiness token are introduced by
the profile. A profile is point-in-time evidence; execution retains its existing
transactional writer guards and cannot treat an earlier profile as authority.

The new helper runs deliberate corruption/concurrency checks only on disposable
SQLite data. It restores those test inputs before the ordinary preparation flow;
this does not certify a manually repaired release run or a 50-season test.
