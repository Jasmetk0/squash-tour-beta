# Standalone-match Run archive copy v2

Implementation base: `buuk b23afeb8f98c57fa02907094b2f16fa046cfddc5`.
This extends unmerged PR #2055 after verified head
`887469b3614c085cf1c6f49a7a595b3a14aee611`.
Product authority: Master §24.2. The public action remains the explicitly
reviewed [copy preview and confirmation](RUN_ARCHIVE_COPY_CONFIRMATION_V1.md).

## Complete supported history

The outer adapter `standalone_match_archive_copy.v2` accepts a complete Saved
Run with one original empty creation root, exactly one genuine
`authoritative_simulation` Save and any supported Viewer-selection Saves.
Every included ordinary Branch must reach that same root. Branches may share
only that empty initial revision; nonempty shared ancestry and materialized
sporting/native fork roots are rejected.

The match retains the exact sporting limits of
[standalone copy v1](RUN_ARCHIVE_STANDALONE_COPY_V1.md): two manually supplied
players, one completed `match_engine_v11` match in the original Week-1
`2000/2001` bootstrap, with its complete dependent state and original command
evidence. Its parent may be the initial root or an actual metadata-only Viewer
Save in the match Branch's reachable history.

A Viewer Save with sporting content must retain its complete parent's canonical
content unchanged. Before sporting content exists, the only permitted content
variation is the presence of the exact five empty Entry projections produced by
the real Save writer. Unknown fields, additional sporting changes, checkpoints,
partial archives and copied-source archives remain explicit errors. The service
never removes a Branch, revision or audit to make an unsupported archive fit.

Every noninitial Saved revision must retain its original Save audit. Branches
are equal alternatives; neither the creation Branch nor the match Branch gains
a privileged role.

## Viewer, activation and ownership

The current global Viewer, the Branch owning a Saved revision, and the Branch
selected for export are distinct references. The implementation preserves all
three according to their actual recorded meanings.

The new copy boundary uses current Run metadata from the source activation
witness, Branch metadata from the current Viewer, and content from that Viewer's
actual Saved HEAD. It is appended only to the Viewer Branch. Other Branch HEADs
retain their mapped original revisions. The selected export HEAD follows the
selected Branch and is not assumed to be the new boundary.

The production verification fixture makes these differences observable:

| Source state | Owned Saved history | Current Viewer | Selected export Branch |
| --- | --- | --- | --- |
| First export | A: initial and match; C: Viewer Save from shared initial | C, with empty Entry content | A |
| Second export | A: initial, match and Viewer Save; C unchanged; B still shares the initial | B, with empty content | A |

Both states come from one real match and ordinary public Branch/Save commands.
For the second export, A's Viewer-change summary records its own parent's
Viewer A, while its audit records the previous global Viewer C. These are
different legitimate facts; the verifier must not equate them.

The copied A history retains the match and replay. The copied B Viewer remains
empty even though the source Run activation revision was owned by A and
contained that match.

## Version and provenance compatibility

Metadata sources continue through `metadata_only_archive_copy.v1`. A source
with the original single Branch and initial-plus-match shape continues through
`standalone_match_archive_copy.v1`. Invalid sources in that original shape
cannot fall back to v2. Both previous builders and origin reconstructors are
unchanged.

The v2 adapter composes the unchanged v1 sporting-record transform. Therefore
its embedded historical simulation receipt deliberately remains
`authoritative_simulation_archive_copy_receipt.v1`, with record-transform
adapter `standalone_match_archive_copy.v1`, status `historical_archive_copy`
and `retryable=false`. The outer copy manifest and Admin preview use
`standalone_match_archive_copy.v2`. These versions describe different levels
of the conversion; neither is rewritten to impersonate a new live simulation.

The exact original result text and source request claim remain sealed evidence.
Declared owner-dependent references and hashes are recomputed by the existing
typed mapper; inner engine input, result and replay logs remain exact.
The complete canonical source is retained in the origin manifest. Verification
reconstructs the declared v2 source and reproduces every copied Saved/audit row.

Confirmation uses operation identity `standalone_archive_copy.v2`. The previous
metadata and standalone operation identities are unchanged. Existing explicit
consent, namespace recheck, atomic installation and durable retry contracts apply.

## Validation and verification

The candidate still passes the production isolated SQLite installer before any
target write. Live Saved reads verify the complete copied Run history.
Standalone/replay reads additionally select and compare the immutable match
baseline by its actual Branch owner. No successful origin proof is cached.
Within the repository's existing SQLite read scope, the pure expected-record
derivation may be reused for the exact complete boundary record, including its
manifest and timestamp. One serialized expectation is retained up to 16 MiB;
a larger one is recomputed. Current physical Saved rows, audits, membership
and boundary pairing are read and compared on every validation. Existing write
and savepoint invalidation still ends that scope's reuse. Tampering with a sibling
outside the requested Branch's ancestry must still invalidate the sealed group.

The focused positive API cases use both Saved v1 and materialized Saved v2
storage. They create both source states through HTTP, delete the source DB,
copy both states, and check read-only preview, all Branch/Saved/audit identities,
correct Viewer content and unchanged match replay. The lifecycle includes
exact confirmation retry, a new backend process, re-export, ordinary cold import
into a third database and reopen. The already-installed original Run remains
unchanged.

Negative cases cover unsupported source/history changes, nested copy origins,
complete-group tampering on unrelated owners, and a rehashed physical match
group while the current Viewer is empty. Failed reads leave the target database
unchanged. A regression compares the exact old v1 candidate bytes with the new
dispatcher's result using the same actual match fixture.

The existing archive browser workflow runs the CS/EN history scenario in a
separate parallel job. It creates one actual match for both history states,
removes the source database, cold-imports the original Run through HTTP, and
checks both copies and their shared restart. Its command has a 10-minute bound
within a 13-minute job. Phase timing is printed to the job log.
The original metadata, standalone v1, full and custom runner and its workflow
job remain unchanged. The additional scenarios are not appended to that
runner's fixed time budget.

Focused commands from the repository root:

~~~bash
PYTHONPATH=src GITHUB_EVENT_NAME=archive_copy_acceptance python -m pytest -q tests/application/test_run_archive_standalone_history_copy_proof.py tests/api/test_run_archive_standalone_history_copy_api.py tests/api/test_run_archive_standalone_history_copy_integrity.py
npm --prefix web test -- src/api/runArchiveCopyImport.test.ts src/pages/SavedRunArchiveCopyImport.test.tsx
PYTHONPATH=src BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 python web/acceptance/saved_run_archive_history_copy_browser.py --root work/standalone-history-copy-acceptance
~~~

These commands and scenarios are verification contracts. Only completed checks
for the exact final commit are execution evidence.

Broader sporting histories, native calendars, copied-source archives and
existing Branch Restore of copied Saved schemas remain separate work.
Replacing an existing Run still requires its own independently recoverable
complete target backup and archive/target-state-bound confirmation.
