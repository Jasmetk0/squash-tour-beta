# Universal knockout template · direct domain probe (17 December 2026)

**Prepared executable Python fixture; pending its first Python run.** Continued from [universal sport format projection](UNIVERSAL_SPORT_FORMAT_PROJECTION_CONTRACT.md) (#2258 head `341b8f8c42632b3e7f42b6b748fbbecba5160845`). Inspected buuk `fa4cd02dc5227768f75b3d12d3501a40ded30a68`; Master v90 / assignments in #2256 and owner scope/deferred configuration in #2243. The executor failed to start, so Python/Pydantic, actual Draw output and schedule execution were **not** run this turn. Do not mark this fixture passed. The new [universal_knockout_probe.py](universal_knockout_probe.py) is a standalone documentation-side probe, not a production module, test-suite change, new public data package or new CI job.

## 1. Reuse an existing implementation, not a new Draw algorithm

The original 53 reference checks exercise arithmetic and the shape contract. This step targets a much more useful next boundary: call the existing actual Python authority builders. In particular **padded Qualification already exists**. It was introduced for FAX, not something ATP needs to invent again.

- [#1745](https://github.com/Jasmetk0/squash-tour-beta/pull/1745) implements Draw Input v12 / `padded_qualification_sections.v3`. Q admission size is not the physical bracket size. The source size must split evenly into sections of at least two; the next power of two is used for physical capacity while preserving the original real admission cut. The initial storage adapter already chooses v12 if required, otherwise v3 with WC or v2 without WC. Do not change historic algorithm selection or use an old schema to bypass validation.
- For example, the synthetic input Q24/4 has 6 real players per section, 8 physical slots, 2 BYEs per section. Q24/6 has 4 real players per section, 4 slots and no Q BYEs. A template with just “Q24” is insufficient.
- Zero Q is already supported by the generic canonical Draw path (not the ATP-sourced knockout profile nor the FAX/ATP source geometry helper, which requires positive Q spots). Arbitrary **unequal configured admission sections** are still not supported by this initial Draw Input path. The current equal-section contract may distribute actual underfilled fields across sections; that is not permission to reinterpret unequal historical nominal source sections.
- Master §15.2/15.6 seeds are enforced by `canonical_classic_seed_count`, `canonical_qualification_seed_count`, `TournamentDrawInputAuthorityBuilder` and the Draw builder. For Main: min(known Main participants, max(1, physical capacity // 4)); for Q: min(actual Q players, Q spots * max(1, physical section capacity // 4)). **Source seed count is a separate fact**, not an unrestricted input that can bypass the squash rule. If a reviewed historical proposal requires other seed policies, preserve the original source count and return explicit `SEED_POLICY_REVIEW` for the owner/technical lead. Do not silently substitute Master count or use previous historical schemas just to pass. The owner has not granted a blanket automatic rule for this conflict.
- Existing Admin-selected WC and Entry resolution involve their own authorities. Counting a WC seat is not the same as nominating an eligible actual player. The probe passes explicit synthetic nominations and verifies unresolved WC authority is rejected when run; it does not invent an automatic WC policy.

### Prior real test evidence (retrieved, not rerun)

The authoritative [historical job 42281103407 / 128109958418](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/42281103407/job/128109958418) was fetched directly. It actually checked out the merge test commit `17d81d5` (PR head `a17080140e3531d0a3756ab36fe7e584c9b0cb07`, base `1800697b978a33f6895d2e6a3fa3e77bfb066954`), and recorded **24 passed in 0.29 s + 156 passed in 56.69 s**. The second group specifically includes all 80 FAX edition player draws, exact retry/SQLite and Saved component restore, HTTP commit/generate, forged source/slots/Q links, v12 downgrade rejection, missing WC / Q admission overflow rejection and earlier Gold byte preservation. The PR workflow run was SUCCESS. No new sim or workflow dispatch.

The following five relevant blobs are identical between that earlier PR head and today's pinned buuk:

| Path | Identical blob SHA |
|---|---|
| `tests/infrastructure/test_fax_reference_player_draw.py` | `6da39462199c69acf5f640faa2a001c23433c4c7` |
| `src/beta_engine/domain/tournaments/draw_input_authority.py` | `2dadfc4cb83c610494ef5621359285381e142fa5` |
| `src/beta_engine/domain/tournaments/draw_authority.py` | `438f9ab8380baa8a64ed18d6d28c76dbfd24d6dd` |
| `src/beta_engine/domain/tournaments/entry_field.py` | `2a963f90f6f410f80e09eef5099c1a3b42c83045` |
| `src/beta_engine/infrastructure/db/tournament_draw_input_authority.py` | `e6e89beafba7aeb054da57b1dd040fa3f0155e63` |

This is strong evidence that the underlying contracts are reusable, not a claim that the entire old environment/dependency graph or current Python suite was re-executed. The old FAX tests do not demonstrate native Gen II ATP gameplay. Do not extend them to unapproved ATP profiles or W52 Gen II persistence.

## 2. Concrete Python probe

`SyntheticKnockout` is a frozen test-only shape (ID/revision + exact Main, direct, Q, WC, other reserved counts + seed counts). `require_template` blocks missing or inconsistent inputs, calls the real domain capacity/seed APIs and picks the explicit schema. It produces only a proposal for a fully resolved **initial** ordinary knockout; no historical calendar conversion, approval, prize or point policy. This is not a second production tournament engine.

The isolated in-memory chain:

1. Validate shape and exact seat conservation; defer missing inputs. Compare source seed rule to the existing Master seed calculator. Preserve other reserved-seat blocker.
2. Create an actual **W52 calendar-scoped ranking candidate** via `calculate_calendar_official_ranking` using explicitly synthetic players and prior award inputs. Use `TournamentRankingSnapshotAuthority.v2` and the actual `RunWeekPosition`. This is a ranking candidate calculated from fixture facts, not published ranking or replay of real matches.
3. Call `TournamentEntryFieldResolver.build_initial`; include two eligible waiting-list players to demonstrate padding does not admit them beyond the real Q cut. Supply explicitly nominated synthetic WC players (not among ordinary applications); build `TournamentWildCardAuthority` if needed.
4. Commit inputs using the real `TournamentDrawInputAuthorityBuilder`, verify the deterministic canonical `TournamentDrawAuthorityBuilder`, and use `project_canonical_draw_nodes` to validate Q feeders and remove BYE auto-advances from the planned executable universe.
5. For positive Q shapes independently call the existing source geometry helper. Compare capacities and count arithmetic. For no Q, use only generic canonical path. Plan Q on synthetic W4 and Main on W5, with every **physical** round explicitly scheduled via `KnockoutRunSchedule` and `plan_knockout_run_matches`. Verify Q and Main planned match IDs match canonical nodes, no BYEs appear as executable matches, and the function itself still reports `sporting_execution_ready: false`.

The synthetic ranking candidate's W3 and the schedule's W4/W5 deliberately exercise pure clock-aware objects only. No `CalendarEditionAuthority` adoption, authentic saved source windows, actual eligibility lifecycle, global slot scheduling, cross-week runtime or awarded result is asserted. Template geometry can be versioned separately from the approved admission/point/schedule product policies, which remain their own objects.

### Expected test matrix (not executed in Python)

| Fixture | Schema | Main physical | Q physical per section | Planned matches | BYE nodes | Main/Q seeds |
|---|---|---:|---:|---:|---:|---:|
| `28-q16` | v3 | 32 | 4 | 39 | 4 | 8/4 |
| `32-q16` | v3 | 32 | 4 | 43 | 0 | 8/4 |
| `32-q24-six` | v3 | 32 | 4 | 49 | 0 | 8/6 |
| `32-q24-padded` | v12 | 32 | 8 | 51 | 8 | 8/8 |
| `32-q12-padded` | v12 | 32 | 4 | 39 | 4 | 8/4 |
| `48-q16` | v3 | 64 | 4 | 59 | 16 | 16/4 |
| `56-q28` | v3 | 64 | 4 | 76 | 8 | 16/7 |
| `96-q32` | v3 | 128 | 2 | 111 | 32 | 32/16 |
| `96-q48` | v3 | 128 | 4 | 131 | 32 | 32/12 |
| `128-q128` | v3 | 128 | 8 | 239 | 0 | 32/32 |
| `32-no-q` | v2 | 32 | 0 | 31 | 0 | 8/0 |

Eleven positive cases, eleven negative cases (11 expected reject checks including incomplete Q/seed Draft, overbook, unresolved actual WC authority, reserved places, non-even Q, source seed mismatch, invalid source ID, invalid Q and old-schema downgrade). Each positive also tests repeat generation, exact membership, Q winner placeholders and W52 schedule plan. Real Q field and protected seed rule must not be changed by padding. These are sample shapes, not a catalogue of proven historical facts. The previous 13,489 arithmetic checks are not authority-level acceptance; e.g. valid arithmetic does not necessarily mean chosen seeding, actual entry state or schedule is executable.

Static checks performed this turn:
- Source inspection found **24/24** imported production symbols at their exact pinned module paths (source presence, not Python import execution).
- A separate small JS computation compared expected capacities, seats, seeds, BYE and executable counts for all **11/11** table vectors; no discrepancies. This is arithmetic cross-check, not execution of Python or proof of actual RNG placement.
- Previous job logs / five unchanged blobs verified as above. No new source research, placeholder production values, runtime commands, source-profile edits, test-suite or CI changes.

### Running the probe

Review the code and run it in an isolated checkout of this PR at its pinned core base with existing project dependencies installed. Execute from repository root:

```sh
python -m docs.coordination.packages.universal_knockout_probe
```

Leave assertions enabled (no `-O`). It prints structured JSON only on successful completion, with `positive: 11`, `negative: 11`, shapes and explicit not-ready state. A Python error or different counts are a failed/pending gate, not evidence to relax assertions. The file is intentionally under documentation, **not an automatically collected production test**, because this assignment forbids expanding CI and changing core. Once locally verified, responsibly transfer/trim the essential vectors into existing narrowly scoped Python contracts via a separate approved implementation PR. Do not use documents-only green CI to claim Python run.

### Integration decision

Start with ordinary 28/32 entrant ATP 250/500 adapted to squash. Verify exact source seed/entry/points policy and reserved quotas before proposals. Then use shared padding for relevant sourced Q sizes, and the larger 48/56/96/128 shapes for Masters and Slams where actual approved source facts match. Real cross-week native ranked adoption remains blocked until its own tech proof; do not sidestep it in this fixture. Group/hybrid, multi-stage exceptions, prize/ranking policies and source proposals remain independently scoped. Current 2024/25 research crosswalk and 23 existing profiles are unchanged, as are Radim's exact per-edition approvals, IP-02, FAX mandatory 25-season gate, FIFA/PSA readiness and Codex Phase10b. 
