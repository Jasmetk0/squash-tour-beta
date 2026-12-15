# Publication boundary implementation plan — owner decision pending

Date 2026-12-15. Read-only inspection of all 60 workflow files on `fa4cd02dc5227768f75b3d12d3501a40ded30a68` and the existing desktop packaging/acceptance code. This is a specification for a **separate, bounded engineering PR only after owner approval**, not a change to any workflow, distribution setting, source data or legal license. Extends IP-01 and the existing product release compliance gate. No unauthorized distribution or deletion is authorized, and no scope is cleared.

## Decision summary

**Recommended first slice:** stop publishing full Windows preview bundles to the public repository by default while retaining build and Windows acceptance; don't globally disable artifact upload or alter the required CI matrix. Before enabling any public preview again, require separately approved payload scope with actual rights clearance. Keep private permitted local builds for owner testing. Do not promise that private packaging resolves public source exposure.

Why not indiscriminately disable artifacts? The pinned inventory below found 50 of 60 workflows directly uploading artifacts, 70 static upload steps. These are source occurrences, not actual number of jobs or artifacts; matrices/conditions can multiply or skip them. Two workflows directly use download-artifact, including Fast CI and calendar internal acceptance, and the calendar aggregate consumes component evidence. Excluding all uploads could break verification, destroy valuable run evidence or cause false green results. None of the observed paths alone establishes whether the payload is permitted.

Why not simply shorten retention? GitHub [artifact access](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts) makes artifacts accessible to signed-in repository readers, while [retention settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository) only apply prospectively. Retention is an exposure-duration/storage control, not an access-control boundary. Previously published source or ZIPs may have been copied. No copies were checked, deleted, moved or downloaded here.

## 1. Inventory, not clearance

All workflow source files read successfully. Direct uses: 50 uploads-bearing workflows; 10 without direct upload; 70 upload steps. Heuristic: 8 steps specify only file names/globs ending in common explicit extensions (JSON/JSONL/log/PNG/XML/TXT/SQLite pattern); 62 other steps use broader directory/glob or mixed selectors. Explicit suffixes do not mean cleared: a JSON export, screenshot, log, or SQLite database may include real source material, personal data or secrets. Broad paths are review candidates, not 62 security vulnerabilities. One workflow explicitly includes SQLite-family files; other directory payloads may contain databases. This is not a contents scan or proof of unlawful publication. No workflow execution or archive retrieval occurred.

| Workflow file | Upload steps | Broad or mixed selectors | Direct download steps |
| --- | ---: | ---: | ---: |
| calendar-internal-acceptance.yml | 6 | 6 | 1 |
| ci.yml | 5 | 3 | 1 |
| claude-native-readers-acceptance.yml | 1 | 1 | 0 |
| cross-run-saved-compare.yml | 1 | 1 | 0 |
| diagnostic-native-saved-writer-ab.yml | 1 | 1 | 0 |
| earth-full-stack-acceptance.yml | 1 | 1 | 0 |
| edition-entry-timing.yml | 1 | 1 | 0 |
| full-test-suite.yml | 0 | 0 | 0 |
| gen2-benchmark-fixture.yml | 0 | 0 | 0 |
| gen2-controlled-bench.yml | 1 | 1 | 0 |
| gen2-hybrid-platform.yml | 0 | 0 | 0 |
| gen2-internal.yml | 0 | 0 | 0 |
| internal-acceptance-bootstrap.yml | 1 | 1 | 0 |
| lab-workflows-browser.yml | 2 | 2 | 0 |
| manual-pair-browser-diagnostic.yml | 1 | 1 | 0 |
| native-week-aa-portability.yml | 1 | 0 | 0 |
| prealpha-fax-native-playability-audit.yml | 1 | 0 | 0 |
| prealpha-fax-qualification-geometry.yml | 1 | 0 | 0 |
| prealpha-fax-reference-preparation.yml | 1 | 1 | 0 |
| prealpha-full-sim-real-hybrid-second-week-browser.yml | 1 | 1 | 0 |
| prealpha-full-sim-real-hybrid-week-browser.yml | 1 | 1 | 0 |
| prealpha-full-sim-same-parent-restart-browser.yml | 1 | 1 | 0 |
| prealpha-full-sim-week61-save-boundary-browser.yml | 1 | 1 | 0 |
| prealpha-full-simulation-boundary-targets-browser.yml | 1 | 1 | 0 |
| prealpha-full-simulation-controls-browser.yml | 1 | 1 | 0 |
| prealpha-full-simulation-server-tasks-browser.yml | 1 | 1 | 0 |
| prealpha-hybrid-format-browser.yml | 1 | 1 | 0 |
| prealpha-hybrid-multiround-browser.yml | 1 | 1 | 0 |
| prealpha-large-initial-cohort-browser.yml | 1 | 1 | 0 |
| prealpha-match-paired-evidence.yml | 1 | 0 | 0 |
| prealpha-native-four-editions-consecutive-weeks.yml | 1 | 1 | 0 |
| prealpha-native-full-simulation.yml | 3 | 3 | 0 |
| prealpha-native-global-slots.yml | 4 | 4 | 0 |
| prealpha-native-groups-global-slots.yml | 2 | 2 | 0 |
| prealpha-native-one-edition-operator.yml | 0 | 0 | 0 |
| prealpha-native-overlapping-cross-season-signed.yml | 1 | 1 | 0 |
| prealpha-native-season-api.yml | 0 | 0 | 0 |
| prealpha-native-sporting-profile.yml | 0 | 0 | 0 |
| prealpha-native-tour-api.yml | 0 | 0 | 0 |
| prealpha-native-tour-browser.yml | 4 | 3 | 0 |
| prealpha-native-two-editions-restart.yml | 0 | 0 | 0 |
| prealpha-native-two-signed-seasons.yml | 1 | 1 | 0 |
| prealpha-real-cyclic-tie-browser.yml | 1 | 1 | 0 |
| prealpha-saved-group-edition-browser.yml | 1 | 1 | 0 |
| prealpha-saved-player-replay-browser.yml | 1 | 1 | 0 |
| prealpha-selected-append-browser.yml | 1 | 1 | 0 |
| prealpha-shell-browser.yml | 1 | 1 | 0 |
| prealpha-week2-ranking-integrity-browser.yml | 1 | 1 | 0 |
| saved-branch-export-browser.yml | 1 | 1 | 0 |
| saved-branch-import-preview-browser.yml | 1 | 1 | 0 |
| saved-revision-branch-review.yml | 1 | 1 | 0 |
| saved-v2-acceptance.yml | 1 | 1 | 0 |
| test-suite-gen2-slots-pilot.yml | 1 | 0 | 0 |
| test-suite-preflight.yml | 0 | 0 | 0 |
| test-suite-selector-audit.yml | 1 | 1 | 0 |
| test-suite-storage-fixture.yml | 1 | 1 | 0 |
| viewer-exact-player-comparison-browser.yml | 1 | 1 | 0 |
| viewer-saved-public-roster-browser.yml | 1 | 1 | 0 |
| w30-internal-acceptance.yml | 1 | 1 | 0 |
| windows-preview.yml | 2 | 2 | 0 |

### Suggested review groups

- **A — distribution bundle:** Windows preview, raw config and source packaging. First bounded change after owner approval.
- **B — historical/export/DB evidence:** Earth acceptance, historical Lab, Save/export/import, native Tour and calendar/internal acceptance. Trace actual produced file types and provenance before changing retention or upload mechanics; may include necessary reproducibility evidence. Prioritize payloads derived from unresolved real-world sources. Keep rights/security investigations and any sensitive evidence private.
- **C — synthetic FAX and other browser/simulation evidence:** verify that inputs are actually fictional/cleared, logs and outputs contain no private data, and only intended evidence ships. FAX label alone is insufficient.
- **D — CI transport and aggregate reports:** preserve exact collection/results/JUnit and expected schemas, metrics and hashes. CI artifacts downloaded by later jobs must not be blocked without an equivalent safe intra-run mechanism; if material cannot be safely made public, relocate that job group to authorized private/local execution instead of treating public artifacts as private.
- **E — minimal public telemetry:** allow only reviewed non-sensitive manifests and aggregate result counts, with minimum content and agreed retention. No raw source datasets, unreviewed full binary/DB archives, or credentials. Public workflow logs also need review.

The technical lead should reuse existing CI conventions rather than create a separate framework. A schema/file-extension filter is a helpful secondary control but cannot prove lawful content or replace source review.

## 2. Bounded next PR (A): gate Windows full ZIP publication

Preconditions: owner agrees to the interruption of convenient public ZIP downloads; confirm intended local/authorized private storage for permitted owner preview builds. No new external service or credential without approval.

- Inspect `.github/workflows/windows-preview.yml`, `tools/desktop/build_preview.py`, `tools/desktop/preview.spec`, and `docs/WINDOWS_PREVIEW.md`. Existing workflow builds and runs true frozen Windows acceptance before publishing a full folder and separate evidence archive. Preserve build, acceptance assertions, required checks and path filters.
- Minimum containment proposal: remove/disable the public full-folder upload step in that workflow; do not make a public manual-dispatch switch that merely bypasses clearance. Audit separate Windows evidence payload before publication; if uncleared, retain only approved summary or route privately. Keep other workflows unchanged in this first slice. Update Windows preview instructions honestly; do not silently make the existing public download path fail.
- Build the same internal bundle locally for authorized owner use if legally permitted. Preserve exact commit/build identity, dependency-lock fingerprints, config digests and startup/Save/restart acceptance. Do not delete tracked historical data, rewrite history, remove existing tests, or repair unrelated runtime behavior.
- Owner can later choose a separate private repository/storage or local self-hosted build process after checking actual access policy and cost; avoid handing credentials to untrusted PR workflows. A different repo must not be a public fork marketed as private storage. No automatic transfer of existing artifacts or data.
- Existing artifact cleanup is a separate decision: inventory preservation needs, expiry, backups and legal requirements. No blanket purge. Restrict additional publication promptly after owner approval; expired/downloaded copies cannot be recalled.

### Acceptance for PR (A)

1. Diff restricted to the publication step, directly related documentation and targeted validation. No changes to engine or historical package contents.
2. On final commit, verify the existing Windows build/acceptance gate really executes (not skipped or mocked); no public full-folder upload on PR, default-branch push or manual invocation, including failure paths. Inspect final job output/artifact listing and logs for only specifically approved safe evidence. Do not deliberately publish an uncleared bundle to test the guard.
3. Preserve exact package hashes/config immutability and existing restart tests on internal build; targeted tests from `tools/tests/test_desktop_preview.py` and `test_desktop_backup.py` when relevant, plus mandatory final-head checks. No full simulation reruns solely for this upload-only change.
4. Document how owner obtains a permitted local/private build, restrictions and remaining public-source exposure. No claim that all 50 workflows are remediated.

## 3. Subsequent slices (B/C/D): content boundary, not just file exclusion

Separate proposal after A and source-rights disposition. Keep one versioned clearance register under existing product compliance gate. Each published payload has exact source/commit, permitted audience/channel, file list + SHA256, scope-specific rights reference, review status and required notices. Deny unknown/blocked inputs by default. Hash inventories should not themselves include restricted data or private evidence contents. On public workflow runs, fail closed before upload if unapproved payload; retain only reviewed status/count outputs. Don't disrupt tests requiring exact input state by substituting fictitious results. Preserve engineering evidence in authorized environment and clearly distinguish public summary from full evidence.

For a future FAX-only released bundle: define positive reviewed allowlist of files rather than global tracked config copy, enforce safe path containment and no symlinks, verify actual dependency/license closure, reject unexpected files, unknown/uncleared data and alternate import/export leak paths. Recheck runtime assumptions for data catalogs, registry, seed files and config fingerprints; preserve existing full internal build path and Saved histories. Include actual portable launch/Save/restart and representative FAX compatibility tests against final bundle; verify excluded paths absent (not merely hidden from UI). FAX distribution still requires rights and owner release clearance. No activation committed here.

Public Git history already contains historical data. Separating future packaging and stopping public ZIP upload is a reduction in additional distribution, not a resolution of existing source publication. Determine actual original source permission and lawful collection/retention before moving any data or expanding historical research. Counsel and owner should choose approved handling; preserve required historical provenance and lawful recovery as appropriate. Replacing with independently permitted data or original fictional fixtures may be preferable to purchasing broad commercial rights during pre-alpha.

## 4. Review/merge status

At the previous head `44450789245ed9d1faf2a414bfe0caed568de559` before this documentation change, GitHub check listing showed docs-only quick check, changes and CodeScene successful; several runtime checks skipped, one CodeQL summary neutral and additional analysis jobs in progress. This is not a pass of all checks or evidence on the new head. The PR contains proposed policy and working drafts only; do not publish operative license or external release. Final-head checks, independent review and owner decision required. No manual jobs dispatched. Do not spend AI usage on repeatedly auditing the same static documentation; next meaningful step is owner choosing A followed by implementation, or independent reviewer resolving concrete remaining evidence.
