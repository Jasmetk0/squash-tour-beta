# Squash Engine · first pre-alpha roadmap

[Master](SQUASH_ENGINE_MASTER_VISION.md) §31.41, updated in v90, sets the scope it covers. Prioritize a playable Admin path
from ATP package selection through two complete W52 seasons, including
explicit Save, restart and opening Season 3. Preserve the FAX single-season
Admin flow, 25-season endurance gate and standalone match. Verify portable
full, custom and compact branch data exports, historical career and season
views, and performance on a modest Windows PC. Selective Save and the advanced
interfaces and analyses named in §31.41 are later milestones.

## External-release compliance — owner decision 29 November 2026

Independent of the internal Master pre-alpha acceptance, the coordinating ChatGPT technical lead must plan and maintain the [product-wide release compliance register and GO/NO-GO gate](docs/PRODUCT_RELEASE_COMPLIANCE_GATE.md) for every external release candidate. Identify material risks during development; before external testing or public distribution verify rights, licences, privacy, security, platforms, commercial obligations and other applicable requirements for the exact artifact and intended markets. Resolve or exclude blockers; obtain qualified review when needed and explicit owner approval. The [historical tennis rights gate](docs/TENNIS_DATA_RIGHTS_RELEASE_GATE.md) is one specialised track. This does not change the internal sporting scope or replace its tests.

## Delivery sequence · 16 December 2026

[State](CURRENT_STATE.md) owns the observed baseline. [Gen II engineering roadmap](docs/GEN2_DEVELOPMENT_ROADMAP.md) records the five stages and engineering goals approved on 14 December in [#2191](https://github.com/Jasmetk0/squash-tour-beta/pull/2191). The [private storage plan](docs/SQUASH_ENGINE_PRIVATE_STORAGE_PLAN.md) and [extended FAX season 2 scenario](docs/FAX_REFERENCE_SEASON_2_VARIANT.md) preserve that decision. These documents remain planning authorities subordinate to the Master; the 81-edition variant supplements, never replaces, the required 80-edition reference. The owner's 16 December update governs sequencing: retire proven-redundant Gen I paths continuously, preserve still-required compatibility, and treat SonarCloud and CodeScene as advisory unless an independently established material risk warrants blocking. The urgent checkpoint takes precedence over ordinary storage implementation. [Full earlier milestone and requirement register](ROADMAP_EVIDENCE.md) remains in the current tree. [Continuity obligations](docs/coordination/CONTINUITY.md) are actively tracked. A stage can overlap another only where the inputs are independent.

| Priority and stage | Outcome for the player | Evidence needed to move on |
| --- | --- | --- |
| P0 · Time-sensitive checkpoint | Preserve the exact reference career. | [Retention](docs/coordination/FAX_RETENTION.md) before 22 December 23:36 CET; owner reports the ZIP downloaded. Verify byte identity and an independent durable copy before experimenting on that checkpoint. |
| P0 · Consolidation | A saved season stays visible and a native branch can continue safely. | Resolve the W4/W6 failure and validate the ordered [#2247](https://github.com/Jasmetk0/squash-tour-beta/pull/2247) → [#2253](https://github.com/Jasmetk0/squash-tour-beta/pull/2253) → [#2254](https://github.com/Jasmetk0/squash-tour-beta/pull/2254) tree. Compare stored results with Admin, Viewer and replay after Save, cold restart, Restore and fork. |
| P0 · Parallel safeguards | Development catches missed tests and keeps private saves private. | [Fast CI design](docs/coordination/FAST_CI.md), defensive review [#2250](https://github.com/Jasmetk0/squash-tour-beta/issues/2250), [public artifact decision](docs/RELEASE_RISK_REGISTER.md). Retain existing protections. |
| P1 · Playability | A player can open and drive a real Run in the ordinary Admin. | Verify package selection, Preview, Execute, Save, lost response, restart, safe stop, recovery, branch isolation, read-only Viewer and history completeness. Distinguish active view from complete verification. |
| P1 · Performance | Reduce waits where a player actually encounters them. | Measure a matched baseline and candidate at early, late and multi-season depths. Rank whole operations by wall time and frequency. Check CPU, peak and live memory, SQLite/WAL, write volume, stored bytes, recovery cost and tail stalls. |
| P2 · Long-term scalability | Keep long careers playable, portable and recoverable. | Verify multi-season growth and private recovery from an empty destination with exact manifests, independent replay and retained history. Preserve calendar extension and W30/W52/W61/W80 contracts. |
| Continuous · Legacy retirement | Remove demonstrably redundant Gen I implementation as soon as its contracts are covered. | Map every shared contract and legacy input to equivalent evidence, a supported migration or an explicit owner decision. Prove negative cases, fallback and rollback before retiring any path. Keep historical evidence. Prepare each removal independently of final cutover. |

## First pre-alpha acceptance

Use the entire Master, especially §§4.12, 24, 31.3, 31.28, 31.37 and 31.41. This checklist identifies workstreams. It does not replace the complete release review.

- **FAX** · Admin creates a copy of the versioned reference. Play the W61 season including Finals, Save/reopen and transition. Automate 25 complete reference seasons at the required scale. Fifty is extended validation. A synthetic W6 probe does not cover this.
- **ATP Earth** · select compatible Tour and Grand Slam packages through Admin. Play two consecutive documented W52 seasons, eight Slams with entries, qualifying, main draw, squash matches, points and history. Save after transition one, exit, resume, open S3 W1 and show both closed seasons. Keep sporting approval and data permissions separate.
- **Empty Run** · add two players, play and save a standalone squash match without a calendar. Retain deterministic command, branch and chronology guarantees for all three paths.
- **Common functions** · manual Save and Restore, list/switch/fork and play an alternative, progress and safe stop, search, player and ranking history, records, career timeline and season archive with honest gaps. Verify full archive, custom export and compact branch snapshot, dependency closure and independent full restore. Keep reusable programmatic scenarios.
- **Owner decisions outside the baseline** · [#2188](https://github.com/Jasmetk0/squash-tour-beta/pull/2188) mixes confirmed Run-level Squash Level direction with open mechanics. Reconcile confirmed items separately, preserving each label and old Run semantics. Do not silently adopt the whole draft. FIFA and PSA pilots are separate from the mandatory ATP/FAX flows. Every package simulates squash.
- **Release** · use the [test policy](docs/PRE_ALPHA_TEST_POLICY.md), verify weaker Windows hardware and reconcile the [register](docs/RELEASE_RISK_REGISTER.md). External trials, demos and commercial delivery require their own scope approval.

[PR cleanup and phased Gen I retirement](docs/coordination/PR_CLEANUP.md) · [Assignments, dependencies and test criteria](docs/coordination/ASSIGNMENTS.md) · [Decision record](https://github.com/Jasmetk0/squash-tour-beta/issues/2243)
