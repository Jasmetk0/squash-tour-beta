# AGENTS.md — Squash Engine operating instructions

## Product and documentation authority

Build a deterministic, data-driven squash manager and simulator, supporting the fictional men's professional FAX world and other sporting worlds/packages. All simulate squash.

When sources conflict, use this precedence:

1. explicit newer user/product decisions,
2. until the approved split is integrated into `buuk`, use [original v90](SQUASH_ENGINE_MASTER_V90_ORIGINAL.md) and newer explicit user decisions. After integration, use [`SQUASH_ENGINE_MASTER_VISION.md`](SQUASH_ENGINE_MASTER_VISION.md) for universal mechanisms, invariants and product requirements and [`FAX_MASTER_VISION.md`](FAX_MASTER_VISION.md) for the FAX world, packages, rules and defaults. [D4A](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8228156590) approves the split architecture. Merge requires separate owner consent,
3. `PROJECT_CONSTITUTION_TECHNICAL_PLAN.md` (the active repository constitution, including newer decisions recorded there),
4. subordinate guidance such as `docs/ENGINE_UX_SPEC.md` and explicit current-version decision specs such as `docs/COUNTRY_ATTRIBUTES_V1.md`,
5. older documents, handoffs, and current beta behavior as history/implementation evidence only.

`Beta_Engine.docx` is non-authoritative background. `README.md` is an overview and `ROADMAP.md` is a milestone summary; neither may override the constitution. Mark assumptions and distinguish implemented behavior from target behavior.

Never collapse status labels. A `[DECIDED]` rule, `[PROVISIONAL]` direction, `[TARGET]` capability, `[OPEN]` question, `[DEFERRED]` item and `[LATER]` idea are not interchangeable. Never silently delete an older still-valid decided rule merely because a newer summary omits it.

## Start here and working model

Read `CURRENT_STATE.md` for the audited baseline, gaps and next task, then
`ROADMAP.md` for the pre-alpha dependency path. The Master chapter 36 owns the
Development Operating Model: user = product owner and merge decision; coordinating
ChatGPT conversation = technical lead, continuity, implementation and review coordination;
Codex = optional bounded repository implementation or review.
Verify current `buuk`, latest merge and actual code before choosing work. For the active Gen II runtime and new-career RNG requirements, see Engine Master §§31.41 and 17.4; draft implementation proposals cannot change defaults. One
coherent vertical slice per PR; prefer integration blockers over isolated polish.
For the month-long Claude trial, current repair handoff and review checklist, use
`docs/AI_REVIEW_HANDOFF.md`; the dated evidence is in the existing integration map.
Update current-state evidence when its boundary changes, and consolidate Master
updates at checkpoints/on request. Load relevant chapters, registry entries and linked decisions first (full cross-cutting audit when needed). Return the complete affected Master after changing it.
Consider an integration checkpoint after 5–10 significant PRs or a subsystem.
**Unified ChatGPT workflow (owner-confirmed, 15 December 2026):** Chat and Work are now one ChatGPT experience. Historical references to Work mean the coordinating technical-lead role, not a separate required mode or product capability. Use the same conversation for planning, implementation, testing, documentation and review when its tools suffice. Codex remains optional for a justified bounded task; ChatGPT and Codex draw from a shared allowance. Choose the lightest adequate available model/effort and avoid duplicate work. Prepare a Codex prompt only when actually delegating or handing off. The user owns product decisions and merge. Before any uncertain removal or modification, pause and seek owner approval; preserve history and verified contracts.
Pre-alpha scope comes from the entire Master, with §31.41 governing the first
release for the functions it reschedules. Include applicable decided rules and
sufficiently specified strong directions. Preserve PROVISIONAL/OPEN/DEFERRED labels. Resolve necessary
product gaps with the user and reconcile the complete pre-alpha Master before
release. Follow docs/PRE_ALPHA_TEST_POLICY.md for focused PR checks and full
internal-release gates; never present red/pending final-head checks as merge-ready.
Do not claim full integration from mocks or green smoke CI. For risky changes,
perform a distinct adversarial review pass. Technical/documentation choices are
autonomous; genuinely open product mechanics require the owner's decision.

**Newer cost-saving workflow (Master v82 §36.8):** the continuation ChatGPT chat implements directly by default. Use Codex only for a justified bounded integration/concurrency/recovery task; choose the lightest adequate available model/effort. If credits run out, continue the same branch/PR with exact commit/test handoff. Do not duplicate work or require Codex for ordinary code/frontend/docs. This supersedes the older preferred-Codex role description above. The user still owns merge.

**Development archive (owner-approved, 14 December 2026):** When relevant to planning, optimization, debugging or agent handoff, consult the [Squash Engine Archive](https://github.com/Jasmetk0/squash-engine-archive) for prior experiments, benchmark evidence and historical decision context. Avoid redundant audits and repeating failed approaches; cite exact evidence and its limitations. The Master remains product authority and the current source commit/code/tests remain implementation authority. Do not assume indexed originals are preserved; respect archive access and privacy rules. This is a supporting workflow, not a release gate or requirement to audit the entire archive on every task.

For historical ATP Tour and Grand Slam editions, read the [research and edition approval workflow](docs/ATP_TOUR_W52_CHRONOLOGICAL_BACKLOG.md) before editing source data, calendar mappings or sporting profiles. Complete the historical research phase first. After the 22 December owner decision, Radim may explicitly approve an exact versioned template together with its edition roster; exceptions or subsequent changes require separate approval. See Engine Master §4.12. Planned tournament dates and draw capacities govern the proposal; incidental match moves and withdrawals remain source context.

**Project-wide release compliance (owner decision 29 November 2026):** Follow the [product-wide legal, compliance and external-release gate](docs/PRODUCT_RELEASE_COMPLIANCE_GATE.md) for all code, content, dependencies, data, assets, integrations and distribution. Identify material risks at intake, record them in relevant PRs, and have the coordinating ChatGPT conversation maintain one release risk/clearance register. No external release (including free demos or external testing) without scope-specific review, resolution or exclusion of release-blocking risks, mandatory engineering evidence and explicit owner approval. This is independent of internal technical acceptance and applies beyond tennis.

**Historical data rights (owner request 29 November 2026):** Before historical tennis data collection, review [the rights and release gate](docs/TENNIS_DATA_RIGHTS_RELEASE_GATE.md). The coordinating ChatGPT conversation owns permission tracking and the legal release backlog. Pause systematic extraction from restricted or unclear sources pending permission or reviewed legal basis; sporting verification and owner edition approval do not clear distribution rights. Do not distribute uncleared historical packages or branding. Preserve the independent fictional FAX path.

Project map: `src/beta_engine/domain` pure rules; `application` commands/services;
`infrastructure` persistence/adapters; `api/routers` HTTP; `web/src` Admin/Viewer;
`tests` mirrors backend layers; `docs` contains scoped contracts. Legacy season
files and new Run/Branch revision state coexist: never infer shared ownership or
transactional consistency from similar names. Keep all protections below.

## Current canonical product rules

- **Master v87 target, owner confirmed 12 November 2026 (runtime acceptance separate):** association membership starts with a separate player-AI Turn Pro lifecycle event; applications and definitive WCs require it under the new policy. New Admin Runs default to v87, including the reference FAX/Saved Draw path; historical Runs retain their recorded policy. AI uses its own imperfect self-view, never opponents' hidden true strength. Entry is near-certain without an age/delay forcing it; a rare career ending without Turn Pro must be explicitly recorded as an exception. Exact perception/hazard parameters remain provisional. Current Claude runtime is an unmerged candidate; see Master 9.2 and `docs/AI_REVIEW_HANDOFF.md`. Do not mistake a public event or mocked test for complete career audit or acceptance.

- **Master v85 targets (implementation separate):** recorded personal milestones, career timeline/retirement summary, ordinary personal notifications for followed players, automatic domestic leaders plus major national/exceptional individual successes for followed countries. Group related notices without losing history. Season summaries show a compact national comparison, detailed tables and comparison with previous/arbitrary recorded seasons; they do not themselves pause simulation. Exact importance/selection thresholds remain calibration. See Master 21.5/25.6.1/27.25/31.40.

- **Master v84 targets (not runtime completion):** Automatic population totals with exact partial quotas change only the affected population; preserve other concrete players/attributes and explicitly review shared conflicts. Distinguish forced deviations from emergent model anomalies and unsupported causality; partial search cannot satisfy an unmet hard quota. Records have an extendible basic catalog, holder history and leaderboards, combined filters and named Saved Views with fixed/rolling periods. See Master 9.9/21.3.1/27.24/31.39. Do not re-ask confirmed decisions or invent calibration. Audit A84-01 is a stale conflicting extension test, not permission to revoke strict-extension support.

- **Master v83 targets (implementation still required):** initial population derives from the same historical 15-year-old cohort model as ongoing intake, with simplified development to Run start and pre-start retirement filtering, historical Country inputs, world-derived count and explicit preview/confirmation/Save. Prestart full/selected regeneration respects locks and normal dependency review. The reference FAX 1,000-player minimum remains. Initial custom-rule inheritance to future intake is explicitly deferred. Optional resumable preparation/readiness and selected Package export use existing operations; they do not duplicate Labs or grant sporting readiness. See Master 9.8/31.38.

- **Master v82 target (not yet runtime evidence):** each Run has its own fixed positive weeks-per-year/season W, season-to-year offset, start year and season horizon. Earth defaults to 52, FAX to 61 with Season Week 1 at Year Week 37. All years/seasons within a Run have equal W; no leap/longer years in pre-alpha. The first pre-alpha release scope is authoritative in Engine Master §§31.28 and 31.41: 25 complete reference FAX seasons and playable ATP 2000–2026; the two adjacent W52 seasons with Save/restart remain a milestone, not the entire ATP scope. The 50-season FAX configuration remains available for extended validation. Existing legacy Runs retain their original semantics.
- Branches are equal alternative timelines inside a Run. Never introduce a privileged Main/Official branch concept.
- Every Run has exactly one **Viewer Branch**. It only selects the timeline shown by Viewer; legacy `official_branch` technical names are migration debt, not product terminology.
- Selecting a different Viewer Branch is an uncommitted Admin change in the active Branch's Working Draft. Viewer stays on the current saved selection until a confirmed Save atomically creates the new immutable Saved Revision and audit event, activates the selected Viewer Branch, and leaves a clean Working Draft based on the new revision.
- A Run may be created completely empty. Its sole required user input in the first pre-alpha is a unique display name; the engine assigns `run_id`, creates an empty time frame using valid defaults or explicit optional calendar/range settings, and keeps it in `Working`. Packages and sporting content are operation-scoped additions, not creation prerequisites.
- Creating that empty Run is itself its first successful save: the initial Viewer Branch points to one immutable, parentless Saved Revision and starts with a clean Working Draft based on it. This revision is recoverable history, not a checkpoint or simulation state.
- Saved Revision history reads return the complete reachable lineage of the selected Branch, including shared pre-fork ancestry, and may expose a revision detail only when that revision is reachable through the supplied Run/Branch context. Reads are oldest-to-newest, fail closed on identity/hash/lineage corruption and never mutate Viewer, draft or revision state.
- The initial Branch is named `Timeline 1`. Each later ordinary Branch proposes the first unused exact `Timeline N` name within the Run; the user may replace that proposal before creation, and every stored Branch name remains unique within its Run.
- When a Package is applied to a Run, its selected content becomes an independent, versioned Run snapshot; provenance remains, but there is no live source link.
- Viewer is historically faithful and read-only. Admin is authoritative and has distinct Global Admin and Run Admin scopes.
- **Country Game Attributes V1:** authored country ratings are exactly `Squash Popularity`, `Squash Access`, `Development Quality`, `Competition Quality`, `Elite Support`, and `Squash Tradition`, each 1–10 with at most one decimal place (Master v74 target; runtime migration pending). Population/area/region/travel region/**timezone area** are factual data; court count is deferred beyond pre-alpha and may survive only as inert legacy data, while Effective Squash Pool, Competitive Depth, Talent Discovery Rate, Professional Conversion Rate and current country strength are derived. Country ratings may affect sampling and development/conversion, but must not directly make innate/generational potential more likely by nationality or create national technical, mental, personality or style DNA. `style_dna` is deferred beyond V1. Travel Region and Timezone Area are distinct geography layers; the package registry/assignment implementation does not permit collapsing the concepts or inventing deferred travel mechanics. See `docs/COUNTRY_ATTRIBUTES_V1.md`.
- Ranking policies and snapshots are historically versioned/configurable. The Official Run begins season `2000/01` with Best 15; each later season initially inherits the previous season's effective Best N but remains independently configurable.
- Week progression uses explicit **Week Transition**; season rollover uses **Season Transition**. A week contains a variable chronological sequence of **Simulation Slots**.
- Events in the same Simulation Slot are simultaneous and must read from the same pre-slot snapshot.
- The first-version Match Engine is rally-by-rally, not shot-by-shot, with explicit authoritative rally/time logging and three physical stamina dimensions/bars.
- **Current V1 direction:** those three physical stamina dimensions should derive from the lighter underlying attribute/state model rather than be hard-coded as three independent standalone trainable attributes; exact mapping remains open.
- **Current provisional direction:** one or more mental match-state bars/dimensions should exist; exact count/names/mechanics remain open.
- Each player has one current Form; it updates from played performance and regresses toward an individual long-term norm rather than resetting.
- `World Event Log`, `Audit Log`, `Task Center`, and `Notification Center` are separate concepts and must not be conflated.
- Public MSA news/messages derive from then-public World Events. Viewer must not expose technical alerts or future-only information.
- First-version **Match Reconstruction** treats manually supplied facts as constraints; candidates remain non-authoritative until the Admin explicitly selects one.

## Architecture and determinism — non-negotiable

- Use a deterministic Python modular monolith, not microservices.
- Keep players, tournaments, matches, rankings/statistics, health, history, packages, Admin operations, notifications and reconstruction separated by clear domain/application boundaries.
- Keep domain logic pure/testable and isolate I/O in infrastructure. The UI calls application/API commands and contains no hidden simulation authority.
- Reproducibility target: `(world_state snapshot + historically effective configuration/package snapshots + RNG seed hierarchy + command) => identical result`.
- Use injected RNG only; no ambient randomness. Preserve explicit seed hierarchy and idempotent commands where feasible.
- Events that are logically simultaneous must not become order-dependent merely because code executes them sequentially.
- History, snapshots, provenance, audit and authoritative logs are product data, not optional debug output. Never recompute old history from current defaults.
- AI may explain, summarize, analyze, and suggest; it never decides authoritative outcomes or replaces rules.

## Time, simulation and sporting rules

- Week Transition is not a normal Simulation Slot. It prepares the next week's valid initial state from information known through the end of the completed week.
- Weekly development must not use information from the newly opened or future week.
- Age and long-term development use elapsed fractions of the Run year (1/W per week), not extra growth merely from more weekly updates. Annual ranking-result validity defaults to W; explicitly weekly entry/penalty durations retain their meaning. Do not globally rescale PR or all fatigue/recovery coefficients. Exact growth calibration and detailed training/deload scheduling remain open/deferred.
- Before the first week starts, calendar edits require dependency validation. After it starts, W, offset and start-time basis are locked. The horizon may only be extended, including after completion, for all Branches without starting tasks, changing frozen targets or rewriting history. Terminal task controls stay terminal; continuation and Save are explicit.
- Incompatible calendar imports require a reviewed source-to-target diff, corrected dates or exclusion; no silent clamping/modulo/proportional calendar conversion. New package defaults never reinterpret an existing Run. Historical states/replay must use their original versioned calendar semantics.
- Season Transition is the special last Week W → Week 1 rollover according to the Run calendar. It activates new seasonal policy atomically and resets only explicitly season-scoped state.
- Support operation-scoped validation. Missing unrelated future data must not block an otherwise valid local operation.
- `Simulate Next Slot` resolves the nearest unresolved slot. `Simulate Next Match` may resolve one match inside that slot without changing the inputs of other simultaneous matches.
- Keep editable world/competition content in validated config/data, not hard-coded logic.
- Official Run individual-match default is BO5, games to 11, win by 2, unless narrower stored configuration overrides it.
- The first-version rally engine uses squash-appropriate serve influence and simplified interference semantics `No Let / Yes Let / Stroke`; referee-error/review depth is later scope.
- Do not silently decide areas the constitution labels open, provisional, deferred, or later.

## Historical knowledge and tournament publication

- A Tournament Edition may exist internally before it becomes public.
- `announcement_week` is historical data. Viewer and player AI may know an Edition only after the corresponding public World Event becomes effective.
- Avoid future leaks in Viewer, player AI, generated news, ranking views, odds and predictions.
- Tournament lifecycle/public stage should be derived from authoritative state/events rather than duplicated as an unrelated source of truth.

## Match Reconstruction safety

- Reconstruction constraints are facts, not hints to overwrite silently.
- Generated candidates are inspectable alternatives; they do not mutate history by existing.
- Full candidate detail is read-only until one candidate is explicitly chosen.
- Only the explicit commit/selection operation may install a reconstructed history, with validation and audit/provenance.
- Exact probability architecture, candidate-generation mathematics and retention remain open unless a later decision resolves them.

## Testing expectations

- Every logic change includes deterministic tests for touched logic: replay behavior, application/API contract, and snapshot integrity as applicable.
- Add regression tests for slot simultaneity/order independence when Simulation Slots are touched.
- Add transition-boundary tests when Week Transition or Season Transition is touched.
- Add no-future-leak tests when Viewer/public knowledge/announcement timing is touched.
- Add reconstruction non-mutation tests when Match Reconstruction is touched.
- Add regression tests for edge tournament and abnormal match states when those states are touched.
- Contract/component tests may mock an API boundary and must be described as such. Call a test “integration” only when it exercises the real production service/API/persistence stack.
- Shared built-in FAX sources are read-only test inputs. Mutation tests must use isolated disposable copies; fixture identity/version must not be stored in `config_version`.
- Reject realism changes that reduce determinism, replayability or observability.

## Admin safety and build discipline

- Manual overrides are explicit validated commands with audit logging; never silently mutate authoritative state.
- Blue informational state does not block, orange warns without blocking, and red blocks/stops only the affected operation or branch.
- Preserve ranking/history continuity and provide a rollback/rerun path or document the current limitation.
- Deliver vertical slices, stabilize foundations before realism expansion, and avoid UI-driven shortcuts or speculative mechanics.
- Each PR/task reports changed files and rationale, tests/checks, assumptions/constraints, follow-ups/open decisions, and preservation of canonical non-negotiables.
