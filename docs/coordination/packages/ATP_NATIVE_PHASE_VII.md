# ATP Earth Phase VII · integration log · Draft HOLD

The sole ATP parent is #2467 at 5b7fb4d82db28aafc4ba898e6080d438546f2d7f.
It is 14 commits ahead of #2458 at 64f58bd3a3ab205f8a97c34877bb52f730b37eab,
with no divergence. Relative to buuk c0adda32e6f395b9d2a374657316fba438ca16db
the combined baseline is 58 commits ahead, zero behind. Review this candidate
as one replacement for the stack. Do not separately apply its sources.

## Signed history

Carry only the lifecycle reconstruction correction and its two boundary tests
from 0af254be0999ef4a8e1a0cfc96a36d7b94978a51. Forward a recorded sport_rng
to PreseasonSource. When absent, keep the original four arguments. Neither
generation defaults nor evidence from Saved careers change. No #2472, #2465,
#2471 or #2473 implementation is included.

Baseline [combined rehearsal](https://github.com/Jasmetk0/squash-tour-beta/pull/2467#issuecomment-8117341669)
covers a 58-match Saved Draw only. The [611-match Replay](https://github.com/Jasmetk0/squash-tour-beta/pull/2467#issuecomment-8106071975)
and [large draws](ATP_NATIVE_PHASE_VI.md) are independent historical evidence
for the respective synthetic checkouts. They do not prove this revision.
The local executor failed to provision. Record actual hosted results by SHA.

Keep the historical overlay on #2422 separate. No historical input, rights
clearance, product approval, external distribution or merge is implied.

## Playing the dense synthetic fixture

This diagnostic uses one 384-player W52 career, two decision slots per week,
a prior publication for the opening pair and a live Best 15 policy. No real
tournament dates, sport-specific eligibility or production imports. Entry
opens in advance. Live phased fields bind four dates for Main admission,
Q admission, Main seeds and Q seeds at Q minus 4, 3, 2 and 1 week respectively.
The two W1 rosters are explicit synthetic archival inputs. After their Draw
two players leave one Main, including a qualifier. The first two LL candidates
are unavailable or decline. Keep the existing Main BYEs intact.

| S1 fixture | Q weeks | Fields | Planned squash matches |
| --- | --- | ---: | ---: |
| M28/Q16 plus M32/Q32 | 1 | 2 | 98 |
| Announced M32/Q32 | 6 | 1 | 59 |
| Grand Slam M128/Q128, eight WC per phase and reserves | 13, 25, 35, 47 | 4 | 956 |
| Masters M56/Q28, seven sections, eight Main BYEs | 11, 17, 21, 27, 31, 37, 41, 45, 49 | 9 | 684 |
| Three sites M32/Q32, M28/Q16 and M28/Q32 | 9, 15, 19, 23, 29, 33, 39, 43, 51 | 27 | 1,377 |
| Total | 48 weeks of play | 43 | 3,174 |

Main follows Q the next week. Same-slot counts add across sites. The live
three-site choices reuse synthetic_joint_entry.v1 without named declines.
The tie-break only uses the interest sample already drawn. Keep zero unresolved
choices and check protected decisions and disjoint participants. This is a
high-interest synthetic population. No promise of field fill in ordinary play.
All full live fields are required by this test. The next S2 W4/5 M32/Q32 adds
59 matches and checks S1 W2 expiry at S2 W6. The complete plan is 3,233.
Two complete dense seasons remain a separate goal.

Use a development checkout with locked dependencies. The disposable runner
plays to an opened absolute week. The second entry point copies a trusted,
private checkpoint to a new directory before continuation. Use short stages
and allow room for SQLite backups, complete match evidence and Replay.
Never pass a user's installed career. These manifests detect accidental
mismatches and are not an authentication scheme for untrusted input.

```sh
export PYTHONPATH=.:src
python -m pytest -q tests/api/test_gen2_dense_w52.py tests/domain/test_opening_template_ownership.py
python -m tests.support.dense_w52_play --stop 11 --replay
# Alternatively retain independent stages in new directories.
python -m tests.support.dense_w52_stage ./s1-w11 --stop 11
python -m tests.support.dense_w52_stage ./s1-w15 --previous ./s1-w11 --stop 15
python -m tests.support.dense_w52_stage ./s2-w01 --previous ./s1-w15 --stop 53
python -m tests.support.dense_w52_stage ./s2-w06 --previous ./s2-w01 --stop 58 --replay
```

A successful checkpoint is written after a cold read and SQLite quick check.
Replay writes separate evidence only after reaching the same head from the
original root. On interruption retry from the preceding completed checkpoint
into another new directory. A same-week copy with --replay audits a finished
segment without advancing it. The CLI reports absolute opened week, distinct
match count, elapsed time and database size. Do not mix segments from different
careers. The staged CLI still needs a local execution with checkpoint restoration.

## Admin and Viewer

The [optional managed recipe](ATP_NATIVE_PHASE_VI.md) remains the ten-event
profile. Its preview now reads Main seeds and BYEs, Main and Q wild cards,
decision slots and Main champion points from the reviewed portfolio. Check
the second season change from 100 to 111 on the large fields only. An older
server can omit the entire rules block. Partial or inconsistent rules and
shifted dates disable just that optional profile. No new mutation or import
endpoint. The browser test checks the Saved W2 ranking on restart and compares
the still private S2 event's Entry history with an unknown ID. The dense
fixture is intentionally absent from the managed list.

## Cross-branch dependencies

[Disposable verification recipe](https://github.com/Jasmetk0/squash-tour-beta/tree/b93e56a9f89b8e160e8845f98782e76082d5c350/tools/atp_compat)
uses #2472 once, then #2465 and #2471. Keep both native_creation validators
and calls. Restore the original reviewed Main type on TemplateSeedPortfolioEdition
to prevent asymmetric widening through inheritance. Retain the PrestartWeek
and phase checks and verify reserve evidence before returning from nominations.

**Stop before #2473** at 8351b18c7af53bc68537a997a6b52379b2032f01. The follow-up at
52dd182f2978ddaee85f3df762fc1624724f474c changed two database files only.
Both sides use tournament_draw_input_authority.v14. ATP requires qualification_seed_rule.
The other v14 requires post-Draw repair lineage for a Q-WC field. Resolve wire
ownership before combining. Preserve existing ATP Saved reads, allocate a
distinct version for the repair with its owner and inventory any existing
repair snapshots. Test both valid and corrupted historical forms without
inferring provenance from the most recent default. No duplicated repair logic.

## ATP 2000 to 2026

Use the [private generator on top of #2422](https://github.com/Jasmetk0/squash-tour-beta/blob/d795ee5be58706c90031a3f2764b566725394e33/docs/coordination/packages/ATP_COVERAGE_PHASE_IV.md#phase-vii--private-first-season-review).
The independent nine-size compilation test in tests/api/test_gen2_dense_w52.py
places all nine nominal sizes on one invented calendar, with one dated phase
policy, six physical award tables, equal sections and direct admissions. It
also exercises a 16-seed M128 proposal. All section counts and choices there
are synthetic assumptions. No raw fields or roster from the map enter the test.

The first 69 candidates have 60 size comparisons in nine groups. Of those,
42 require individual follow-up. Eight more have unclear geometry and Finals
needs its own Race, admission and format review. No initial seed component
has been assigned just from size. Start with the 14 paired-count descriptions
within M32/Q32. The earlier 23 full-Q records are a different evidence filter.

1. Reconcile planned capacity, actual attendance, dates, W52 conversion and
   the initial publication. Keep source facts, inferred intervals and unknowns
   distinct. Do not infer initial BYEs from subsequent absences.
2. Bind admission, reserves, substitutions, seed layers, round points,
   mandatory results, expiry and Race to versioned components. Submit only
   exact private membership lists to Radim. Review exceptions individually.
3. Rehearse approved 2000 imports through Admin, then 2000 and 2001 together
   to S3 W1 under Master 31.41. Apply only matching approved versions to
   the later years, keeping exceptions and rights decisions independent.
   No historical acceptance, new source collection or redistribution here.

## Quality and verification

The opening review now indexes package entities once per read, preserves
their order and centralizes v1–v8 archival requirements. The [parent review](https://github.com/Jasmetk0/squash-tour-beta/pull/2458#pullrequestreview-6514244160)
covers many other files. Do not close the quality gate without a fresh review.

### Pinned Linux run, 27 December 2026

[One completed job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52092606535/job/161074686510)
used the [isolated recipe](https://github.com/Jasmetk0/squash-tour-beta/blob/a9ad59a20127c208abe3bbbfeeac564cb9413c57/.github/workflows/atp-vii-isolated.yml)
with ATP 029a92729f60b4f0f355005613f8e18407225e93, Python 3.12,
four logical CPUs, 15 GiB reported memory and 86 GB free on the filesystem.
These are host resources, not peak memory or disk consumption.

* ATP only. 14 focused contracts passed in 4.54 s. The compiled synthetic
  selection fingerprint was `cc87d25c9c7d88fe5779eec0bd3265b8ea35692d6cb01d53800b43d89a0079e9`.
  Run `run-ab2b437081f18d72cf65e1ae5903adb8` opened W3 after two repaired /
  concurrent events with 98 matches and 5,161 rallies. W8 had 157 matches.
  Three more fields played together at W9–10 with real sample and retained
  choice checks. W11 cold publication verified 310 distinct matches and
  16,279 rallies. No player had exceeded Best 15 yet. Replay from the original
  Saved root passed. The two W1 fields shared the slot, only M28 had repairs.
  No W11+ play claimed. No SQLite copy left the hosted runner.
* Disposable backend. Python source digest
  `2abdb42822afd165e88874370c6d15c058630259155b7f3c4d9149a993c81918`.
  The archived W52 v3 Full Archive creation, transfer and root audit passed.
  35 WC and stream checks passed (two stream checks also run on ATP alone).
  Historical checkpoint.v1 and logical-week.v2 forks and v3 cohort forks at
  W52 and W61 passed transfer and continuation. A separate ATP-only W9
  Saved Draw with Q31 was copied through Full Archive and played on the
  combined backend to W11. 58 matches, 3,049 rallies, root Replay, unchanged
  source SQLite. No historical season or entire v3 campaign tested.
* These runs predate the final Admin, quality and restartable driver changes.
  The original PR build at 0d3539b4 rejected a TypeScript conversion in the
  preview. The follow-up keeps the narrowed date fields and independently
  verifies sporting rules. No quality thresholds, test selectors or workflows
  are changed. See the Draft PR for final-head checks.

Next reproducible milestone is a private staged W15 copy. Verify the M56
Masters and the first M128 including nomination and reserve evidence, then
advance in bounded segments to W53 and W58. Keep those directories private.
