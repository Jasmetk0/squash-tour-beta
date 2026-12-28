# Shared sport template review packets — V1
**Draft for review; metadata-only tooling, no runtime, no sporting approval, no release authorization.** 23 December 2026. Base `buuk@fa4cd02dc5227768f75b3d12d3501a40ded30a68`. Independent of the Gen II integration and Master audit.

## Why this increment

Radim's newer decision (22 Dec) is to approve a **specific template version and explicit list of editions**, with individual exceptions and later changes reviewed separately. The first pre-alpha still requires all 27 ATP-inspired squash seasons (2000–2026); the two-season milestone does not reduce that scope. Qualifying seeding follows a versioned ATP template, with exceptions reviewed separately. This newer approval workflow supersedes the older one-edition-at-a-time wording in the backlog, not the underlying requirements for each exact converted edition, provenance, reviewed nominal programme, operation scope or rights. No changes to Master or existing packages in this PR. See [coordination checkpoint](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_COORDINATION_CHECKPOINT_2026_12_22.md), [#2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258) and [#2396](https://github.com/Jasmetk0/squash-tour-beta/pull/2396). The previous synthetic binding, temporal, geometry, award and entry prototypes remain relevant and are not reimplemented.

This standalone review tool groups fully prepared *metadata rows*, not raw geometry matches. It does not choose/default sporting rules or copy historical results. It prevents ambiguities in a declared review scope: missing/extra/duplicate edition, changed version/content/dependency, wrong exception or stale list. The runtime still uses existing shared sport authority and detached immutable Run snapshots, not this CLI. No new Package type.

## Usage

Node standard library only. See [sport_template_review.mjs](sport_template_review.mjs).

```sh
node docs/coordination/packages/sport_template_review.mjs --self-test
node docs/coordination/packages/sport_template_review.mjs plan INPUT.json
node docs/coordination/packages/sport_template_review.mjs compare INPUT.json REFERENCES.json
node docs/coordination/packages/sport_template_review.mjs audit-atp-roster ATP_CALENDAR.json GS_CALENDAR_EVIDENCE.json
```

All commands read local files or synthetic fixtures, write JSON to stdout only, and never fetch anything or change a package. `compare` exits 1 on missing or stale references, 2 on malformed inputs. `--self-test` exits 1 for a failed assertion. Treat all output as review-only. Internal source data and per-edition output must remain in a rights-reviewed destination; do not attach generated historical manifests to public artifacts.

### Explicit input contract

- `scope`: `id, first_year, last_year`. Supply a reviewed, independently established exact declared roster as `expected_editions` rows `{id, year}`. Every year must be represented. This tool cannot detect that an omitted historical edition is also missing from the caller's roster; that separate source reconciliation remains mandatory. Diagnostic roster mode is deliberately not release authority.
- `templates`: rows `{id, version, template_sha256, components}`. `components` has exactly `award, calendar, compiler, entry, format, ranking, seeding`, each an exact versioned artifact SHA-256. Template byte digest and per-component digests are independent. Same template ID/version twice is rejected even if the second row happens to be identical. Classifications based on geometry alone are **not** complete template equivalence.
- `bindings`: exactly one row for every expected edition. For `review_candidate`, require `edition_id, state, evidence_sha256, template_id, template_version, binding_sha256, exceptions`. The binding digest must cover the entire materialized and reviewed proposal (including precise W52 plan, policy versions, source/derived values and explicitly declared overrides). Each exception is `{id, change_sha256, evidence_sha256}` and is specific to its edition, even if another edition has similarly named exception. Empty array is an explicit declaration; it is not proof that no exception was omitted.
- `blocked` or `not_held`: exact fields `edition_id, state, evidence_sha256, reason_codes`. Reasons must be explicit, nonempty and unique. Do not use not_held to hide missing or future-status evidence. Diagnostic not-held statuses follow pinned source observations only; eventual sporting acceptance requires review. No template packet is generated for either state.
- All artifact fingerprints must be computed upstream over exact bytes / versioned canonical material, and validated against the actual artifacts by the eventual trusted review integrator. This CLI validates digest **syntax**, not truth of input claims. IDs are restricted to stable ASCII identifiers; no arbitrary names, raw historical values or external URLs are required. Strict known keys and duplicate JSON-property detection are intentional; do not add unbound fields to v1.
- `REFERENCES.json` is an array of `{kind: "template" | "exception", digest: "<64 lowercase hex characters>"}`. These only compare packet references; even an exact match is not authentication or an owner decision. Obtain actual explicit approval outside this tool through the existing authenticated owner process; separately verify source rights, exact approval, import prerequisites and release permission.

### Output

Packet SHA-256 is Node crypto over canonical UTF-8 JSON with sorted ASCII keys and deterministic edition order (year then stable ID); set-like lists are sorted, not inferred. Every packet includes schema and kind. Shared packet pins template version + full component versions + exact edition IDs + binding/evidence digests + declared exception digests. Each exception packet pins the base packet hash and exact edition/binding/change/evidence. Changes to a template component, edition binding, declared list or exception invalidate affected packet references. A change to the declared scope/roster conservatively invalidates all its packets; this may increase review work after genuine scope changes, but prevents approval reuse with a different roster. Do not mistake external source status changes unrelated to a given packet for approval of that packet. The output has aggregate per-year coverage and an explicit unresolved partition. No status is named approved or playable.

A substantial reduction in repeated approval requests is now technically expressible. For example, 100 exact reviewed bindings sharing one immutable template produce one template review packet rather than 100; separate exception packets are still required. This is a workflow property, not a measured number of ATP editions sharing a complete resolved policy.

## Actual read-only roster diagnostic (not a new data package)

Inputs, both already present on GitHub:
- ATP [calendar](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/config/reference_packages/atp_tour_1990_2026/calendar.json), blob `50f7b850ecf65ab2747eccb187f0533d570f6ebf`.
- GS [calendar evidence](https://github.com/Jasmetk0/squash-tour-beta/blob/4174cc9993f155c5f30178fb9b1e6f4de219004c/config/reference_packages/grand_slams_1990_2026/calendar_evidence_v1.json), blob `7fa9ff680b3f8bf5ebcddd0d3a6d476fceeaaef2`.

The diagnostic checks exact identity, annual ATP coverage count, disjoint dated/not-held entries, four GS inventory slots per year and total partition, then runs the review planner with *no* supplied approved/resolved candidate binding. It outputs only aggregate counts, text digests and roster digest; no edition ID list, match data or historical parameter values. It cannot certify old inventories as currently correct. Source text SHA-256 values refer to fetched UTF-8 content, not original third-party documents.

| Measure | Count |
|---|---:|
| Years | 27 |
| Dated ATP rows | 1636 |
| ATP known-not-held | 24 |
| GS nominal slots | 108 |
| GS not-held | 1 |
| Total declared roster slots | 1768 |
| Candidates intentionally blocked in this diagnostic (no resolved binding supplied) | 1743 |
| Source-labelled not-held | 25 |
| Template / exception packets generated | 0 / 0 |

Diagnostic scope digest: `6b00f37c9669516341504d1897de40dc33cc89bd89e182d89bf277abd2f024b1`. This reconciles the older #2258 crosswalk counts, not latest historical truth. Four GS in 2026 are unreviewed in the older inventory; 31 additional known-not-held records reported in #2258's 2020–22 source-branch reconciliation have not been added to this pinned roster; the missing Next Gen 2026 file/status and provisional records still require reconciliation. No novel source facts or per-edition data are published. Zero candidate packets here means intentionally no verified compiler artifacts supplied; not a claim none of the prior reference profiles work.

## Tests and next engineering increment

- **68/68** named connector-side V8 assertions passed with an independent injected SHA-256 reference implementation (including known hash vectors, negative input/JSON tests, dependency and exact scope invalidation, exception separation, 27-year / 1,728-edition synthetic scale and ATP roster-adapter checks). The shipped CLI uses Node's standard crypto, not the reference implementation. The actual existing-calendar diagnostic also executed in V8. Local executor provisioning failed; Node CLI itself, Python tests, real match play, import, persistence and Gen II acceptance **not executed**. No assertion is a sporting test.
- Next: use the already scoped modern pilot queue #2258. Start with one common knockout template shape (Stuttgart 2024 technical reference), use real existing engine-format, ranking and entry contracts, independently materialize the resolved profiles and prove exact compiler digests with rights-safe synthetic fixtures. Only then feed a reviewed batch into this planner. Expand to category transitions, 2007 round-robin/hybrid, 2020–22 ranking/calendar revisions, Grand Slams and 2026. No unsupported default or "one shape = one complete policy". Separate rights and actual native W52 play remain blockers; no merge or activation.


## Artifact byte check and opening-season provenance (28 December 2026)

The `verify-artifacts` mode is an independent, offline check of actual artifact
bytes instead of only the digest syntax used by the review planner:

```sh
node docs/coordination/packages/sport_template_review.mjs --self-test
node docs/coordination/packages/sport_template_review.mjs verify-artifacts INPUT.json PRIVATE_CONTENT_STORE
```

Use a dedicated **private**, trusted local directory. Each file has the exact
lowercase SHA-256 digest as its basename (no extension); store the exact bytes
from which that digest was computed. Do not copy data into the repository.
The check first validates the ordinary input schema, roster and bindings, then
hashes each unique declared artifact once, including all declared templates
(even unused ones), all seven components, candidate edition bindings, each
edition's evidence (including blocked and not-held entries), and each
exception's change and evidence artifacts. A missing file, non-byte input or
digest mismatch fails closed. No newline, encoding or JSON normalization is
performed by this mode; an artifact using canonical JSON must already be
materialized as the exact canonical bytes used to compute its digest.

A successful report has status `ARTIFACT_BYTES_VERIFIED_ONLY`, counts physical
distinct artifacts and logical references separately, and does not authenticate
an owner decision, establish sporting correctness or source rights, or run the
engine. It also does not prove that the correct artifact was chosen or all
necessary historical exceptions were disclosed. No bytes are emitted and no
files are written. A valid input with all editions blocked must not be mistaken
for acceptance. Node filesystem execution is pending while the executor is
unavailable.

For `--review-2000`, a still-blocked row must exactly preserve its pinned
evidence digest and unresolved reason codes. Reordering the same reason codes
is permitted. Only a complete candidate binding may replace the pinned
blocked row; source verification and independent owner approval still apply.

Validation at this revision: 189/189 original portable assertions and
199/199 after the additions in isolated V8 using an independent SHA-256
implementation (three standard vectors checked). No Node CLI, Python/pytest,
production engine, build or hosted CI executed.


## Opening 2000 paired-count component research (checkpoint 2)

The existing `coverage-atp ... --profiles-2000 PRIVATE_PROFILES`
command also emits `opening_qualification_review.component_review`. Run
the exact pinned offline procedure in `ATP_COVERAGE_PHASE_IV.md`; it reads
the original 64 ordinary profile files and checks their normalized corpus
digest before deriving the 14-member research group. Keep all generated
output private.

The diagnostic output contains one `research-scope` packet (exact sorted
members, original source hashes and source gate markers, whole opening index
and size-batch fingerprints, synthetic comparator) and two separately
versioned `research-component` packets for format and seeding, each linked to
that scope. Each packet digest is SHA-256 of its canonical payload, not the
pretty-printed output wrapper. The complete v1 report is pinned. The
seven-component queue distinguishes two partial-research components from
five blocked components; **zero complete production components are claimed**.
Canonical artifacts intentionally carry no reviewed admission assumptions,
historical seed-placement choice, dates, ranking or points table. A
plain/qualified source marker is not a sporting or rights approval.

No changes to `plan`/`compare`/`verify-artifacts` semantics: these research
packets must not be used as template or exception references. They are
associations with research evidence only. A complete later proposal needs
seven independently materialized full components (not these partial hashes),
all binding/evidence/exception artifacts, separate rights and owner review.
`opening_review_input` still has all 69 original bindings blocked. See
`ATP_PACKAGE_ACCEPTANCE_HANDOFF_20261228.md` for aggregate coverage and
the next queues. Retain the old programmatic result fields unchanged.

### Optional private source-evidence report (checkpoint 3)

The existing `coverage-atp ... --profiles-2000 DIRECTORY` invocation now
includes `opening_qualification_review.source_evidence_review` for the same
pinned 14-M32/Q32 study. This is a private cross-check and a lexical evidence
routing report, not any of the seven full approval components. The module
`opening_source_evidence.mjs` requires the exact source identities and frozen
scope, a keyed calendar occurrence and valid date context. Direct callers must
verify calendar bytes against the supplied SHA-256 as the outer planner does; It distinguishes
main range agreement, hypothetical Q ranges, Q text pointing to Main dates,
entry marker presence and absent-marker wording, and award/ranking research
markers. A physical-line reference identifies the LF-normalized original
line by one-based index and SHA-256 without returning raw text. Do not commit
the generated private row data. The complete result is pinned separately from
the initial component study. Absent/inferred evidence does not represent zero
slots/points. No historical credit, nominal admission, planned Q, complete
award or ranking-policy credit; no changes to approval gates or plan/compare
semantics. `--self-test` includes the 24 module assertions, 239 total. See
`ATP_PACKAGE_ACCEPTANCE_HANDOFF_20261228.md` for counts and remaining blocks.

### Additional ordinary geometry evidence (checkpoint 4)

The same private `coverage-atp ... --profiles-2000 DIRECTORY` invocation
now also returns `opening_qualification_review.geometry_evidence_review`.
It is an exact seven-cohort, 20-member research-only report tied to the
pinned opening index and normalized source files. A separate module checks
unique batch and membership identities, exact category distribution and
recomputed pairs, and hashes original physical Main/Q lines and other
structure lines without returning raw wording. All marker values are
`present-wording` or `not-captured`; neither represents an authoritative
field, seed, attendance, BYE or policy value. The leading size and pair
projection are separate (including the explicit 64-grid/56-player wording).
Category membership is preserved alongside geometry; no cross-category or
cross-edition rule propagation. Complete output fingerprint pinned in CLI.
Do not publish generated per-edition output or use this report as template
or exception references. Zero historical, component, nominal-slot and seed
policy credit; unchanged `plan`/approval inputs and semantics. 21 added
portable checks, 260 total. Details and aggregate counts in the handoff.

### Optional ATP parent roster and category chronology diagnostic (checkpoint 5)

Append `--parent-roster PARENT.json` to the existing private
`coverage-atp ATP GS Q16 EXTENSION ...` command. Use the original local
`seasons_1990_2026.json` at the calendar pin
`fa4cd02dc5227768f75b3d12d3501a40ded30a68`; no new collection. The module
`atp_parent_roster_evidence.mjs` validates exact normalized source bytes for
both parent and calendar using trusted immutable expected hashes. It checks
ATP membership and explicit cancellation, category and occurrence reference
identity, linked source status, parent archive counts, inclusive duration and
ISO-week metadata; no inference of Run weeks or historical approval. Reports
`parent_roster_evidence` (private, complete fingerprint separately pinned)
and `parent_roster_overlay` (ATP candidate partition match and exact
union of explicit ATP and independently pinned Slam exclusions, no mutation). The report maintains year-label scope,
explicit-not-held vs absent-unverified, adjacent-year union state matrix vs
observed series-gap partition, and separate cross/within-era category routes.
Provisional 2026 and alternate Finals-source label are retained. The module
is ATP-only, not a second Slam audit or a historic census. Use neither
category sameness nor source dates to infer templates, sporting policies or
slots. Zero approval/component/Run credit. 41 new module assertions plus
4 CLI argument checks, 305 total. The handoff records aggregates, hashes and
reproduction. Existing behavior and plan/compare semantics stay unchanged
without this option. Do not commit generated per-edition output or source
material.

### W52 reference review option (checkpoint 6)

Append `--w52-reference 2000-2001` to the private coverage command with the
already verified `--parent-roster PARENT.json`. The selection is deliberately
fixed to the first two-season acceptance milestone. Existing shared Python
W52 mapping, native Run preview and qualification projection retain their
authority; the optional `w52_reference_review` object is an independent
research-only routing and blocked reference manifest, not another clock or
calendar compiler. It verifies pinned source membership/category, exclusion
union and source ISO interval labels, preserves ATP source-only event window
vs Slam Main/Q and alternate actual-final/published Q evidence, and distinguishes
stored source-offset projections from actual W52 slots. The 114 distinct
specific priority routes do not waive mandatory plans for other candidates;
all 138 exact milestone rows remain blocked, target 104 transitions into S3 W1,
with no runtime receipts. Generated output is private; no slot/approval or
runtime credit. Exact private report and scenario roster separately hashed.
No change to the previous report without the option, or approval/release-gate
semantics. Four new CLI-argument and 26 module assertions, 335 total. See
handoff for exact source references, commands and scope limits.

### Optional private Slam source-component materialization (checkpoint 7)

Append `--slam-profiles DIRECTORY` to the checked private
`--w52-reference 2000-2001` command. The directory contains the eight exact
source profiles and eight open JSON records at the two original 2000/01 commits
in `YEAR/profiles` and `YEAR/open`. The module `slam_source_components.mjs`
validates the known W52/tier memberships, distinct source hashes, work-in-progress
header gates, source blocker records and original physical section spans. It then
produces five partial artifacts (common source format, two distinct seed-count
cohorts, entry, calendar), requiring exact source scope. Source-quality and
exception annotations are from independent read-only review of the frozen text,
not automatic rules or new rights. The `canonical_json` string is the exact
UTF-8 no-newline research artifact content, and `content_sha256` authenticates
those bytes. Materialize privately, never publish generated rows/bytes or raw
source. The new `slam_source_components` report is pinned. These artifacts are
explicitly **partial-research-component**, not full reviewed component inputs;
no historical or complete-component credit, no Run slots, no authority or
implicit approval. Exact source tennis format is not a squash adaptation.
Award/ranking and compiler remain blocked, as do the other full components.
Keep previous plan/compare semantics unchanged. Four CLI argument and 24 module
checks, 363 total. See handoff for exact digest values and reproduction.
