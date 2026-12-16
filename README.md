# Squash Engine

Squash Engine is a deterministic, data-driven manager and simulator of the fictional men's professional **FAX squash world**. It is intended to generate and evolve countries, players, tournaments, rankings, careers, matches, public history, and alternative timelines across independent saved Runs.

The repository is a beta in migration. The product model below is canonical target behavior, but individual capabilities may still be partial, transitional, or not implemented yet.

For a portable internal Windows test build with a bundled runtime and one-file
startup, see [Windows preview instructions](docs/WINDOWS_PREVIEW.md). This is a
development preview; the complete pre-alpha release gate still applies.

Start with [what is integrated](CURRENT_STATE.md), [the delivery sequence](ROADMAP.md)
and [internal Gen II setup](docs/GEN2_INTERNAL.md). FAX, ATP, FIFA and PSA describe
different data and competition structures. The simulated sport is always squash.
The [first-tournament milestone](docs/PRE_ALPHA_ADMIN_SMOKE_PROGRESS.md) is historical evidence.

## Product model

- **Viewer** is a historically faithful, read-only environment for fictional public websites; the primary current site is **MSA Squash**.
- **Admin** creates, edits, validates, simulates, reconstructs, and audits data. **Global Admin** manages Runs and source Packages; **Run Admin** operates one Run and one active Admin branch in a selected time context.
- A **Run** is an independent saved world. **Master v82 target:** its fixed weeks-per-year/season, offset, start year and horizon are configurable (Earth default 52; FAX 61). Calendar basis locks after the first week starts; the horizon may be extended. Current runtime still contains the legacy 50-season/61-week assumptions; see `CURRENT_STATE.md` for verified implementation, not target claims.
- Branches are equal alternative timelines within a Run. There is no privileged Main or Official branch. Each Run has exactly one **Viewer Branch**, which only selects the timeline displayed by Viewer.
- A Viewer Branch selection is first staged in Admin's Working Draft. Viewer remains on the saved selection until Save atomically creates a Saved Revision and audit event, activates the selection, and returns the editing Branch to a clean Working Draft.
- A Run may start completely empty. In the first pre-alpha, its unique displayed name is the only user-supplied creation field; `run_id`, the fixed time frame, one neutral initial Viewer Branch, its first Saved Revision, and a clean Working Draft are created atomically.
- Saved Revision history exposes a Branch's complete validated lineage, including shared pre-fork revisions, so a historical revision can be inspected and used by the existing branch-creation workflow without reading internal persistence identifiers.
- Packages are optional one-time content sources. Applied content becomes an independent, versioned Run snapshot; source identity/version remains provenance, not a live link.

## Simulation model

The target simulation is chronological and historically safe rather than a collection of unrelated buttons.

- Week changes are handled by an explicit **Week Transition**; the season boundary uses a special **Season Transition**.
- A week contains a variable chronological sequence of **Simulation Slots**. Events in one slot are simultaneous and read from the same pre-slot snapshot.
- The first-version match engine is **rally-by-rally**, not shot-by-shot. A rally has hidden control/pressure phases, individual physical load, explicit sporting/officiating outcomes, and compact authoritative logging.
- Active pre-alpha gameplans now materialize `Risk / Tempo / Court Positioning / Variation`, player-specific familiarity and imperfect opponent estimates before the match. Rally-by-rally AI may deliberately stick or adapt, while the plan acts causally through hidden control, pace, closure pressure and workload rather than a direct point bonus. Exact weights remain the replaceable `pre_alpha_gameplan_v1` calibration; see `docs/ACTIVE_GAMEPLAN_V1.md`.
- The pre-alpha rules resolver now separates terminal facts from `No Let / Yes Let / Stroke`, preserves score/server/service box on replay, and accounts for physical work and external-delay recovery exactly once. Incident rates remain provisional; see `docs/RALLY_RULES_RESOLVER_V1.md`.
- Player state includes long-term attributes plus changing form, fatigue, health, physical stamina state, mental match state direction and decision state. The current post-v42 V1 direction keeps the attribute model deliberately lighter: three physical stamina bars/dimensions should derive from underlying attributes/state rather than become three independent standalone trainable attributes; exact derivation and mental-bar mechanics remain open.
- **Match Reconstruction** is a first-version Admin workflow: known facts become constraints, multiple candidate histories may be generated and inspected, and only an explicitly selected candidate becomes authoritative history.
- Long-running work belongs in the Task Center/job model with visible state and safe recovery boundaries.

## Historical truth, events and attention

Squash Engine keeps several concepts deliberately separate:

- **World Event Log** — authoritative facts/events of a branch timeline,
- **Audit Log** — changes to data and their provenance,
- **Task Center** — running/completed operations,
- **Notification Center** — things that need Admin attention.

Viewer never exposes internal technical alerts or future-only information. Public MSA news/messages are derived from then-public World Events rather than becoming a second source of truth.

## Engine foundations

- Python deterministic modular monolith with a FastAPI application boundary.
- React + TypeScript + Vite client; simulation authority remains in the engine/API, never in Viewer or hidden client logic.
- SQLite/SQLAlchemy persistence with historical snapshots, provenance, and auditable Admin changes.
- Config/data-driven world and competition content with validation.
- Injected, hierarchical randomness and replayable commands; AI may explain or suggest but never decides authoritative sporting outcomes.
- Official Run individual-match default: BO5, games to 11, win by 2, unless narrower stored configuration overrides it.
- Historically versioned ranking policies and snapshots. Ranking formulae are configuration/history, not globally hard-coded constants.
- Operation-scoped validation: unrelated incomplete data should not block an otherwise valid operation.

## Find the authoritative document

| Question | Authority |
| --- | --- |
| What should the product do? | New explicit owner decisions, then the [Master Vision](SQUASH_ENGINE_MASTER_VISION.md), then the [technical constitution](PROJECT_CONSTITUTION_TECHNICAL_PLAN.md). Keep decision labels intact. |
| What works on a given revision? | [Current state](CURRENT_STATE.md) and its pinned evidence. Verify current code and checks. |
| What comes next? | [Roadmap](ROADMAP.md), [continuity register](docs/coordination/CONTINUITY.md) and [work assignments](docs/coordination/ASSIGNMENTS.md). |
| Who owns a change? | [Agent rules](AGENTS.md) and [handoff protocol](docs/AI_REVIEW_HANDOFF.md). |
| What must pass? | [Test policy](docs/PRE_ALPHA_TEST_POLICY.md), relevant acceptance workflows and the Master. |
| What can be shared? | [Release gate](docs/PRODUCT_RELEASE_COMPLIANCE_GATE.md) and [risk register](docs/RELEASE_RISK_REGISTER.md). |

## Development

Fast CI selects checks by changed area. Backend core changes use the critical pytest matrix. Web changes use frontend tests and build. Documentation has a lightweight path. The [Full Test Suite](.github/workflows/full-test-suite.yml) currently requires manual dispatch. Internal release acceptance still includes full regression and mandatory end-to-end flows. See [FAX fixture boundaries](docs/testing/fax-reference-strategy.md). Historical handoffs and Beta_Engine.docx are background evidence.
