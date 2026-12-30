# W52 candidate for new careers · [A #2482](https://github.com/Jasmetk0/squash-tour-beta/issues/2482)

**HOLD · 30 December 2026.** The two selectable careers simulate fictional
squash. Neither supplies historical match credit. The release decision belongs
to Radim through [#2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476).

## Player-visible change

In Managed Admin, review the new **ATP Earth · W52 · 2 synthetic seasons
(chronological)** option. It has 592 generated players, eight large fields
and two smaller tournaments. The last qualifier has 192 places. A new
career can archive completed tournaments in calendar order even when their
IDs sort differently. Season 3 starts with no further scheduled events.

Existing careers retain their original ordering, Saved ancestry and RNG.
There is no migration or change to the default. The catalogue exposes the
option only when the server advertises its exact key and the dedicated
profile endpoint returns the matching fingerprint and reviewed calendar.

| Managed key | Frozen source fingerprint |
|---|---|
| `synthetic-w52-atp-two-seasons-v1` | `6daba78f03543e241799c58c0058cf25df75461c30cabf286620c6213f667b77` |
| `synthetic-w52-atp-two-seasons-chronological-v1` | `06338953e9ffcf1b40f263d6e1973e108953a22560e4224fcc9edf2e031696d4` |

Both use the same reviewed inputs. Only the second opts into the existing
`synthetic_ordinary_chronological_package.v1` schedule policy. The document
still lists canonical entities in ID order. A renamed Full transfer can
recover its original controls from a verified opening. Compact cannot
supply the required ancestor, including before the first Schedule.

## Evidence by tree

Start from `buuk@a67574fa6f28b89820ff3126b68d9f07d05cae7f`. The A branch
inherits `10987411974dc0b422fca9121fe33f39830ceb61` and its 60 commits.
Review the A delta separately. The inherited work includes S and a WC
change that the isolated R test explicitly omitted. Do not combine whole
branches by treating the individual results below as a joint acceptance.

| Scope | Pinned result |
|---|---|
| Original two seasons · 47adf79ce | [CP-004](https://github.com/Jasmetk0/squash-tour-beta/issues/2482#issuecomment-8219666904) reached S3 W1 with 1,986 matches. The unchanged original-root Replay exceeded 1,200 s. |
| Chronological Managed HTTP · f813a04b9 | [CP-007](https://github.com/Jasmetk0/squash-tour-beta/issues/2482#issuecomment-8220929781) confirmed all ten results, 1,986 matches and 107,862 rallies. Eight cold reads, 275-step Replay from creation, Fork at S2 W6, Restore to S1 W11. The source stayed at S3 W1. |
| Matched sport-rng.v3 · ed0d26569 | [CP-008](https://github.com/Jasmetk0/squash-tour-beta/issues/2482#issuecomment-8221300448) through the start of W26. Same 487 matches in order, 25,730 rallies, timeline, stamina, 26 sets of ranking rows and lifecycle. Active events fell from 43 to 1. Three tournament results closed instead of zero. |
| Reverse pair · 2462145bd | [CP-013](https://github.com/Jasmetk0/squash-tour-beta/issues/2482#issuecomment-8222477993) repeated the comparison in reverse order. Added full sporting rosters for 25 slots, state changes, health, policies and the dated slot link for each player. Both audits passed. Peak process-tree PSS was 1.42 GB for chronological and 2.39 GB for ID order. SQLite was 532,480 bytes larger for chronological. |
| 1,620 editions · ed0d26569 | [CP-009](https://github.com/Jasmetk0/squash-tour-beta/issues/2482#issuecomment-8221409354) first pair and W9 recovery. [CP-010](https://github.com/Jasmetk0/squash-tour-beta/issues/2482#issuecomment-8221835872) first season, 60 historical entries in pages of 50 and 10, 660 matches, three expected 409 responses and 1,560 future editions without a draw or binding. Original Replay passed in 850.97 s within 1,200 s. |
| Isolated volume test on buuk · fa039c2d91957f7e7c191cb7fae422db7f902f08 | [CP-014](https://github.com/Jasmetk0/squash-tour-beta/issues/2482#issuecomment-8223087366) changed one test file. All five tests passed, including 8,100 disjoint round positions, two award versions, cold reads at W1, W10 and W14, season completion and the original Replay in 822.407 s. |
| Managed activation · 321fcf1c3 | [CP-011](https://github.com/Jasmetk0/squash-tour-beta/issues/2482#issuecomment-8221937997) reproduced delayed SQLite closure in six of eight injected failures. After the fix all eight and five existing Managed checks passed. Includes cancellation raised during verification, immediate connection checks, the actual replacement guard, retry and shutdown. |
| Transfer and UI · 321fcf1c3 | [CP-012](https://github.com/Jasmetk0/squash-tour-beta/issues/2482#issuecomment-8222010773) both options and independent copies in Chromium. Scheduled, saved and advanced to W2, reopened, then transferred the chronological copy with a two-step audit. Three original-server import checks passed against clean buuk. |
| v13 · isolated tree c1e54034930013442f3f99e2bde2fc44a7ac7942 | [CP-005](https://github.com/Jasmetk0/squash-tour-beta/issues/2482#issuecomment-8219765028) S base plus v13 and 4cb22753f. Two Q wild cards, actual Main WC withdrawal after Q, second reserve, Save, restart, Replay, Full validation and transfer, 11 matches and 12 results. Withdrawing the Q2 winner while still a placeholder returns 409. Combined Q2 and WC repair has preview coverage only. |
| Draw and award checks · 2462145bd | [CP-015](https://github.com/Jasmetk0/squash-tour-beta/issues/2482#issuecomment-8223360077) 43 passed. Two short Q fields published 112 matches. The concurrent scenario published 98 matches after two seat repairs. Late BYE accounting is covered at the domain boundary. Three larger concurrent variants were outside this selection. |
| Finals · isolated tree 8a19b848bb6584d77bd7c003757ce71294ea9898 | [CP-006](https://github.com/Jasmetk0/squash-tour-beta/issues/2482#issuecomment-8220319870) S base plus src/tests from 8bc46798c and e2ea30637 only. No direct award after withdrawal, Q points retained, LL counted once. A replacement occupies the future slot. Concurrent Finals and two ordinary draws played 15 + 11 + 11 matches. H owns the Managed history integration. |

The full two-season scenarios use different entry points. Use the paired
sport-rng.v3 run to compare sport. RNG1 can depend on package identity.
Each arm must retain its own unmodified Saved root and serialized results
through Replay. For cross-arm comparisons, log links resolve to the exact
target event or transition. The two owners' roots are expected to differ.
The runner also issues fresh revision IDs on each invocation. Repeating
the same profile in a new directory does not reproduce those IDs.
Using the `2462145bd` inspector on all four stopped databases gave the
same `sport` JSON and SHA-256
`8d02cd4b435b9aecc3cbe2a571723aa70b0a7f2b6a0a923a6ff4e0b5a19b3d6a`
with sorted keys and compact separators. Raw result digests remained
specific to each career.

### Integration boundaries

* The backend recipe and exact profile pairing start at `35b18465d`.
  The UI uses `a0fb523b3`, `29ce94b26` and `540de3080` together.
  The new import binding reaches the client through the inherited ATP
  adapter. H owns the [three shared UI files](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8219015337).
* Keep `6d5f4bd65` separate during review of C's adjacent activation work.
  It holds an opening child's lifetime locally through all verification
  and hands it to the application only on success. C owns memory retained
  after normal career switching. P owns the replacement mechanism.
* Extract V alone with `git diff --binary a67574fa6 ed0d26569 -- tests/api/test_gen2_ordinary_template_volume.py`.
  Preserve the seven original startup limits. C's F and M ancestors must
  only enter the integration tree once.
* The offline proposal tool is `f388d98c5` plus `24c2b2276` on the ATP
  base. Its historical input remains private and blocked.

### Reproduce the long cases

Use the repository's locked Linux Python environment and an isolated
checkout at the stated commit for each result. The performance settings
are process-local. Full historical GETs are required by the original tests.
Run the commands separately on an idle machine.

```bash
export PYTHONPATH=src:. PYTHONHASHSEED=0 SQUASH_COMPILED_CANONICAL=off
python -I tools/build_gen2_canonical.py
python -I tools/build_gen2_canonical.py --check
export SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_HISTORY_ON_DEMAND=0
python -m pytest -o addopts= -q -s -ra tests/api/test_gen2_ordinary_template_large_campaign.py -k eight
python -m pytest -o addopts= -q -s -ra --tb=short tests/api/test_gen2_chronological_seasons.py
python -m pytest -o addopts= -q -s -ra --tb=short tests/api/test_gen2_w52_sport_order.py
f=tests/api/test_gen2_ordinary_template_volume.py
python -m pytest -o addopts= -q -s -ra --tb=short "$f"::test_full_volume_native_career_plays_the_first_pair_of_template_editions
python -m pytest -o addopts= -q -s -ra --tb=short "$f"::test_full_volume_native_calendar_completes_the_first_w52_season "$f"::test_full_volume_native_calendar_replays_the_first_w52_season
```

These observations cover Linux with a four-CPU quota and 16 GiB. Sampling
process trees every two seconds can miss short peaks and I/O. Windows
with 8 GiB and an SSD requires a separate run. No whole-suite result is claimed.

## Historical and product decisions

The [private proposal tool](ATP_EARTH_REVIEW_PROPOSAL.md) verifies the exact
input, versioned templates, scoped rosters, exceptions and review references.
A reference match supplies no approval. Keep the private artifacts outside
Git and apply the [rights gate](../../TENNIS_DATA_RIGHTS_RELEASE_GATE.md)
before any further collection or distribution.

| Historical milestone | Inventoried here | Complete approved bindings | Imported and played in A |
|---|---:|---:|---:|
| 2000 | 64 ordinary + 1 Finals + 4 Slams | 0 of 69 | 0 |
| 2001 | 64 ordinary + 1 Finals + 4 Slams | 0 of 69 | 0 |
| 2002–26 | Outside this pair | Unverified | 0 |

All 138 are BLOCKED. The [dated evidence and decisions](ATP_EARTH_W52_2000_2001.md#decisions-for-radim)
separate nominal geometry from missing sporting inputs. For Radim:

* **Entry, seeds and calendar.** Keep the affected cohorts blocked pending
  dated Q intervals, opening rankings and seed references, or approve
  an explicit versioned squash adaptation with its own deadlines and
  seed layers. Review the 2001 grass exception and the one-day overlap
  individually. Recommend resolving the shared geometry first and
  retaining the block on dates and seed rules until these are documented.
* **Rankings and Finals.** Require the dated historical tables and eligibility
  rules, or approve a separate squash policy specifying counting, opening
  publication, qualification and champion eligibility. Recommend the
  historical evidence route for any historical acceptance claim.
* **Execution.** After explicit approval, verify the exact two-season roster,
  all eight Slams, both Finals, publication and expiry, restart, Replay
  and S3 W1 using the [acceptance procedure](ATP_EARTH_W52_2000_2001.md#actual-acceptance-when-the-blockers-are-resolved).
  Reconcile the remaining inventory and version changes before extending
  that procedure through 2026. Track sporting, technical and rights
  decisions independently.
