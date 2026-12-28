# ATP Earth complete package work — checkpoint 1 (2026-12-28) — HOLD

Product owner Radim; current shared Gen II integration baseline
`0320f71255990451645d081be006a4d7ee0c7156`; actual `buuk`
`c0adda32e6f395b9d2a374657316fba438ca16db`. This is independent metadata
work based on the private-review tooling revision
`d795ee5be58706c90031a3f2764b566725394e33` from #2422, not a new joint
engine candidate. Do not merge this whole historical branch onto the latest
shared candidate. Review only the new slice against its parent.

## Authority and inventory

Master v90 §§4.12, 31.41 and the newer owner decisions (22 Dec) require
ATP Earth (squash matches), ATP Tour plus all four Slams, full 2000–2026
coverage; two actual adjacent W52 seasons with eight Slams, restart after
first transition and S3 W1 are the first acceptance milestone, not the
whole 27-season scope. Scope includes Finals and Next Gen where applicable;
excludes Challenger, ITF lower tour, doubles, Olympics and team events.
Approval is an exact immutable template version + exact edition membership,
with individually reviewed exceptions and changes. No approval inferred
from prior geometry tests. Source rights and external release are separate.

Read-only connector audit of checked-in dates, season membership and sporting
profiles at the shared SHA (not Python execution):

| Measure | Count |
|---|---:|
| Years 2000–2026 | 27 |
| Dated ATP Tour incl. Finals and Next Gen | 1636 |
| Known not-held ATP memberships | 24 |
| Date rows in 2026, provisional | 56 |
| Canonical ATP sporting profiles (2024/2025 only) | 23 |
| ATP dated rows lacking these source profiles | 1613 |
| Knockout/group profiles | 19 / 4 |

By category: International 394; International Gold 83; Masters Series 81;
ATP250 670; ATP500 218; Masters1000 154; Finals 27; Next Gen 9.
The canonical config at this SHA has no separate Grand Slam reference
package. The pinned **research** roster in #2422 is separate:
1,743 candidate keys (1,636 ATP and 107 Slams), 25 exclusions including
2020 Wimbledon; 1,742 reported research profiles. These counts do not
establish an exhaustive corrected historical roster (31 additional
cancellation observations on separate research branches remain unreconciled),
approval, rights or playability. The 2026 source is provisional. No new
historical source extraction or generated per-edition output is included.

Existing synthetic seed-geometry evidence matches 202/1,743 research keys
(11.59%); **zero historical-runtime or owner-approval credit from that
comparison**. Do not add overlapping diagnostic subsets or transfer a
synthetic template solely because its nominal M/Q size matches.

## Unresolved boundaries

The private research chronology has rule shards for 19 years, partial
evidence for 2026 and seven gaps (2013, 2014, 2021–2025); it has 25 open
rule observations and 18 open admission-boundary questions. Review 2000
ranking/Race changes, mid-2001 Slam seeding, 2007 round-robin/hybrid,
2009 category/points reforms, 2015–2019 entry/LL/Finals changes, 2020/21
exceptional ranking/calendar treatment, and modern special-entry/Finals
variants. No effective dates or missing values inferred. The calendar
source audit finds three 3-ISO-week events, one W53 case and source windows
outside their source-year label; explicit W52 slot mappings are separate.

Coordinator requests (no implementation of shared mechanisms here):
- A supported historical-package compiler/intake contract; the native
  ordinary compiler is intentionally synthetic-only, not a shortcut for
  importing historical data. Keep validated package snapshots immutable.
- Resolve ranked/unranked/Main-only and mixed Finals paths and unsupported
  entry timing from exact approved examples. Avoid generic exemptions.
- Allow a source civil-year transition within one Run season (existing
  contract); a real Q/Main split across Run seasons is still a blocker
  requiring explicit sporting ownership, continuity and replay contract.
- Ranking extensions must model verified counting/mandatory/bonus/freeze/
  Race semantics as historical versions, not silently equate them to Best N.
- Preserve ATP v14 and separate q_wc_repair.v1; no duplicate changes to
  replacement, shared Admin, ranking, Saved or replay code.

## Previously implemented and reusable

GitHub compare verified #2474 (132d7935), #2467 (5b7fb4d8), #2458
(64f58bd3) are reachable ancestors of the shared candidate. No cherry-pick
or separate integration. #2422 (b5b94071) and the later d795 metadata-only
candidate are NOT ancestors; keep this independent planner tooling.
Prior results only: #2458 1,986 synthetic matches through S3 W1; #2467
611 synthetic matches through S3 W1; Phase VII hosted diagnostic reached W47
with 2,706 matches and 150,343 rallies in 38 editions (Replay only W15);
no W53/W58 or retained SQLite. Refer to #2476 and Phase VII/VI docs;
none of those is final-head or historical season acceptance. Shared
candidate remains HOLD with no final-head CI or executor verification.

## This slice — evidence integrity

See `SPORT_TEMPLATE_REVIEW_PACKETS_V1.md`. A concrete defect in the
opening-season planner was reproduced: replacement of the evidence hash,
replacement/removal of the reason code on a *still-blocked* row passed due
to validation of only roster and not-held count. It now fails closed;
reason ordering remains immaterial, and explicit full reviewed candidate
bindings remain possible.

The new offline `verify-artifacts` CLI authenticates no decisions. It checks
actual SHA-256 bytes of all declared template/component/binding/evidence/
exception references from a caller-owned local content-addressed store,
deduplicates physical reads and fails closed on missing/mismatched bytes.
No production files or data packages edited. Private sources are not published.

Validation: 189/189 portable checks on parent; 199/199 after modification;
three SHA-256 standard vectors validated in V8. Node CLI filesystem behavior,
pytest, browser, simulation, quality checks and benchmarks not executed due
to executor provisioning failure. No new CI request.

## Next work in order

1. Reconcile the first 69 keys for 2000 using the exact pinned local inputs
   and existing `--profiles-2000` output. 64 ordinary, 4 Slams, 1 Finals;
   60 size comparisons in nine groups, 42 follow-ups, 8 unclear plus Finals.
   First 14 M32/Q32 paired-count descriptions are the first review route,
   not template assignments. Keep nominal places, actual attendance, seeds,
   Q sections, direct/WC/LL quotas and exceptions separately.
2. Materialize seven immutable component artifacts (format, entry, ranking,
   award, calendar, compiler, seeding), independent evidence, exact W52
   binding and reviewed exceptions for each candidate using only permitted
   inputs; verify bytes and exact packet membership; owner review required.
   No historical source collection from restricted/unknown sources.
3. Review all four Slams and Finals separately. 2001 early/late Slam seeding
   comparison is evidence for two distinct review routes, not a default.
4. Only after package and coordinator contract gaps are resolved: select
   compatible ATP+Slam package versions via actual Admin, explicit Save,
   W52 full play, transition into S2, close/reopen, continue to S3 W1;
   verify each declared edition and especially all eight Slams, every
   actual squash match, rally evidence, ranking and history, Restore/Fork/
   Replay and source immutability. Extend to 2002–2026 in bounded cohorts.
5. Keep separate rights, sporting approval, import, runtime and release
   gates. External release of uncleared historical content remains blocked.

Reproduce shorter checks on a disposable checkout, no installed career:

```sh
# On this metadata branch:
node docs/coordination/packages/sport_template_review.mjs --self-test
node docs/coordination/packages/sport_template_review.mjs verify-artifacts INPUT.json PRIVATE_CONTENT_STORE
# On the separately pinned shared candidate:
PYTHONPATH=src python -m scripts.audit_atp_calendar_full_roster --check
PYTHONPATH=src python -m scripts.audit_atp_earth_week_mapping_v1 --check
PYTHONPATH=src python -m scripts.audit_atp_sporting_coverage --year 2000 --year 2001
PYTHONPATH=.:src python -m pytest -q tests/api/test_gen2_dense_w52.py tests/domain/test_opening_template_ownership.py
```

For longer synthetic W52 tests follow the Phase VII staged driver only after
resource approval. Compile/preflight is not game play. The staged 384-player
synthetic diagnostic's first-season 43 editions/3,174 matches and one S2
edition/59 matches (3,233 total) are not a two-complete-season acceptance.
Full release acceptance remains Master v90 and newer owner requirements.
