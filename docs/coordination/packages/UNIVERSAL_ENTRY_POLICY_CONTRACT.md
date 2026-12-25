# Universal Entry and Draw policy binding · 2026-12-17

Continuation of #2258 at `7072a80a691c647ba031ad59fed82f06fafe48c2`, pinned integration base `fa4cd02dc5227768f75b3d12d3501a40ded30a68`. Read AGENTS.md, Master at #2256 `a0f19c7eec16f34934017f5c7bae97e42838821e` (§§4.12, 15.1–15.15, 16.1, 31.41), assignments and #2243. All 27 ATP 2000–2026 seasons are mandatory in the first pre-alpha per Radim. FAX reference remains mandatory; FIFA/PSA separate. This is a package coordination / policy review, not new runtime, source collection, approved historical conversion or change to Codex's #2261. IP-02 BLOCKED for public source publication.

## 1. Concrete modern pilot: entry evidence, not just file existence

Reused the existing [127-row crosswalk](ATP_GEN2_RESEARCH_CROSSWALK.md) and its exact #1919 research source `c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8`. Read entry section 2 and coverage header of **all 127 existing research files** on that source revision. 127/127 present, one-to-one stable IDs, no new data collection or real dataset copied/published. This is a new bounded analysis of the already collected entry material, not repeat edition research.

| Entry gate in existing metadata | 2024 (66) | 2025 (61) | Total |
|---|---:|---:|---:|
| Explicit covered | 2 | 0 | 2 |
| Qualified covered | 64 | 60 | 124 |
| Explicit missing | 0 | 1 | 1 |
| Total | 66 | 61 | 127 |

For technology selection, the **one-snapshot versus split snapshot** issue is higher leverage than hand-authoring more edition entries. The Master uses one frozen Tournament Ranking Snapshot for Main, Q, reserves, seed and LL, even across changing public rankings. Existing research often labels separate Main and Q reference dates. The table below counts explicit text patterns in section 2 only, not verified historical snapshot provenance.

| Strict text screen | 2024 | 2025 | Total |
|---|---:|---:|---:|
| Ordinary ATP, distinct full Main/Q rank-date strings | 37 | 30 | **67** |
| of which exactly seven calendar days apart | 37 | 30 | 67 |
| of which local value contains a qualification/uncertainty marker | 9 | 1 | 10 |
| Ordinary ATP, same full date strings | 4 | 0 | 4 |
| Ordinary ATP, one or both strict individual labels missing | 19 | 12 | 31 |
| Ordinary ATP, both labels present but full dates missing/non-unique | 0 | 13 | 13 |
| Specialized queue: Slams / Finals / Next Gen (not classified ordinary) | 6 | 6 | 12 |
| Total | 66 | 61 | 127 |

Thus 67/115 ordinary ATP rows have separate date strings meeting this conservative parser. 57 have no *local screened* uncertainty word; **this does not certify their originals, unique effective rules, actual ranking, or rights**. Ten explicitly qualified in value text; additional qualifiers may occur elsewhere. 44 ordinary cases remain unclassified by this narrow screen, **not necessarily missing evidence**. Combined Main/Q labels, list publication dates, partial dates, English month names, prose and other aliases intentionally remain outside this lower-bound count. No date from a publication is substituted for a rank date. The four same-date string observations do not prove one authoritative sporting snapshot either. The six specialized per year contain four Slams plus ATP Finals and Next Gen respectively. No genuine ranking/entry lists or player identities have been added to this PR.

### Reproduction

[universal_entry_review.mjs](universal_entry_review.mjs) is a read-only aggregate reviewer; `parseCrosswalk`, `parseProfile`, `audit`, `summarize`, and `selfTest` are portable pure functions (no game implementation). Use only authorized local copies of the pinned documents:

```sh
node docs/coordination/packages/universal_entry_review.mjs \
  docs/coordination/packages/ATP_GEN2_RESEARCH_CROSSWALK.md \
  /path/to/authorized-pinned-research-checkout
```

Actual connector-side V8 computation on the existing sections/metadata reproduced the entire table and **10/10 synthetic parser guards** (different/same full dates, list-date exclusion, partial/invalid/nonunique date, combined label, uncertainty, specialized route, duplicate identity). No Node CLI run in failed executor; no Python or engine/runtime acceptance. Script reports aggregates only; no copying of source content into public repository or new output artifact. Output is an investigation queue, not production binding.

## 2. One shared policy family, explicit exceptions

| Versioned layer | Required content | Current supported rule / action |
|---|---|---|
| Entry selection | ordinary two-window, or exact named fixed participant/Race selection; explicit source applicability | Do not use capacity-only as selection authority. Finals separate from ordinary ranking. |
| Ranking reference | source evidence dates/reference kinds + proposed runtime snapshot policy; authentic Run/Branch/Edition scoped snapshot | Existing runtime uses **one** binding. Keep factual Main and Q references independently even if approved squash adaptation uses one. |
| Timing | Main and Q windows, relevant cutoff/commitment, draw/replacement boundaries, publication basis, prestart projection | Existing in-Run timing primitive. No Week 0, guessed times or future ranking; source civil dates stay separate. |
| Admission | explicit direct, Q, WC, other reserved seat types, proof of eligibility and order | Current ordinary field has Main/Q/WC/BYE geometry, not separate SE/LE/NG/A+ or protected admission buckets. Do not silently flatten them to ordinary direct. |
| Seeding/draw | existing canonical seed formula, source nominal seed facts, shape and placement; explicit approved adaptation where they differ | Existing formula and 128 limit are Master decision, not arbitrary editable policy. Previous format and knockout probe cover physical sections. |
| Replacement | pre-draw promotion, WC/RWC order+eligibility, post-draw phases, actual match status, LL pool and external reserve policy | Existing pure authorities have separate scope/invariants. Do not implement as one generic replace-player callback. |
| Provenance | exact template identity/revision, effective date/category/format, explicit adaptation and edition approval, Run snapshot | No default backfill when data or permission missing; no retroactive default update. |

For a template's proposed runtime binding, **separate historical facts from the effective squash rule**:

- preserve reference types (rank reference vs deadline vs list publication), original civil dates, source version and qualifier notes;
- resolve only one permitted exact published snapshot for the existing runtime, using authentic W52 clock / identity / immutable publication;
- if the source calls for separate selection snapshots, mark `HISTORICAL_ENTRY_SNAPSHOT_REVIEW` on the proposal. This does not block unrelated Draft/calendar operations;
- **recommend** a single shared, explicitly approved squash adaptation for the pre-alpha when appropriate, preserving both historical references. It reuses Master §15.1 and the existing owner; Radim must approve the adaptation and each concrete edition proposal. Alternative if exact separate ranking selections are required: explicit product decision followed by a reviewed new version of Entry authority, ranking source and replay contract. Do not implement it in this documentation PR;
- if Main/Q evidence and intended selection are unknown/conflicting, store Draft with scope-specific block (entry lock/field/draw), not a guessed date or zero seats. More recent rankings cannot silently replace a frozen earlier one. Explicit reopen follows Master and records the old authority.

Master §§15.2–15.6/15.15 retain canonical seed counts and placement for automatic classical Draw even where configurable defaults exist elsewhere; a profile that requests a different count is not automatically supported. Source tennis scoring/sets are not squash match format; keep the atomic squash Match Format override boundary (§16.1). Historical rules or exact source counts can remain recorded without executing an unsupported configuration.

### High-value individual review examples (references, not source data transfer)

| Existing source profile (all pinned #1919) | Concrete problem | Required resolution |
|---|---|---|
| [2024 Brisbane](https://github.com/Jasmetk0/squash-tour-beta/blob/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research/seasons/2024/profiles/brisbane.md) | distinct rank references, atypical qualification layout, civil year boundary and Q/Main overlap | Existing shape is not the whole problem: retain source observations, verify schedule/clock, explicitly review one-snapshot adaptation. |
| [2025 Montpellier](https://github.com/Jasmetk0/squash-tour-beta/blob/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research/seasons/2025/profiles/montpellier.md) | E explicitly missing; discrepancy between nominal reserved-seat allocation and actual WC count | No increase in capacity or assumption that missing reserve became WC. Resolve evidence/adaptation; not a valid complete draft for entries. |
| [2025 Dallas](https://github.com/Jasmetk0/squash-tour-beta/blob/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research/seasons/2025/profiles/dallas.md) | changed category, separate rank date labels, source qualifications | #1894 older W52 Q→Main runtime candidate gives valuable reference, but not a full native Gen II path or approved entry policy. |
| [2024 Australian Open](https://github.com/Jasmetk0/squash-tour-beta/blob/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research/seasons/2024/profiles/grand_slam_australian_open.md) | separate GS entry evidence, stated dates without all time-of-day detail; planned Q vs observed Q different | Use separate GS source and explicit W52 adaptation, not standard ATP category timeline. |
| [2025 ATP Finals](https://github.com/Jasmetk0/squash-tour-beta/blob/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research/seasons/2025/profiles/atp_finals.md) | special Race selection incl. conditional champions/alternate rules; exact snapshot not documented | Selection authority is not ordinary cut. Do not substitute top-eight by guessing the historical selection rule or timing. |
| [2025 Next Gen](https://github.com/Jasmetk0/squash-tour-beta/blob/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research/seasons/2025/profiles/next_gen_atp_finals.md) | age/selection/WC rules with conflicting dated rule revisions, explicit unranked | Independent eligibility/selection revision and explicit nonranked points; not ordinary Finals with different name. |

These are six pinned examples supporting a shared architectural decision, not an exhaustive catalogue. No raw entry lists, historical results or player data are copied.

## 3. What actually exists on pinned buuk

| Existing contract | What can be reused | Boundary / acceptance needed |
|---|---|---|
| `domain/tournaments/entry_field.py` | `TournamentEntryFieldResolver.build_initial`: initial direct cut from Main window only; rank remaining Main + Q together using one authority; preserves original application. `repair_pre_draw`: atomic batch withdrawal, ranks promotions, fills prior Q target, same app fingerprint; retries idempotent. | Inputs are caller-resolved, not an eligibility/Turn Pro, commitment, deadline or AI owner. Late entrant initially cannot displace direct Main merely by higher rank; after actual vacancy it can promote. Initial underfill / absence of actual vacancy has separate behavior: do not infer automatic future fill. |
| `domain/tournaments/ranking_snapshot_authority.py` | v2 authentic clock/scope structure binds a single calendar Official Ranking candidate for one Edition; v1 historical format preserved. | Candidate shape is not publication authorization. No second simultaneous rank reference interface. Non-ranked applicants use decision slot + stable token, not fabricated ranking. |
| `domain/tournaments/edition_entry_timing.py` | `resolve_entry_timing` Main close → Q open/close, final commitment, publication label and completed-data week distinguished, Run clock W. | v1 positions inside Run, no prestart history synthesis. Pure function's override validation is before play; caller must also prove publication is available at the dependent operation. Future-to-cut override is not authorized by successful shape validation. |
| `domain/tournaments/wild_card_authority.py` | WC slot resolution, ranked-direct release, deterministic RWC order, explicit unavailable list, v2 chronology/v3 audit. | No generic ATP special reservation admission; eligibility and unavailable facts external. WC capacity does not nominate a player. Unresolved slots require actual policy. |
| `domain/tournaments/lucky_loser_authority.py` | Completed Q terminal evidence, LL ordered by round then ordinary ranking, fill next placeholder and skip unavailable/already assigned. | Bracket Q only. Match-evidence class has no retirement/W/O/DQ status field and order builder ranks supplied losses; **do not claim it establishes Master LL sporting eligibility by itself**. Caller must enforce accepted status, availability and authentic lineage. Exhaustion explicitly needs external fallback; group-Q tie policy separate. |
| `draw_input_authority.py` / `draw_authority.py` | Source-bound pre-Q promotion, LL vacancy/fill, WC repair and canonical draw shapes already exist. | Need authenticated actual process cutoffs, accepted commands, same-slot atomicity, protected physical slots, no post-first-match replacement. Existing draw fixture does not test all lifecycle behavior. |
| `entry_field.py::build_from_finals_participant_selection` / effective participant state | Materialize frozen Finals order, not invented ordinary applications. | Fixed participant capacity rejects reserved WC/Q/BYE in generic capacity type. Existing selection owner must be adapted/reviewed independently for ATP Finals and Next Gen, membership/age, ranking champions, alternate behavior. |

All source paths under `src/beta_engine/`; test anchor `tests/domain/test_tournament_entry_field.py` has explicit late high-ranked Q application → promotion only following withdrawal, two-window cut, NR order, deterministic batch and retries, invalid scope/evidence cases. Source inspection, no fresh runtime execution.

### Existing prestart and cross-week evidence — don't duplicate or silently import

- [#2083](https://github.com/Jasmetk0/squash-tour-beta/pull/2083) and [#2085](https://github.com/Jasmetk0/squash-tour-beta/pull/2085) are still open. PR author reports 73 and 44 focused local passes respectively, not retested here. #2083 introduces separately recorded prestart public announcement/ranking; #2085 authentic dated Turn Pro, original Main application retained for Q and rejects late Turn Pro bypass. Important for early-season starts. Neither PR is merged; the seven sampled source/test paths differ from or are absent on the pinned base:
  - `src/beta_engine/domain/tournaments/edition_entry_timing.py`: candidate `bd1f0838669c`; buuk `39f823f71f22` (different).
  - `src/beta_engine/domain/tournaments/prestart_entry.py`: candidate `4aeb9b97acd1`; buuk not found at that path.
  - `src/beta_engine/application/prestart_entry_timing.py`: candidate `16ad1b1ff30e`; buuk not found at that path.
  - `src/beta_engine/application/run_edition_entry_timing.py`: candidate `f845c3f32430`; buuk `2b1696f2126d` (different).
  - `src/beta_engine/application/prestart_draw.py`: candidate `93ee0cf8aea1`; buuk not found at that path.
  - `src/beta_engine/domain/players/prestart_turn_pro.py`: candidate `b49295a9946d`; buuk not found at that path.
  - `tests/api/test_prestart_draw_adoption.py`: candidate `b5f2c9189a9e`; buuk not found at that path.
- [#2111 FAX 008](https://github.com/Jasmetk0/squash-tour-beta/pull/2111) remains separate. Actual [job log 150651331212](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48980297043/job/150651331212) retrieved this turn, 22 passed (248.38s); [combined diagnostic job 150653242369](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48980891443/job/150653242369) 153 passed (179.50s) + 2 passed (315.83s). PR describes preserving original Main entries and real read-only live Q preview across restart, no duplicate applications. These are historical diagnostic copies, **not current Gen II native ATP**.
- [#1894](https://github.com/Jasmetk0/squash-tour-beta/pull/1894) author report includes 70 focused tests + older actual Dallas W05/W06/W07 HTTP/SQLite play. Its own description identifies Q-week entry and unresolved same-slot commitment conflict, distinct from Master entry process. #2079 same-week W52 adoption and multi-week rejection remain separate open dependencies.
- For the old native Draw tests and all 80 FAX edition geometry evidence, see [prior exact job/unchanged blobs](UNIVERSAL_KNOCKOUT_DOMAIN_PROBE.md). Nothing in this step changes their contracts. #2261 owns Gen II consolidation; do not merge or cherry-pick entry candidates without lead review of ancestry and live runtime.

## 4. Integration-ready acceptance queue

| Key | Dependency owner / gates | Required minimal test evidence |
|---|---|---|
| E1 ordinary Main/Q | existing entry resolver + ranking/timing owner | two windows, one published ranking, late high-rank no initial displacement, previous Main retained in Q, one identity, NR stable, batched pre-draw withdrawal permutation + repeat, no stale/future snapshot. |
| E2 initial prestart | lead reviews #2083/#2085/#2111 dependencies against native Gen II | W52 opening events with authentic prestart input, public announcement, no future ranking, Turn Pro at *original* application/WC, true Save/reopen, no synthetic production past. |
| E3 reserved seats | source evidence + Radim's exact adaptation; engine owner only if missing capability | capacity conserved; distinct source SE/LE/NG etc classification; unknowns Draft; WC/RWC order and provenance; unavailable candidate skipped; no unreviewed demotion to direct. |
| E4 repairs | existing draw/LL/WC owners | pre-Q vs post-Q, actual qualifying loss status (RET/W/O/DQ excluded under Master unless approved different policy), physical slot fixed, no seed inheritance, exhaustion fallback, cutoff first actual match, simultaneous changes atomic. |
| E5 special selection | distinct Race/fixed selection policy (Finals, Next Gen); GS source separate | real effective selection/publication evidence, explicit age restrictions, alternate rule, no fake ranking points, no standard Q or ordinary cut where route doesn't apply. |
| E6 historical 2000–26 | #2028 2000–02, #2027 2003–12, #2030 2015–20/2026 partial; 2013–14 and 2021–25 season-policy consolidation gaps; approved real source only | classify exact supported shared rules and effective dates by existing evidence, preserve 2007 RR/MDE and other unique structures, cancellations and exceptional selection; no inferred propagation from modern periods. All individual proposals still require approval. |
| E7 native play | lead/Codex ownership, rights independent | actual Gen II direct creation, 2024/25 approved normal, early/prestart, cross-week, Finale and Next Gen representative paths, Save/restart/replay; then full seasons, 27-year target. |

Ordering: agree one-snapshot adaptation boundary with Radim (do not settle as a new decision here); resolve aggregate 2024/25 queue and special admission gaps from existing approved sources; run current pure domain probes when executor available and add narrow lifecycle tests only in proper runtime owner branch; merge only Radim. Shared policy grouping saves implementation effort even when each exact edition still needs review. FAX is the closest regression consumer; FIFA/PSA keep independently authorized entry/eligibility and geography/competition policies and are not given ATP deadlines or reservation rules by default.

No production data, source shard, saved career, engine, CI, Master or other work branch changed. **No merge.**
