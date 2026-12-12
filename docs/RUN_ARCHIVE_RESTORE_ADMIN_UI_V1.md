# Admin controls for confirmed Run recovery

This slice continues Draft PR #2055 at
`b17c4087b535f9454799883bd2b1a1c0c5cd4a6a`, with integration base
`buuk e3bddaf57ad44ecbe6836d25d87809dd7f4e63f9`.
Product authority is Master §24.2. The preceding head passed 449 critical
backend, 80 preflight and 327 frontend cases, both archive Chromium jobs,
Cross-Run Chromium, CodeQL and CodeScene. Those results are prior evidence;
new execution results belong to the exact final candidate and retained logs.

## Scope and controls

The import page now connects the five existing
[server-owned recovery endpoints](RUN_ARCHIVE_RESTORE_ADMIN_API_V1.md).
Preparing a new operation requires a verified full Saved Run archive and an
actual target conflict for that same Run ID. A matching display name alone
does not offer replacement or reveal the other Run's Saved history.

The existing [closed metadata profile](RUN_ARCHIVE_METADATA_RESTORE_V1.md)
remains unchanged. The separate
[same-original-match profile](RUN_ARCHIVE_STANDALONE_RESTORE_V1.md) accepts
supported Viewer Saved differences around an identical original standalone
match and unchanged ordinary Branch roster. The verified review supplies the
profile and its CS/EN scope text, including after reload without a File. Before
preparation the UI describes both available boundaries without claiming either
has passed. General sporting replacement, native, Task, legacy, checkpoint and
unknown state remain blocked. Eligibility never follows from an archive name.

The CS/EN controls provide:

1. explicit backup preparation and the sealed Saved comparison;
2. explicit refresh of a previously prepared review;
3. audit label, reason and a fresh replacement checkbox;
4. confirmation of the original reviewed state;
5. read-only return eligibility and separate explicit return consent;
6. exact manual retry of an unresolved command after reload or process restart;
7. explicit selection of locally retained completed operations for a later return.

The same-Run comparison comes from the independently restored original backup.
It describes the state that was prepared, not a silently refreshed live target.
Current blockers are separate. Missing comparison evidence is not displayed as
a match. The existing comparison component retains branch/revision pagination
and its three meanings: match, different and unknown.

A new replacement creates clean Drafts at the incoming Saved HEADs. Return
restores the original dirty Drafts and preferences. Neither operation performs
a new sporting simulation or automatically merges divergent histories.

## Durable intent and reload

The active compact record is versioned as
`admin_run_restore_pending.v1` and scoped by the actual configured API base.
It contains only preparation source identity, original review pins and compact
command/receipt evidence. Archive bytes, full comparisons and Saved histories
are not copied into browser storage.

A preparation request retains its nonce, target Run ID, exact source SHA-256
and size before upload. If the preparation response is lost, the page asks for
the original file and retries that same request. The client verifies actual
bytes and size; a matching filename is insufficient.

Before the first confirmation or return POST, the UI awaits a durable update
containing the complete original request. Every active-record change uses one
API-scoped exclusive [Web Lock](https://www.w3.org/TR/web-locks/). The short
synchronous section repeats the original-record comparison, retains previous
evidence, writes the active record and checks the written value. HTTP work runs
outside that lock. A second tab holding the old review therefore fails before
overwriting the first tab's pending command or sending another POST.

A failed storage write, changed active record or unavailable Web Locks capability
blocks the control write and POST; there is no non-atomic fallback. A successful
response is persisted together with its receipt before the unresolved request
is released. If receipt persistence fails, the already saved command remains
available for exact retry.

Reload treats three kinds of state differently:

- An unconfirmed review has no stored consent. The page requires an explicit
  refresh using its original pins and leaves the checkbox unchecked.
- A sent, unresolved replacement/return offers the original request for manual
  retry. It does not create another ID, time, reason, audit label or consent.
  A File and another review call are not prerequisites for this retry.
- A preparation without verified review pins retains its original nonce and
  source binding. It has a dedicated file selector for retry; unrelated
  archive/copy/import actions remain blocked while its outcome is uncertain.

Completed operations retain their original replacement receipt and pins,
allowing a later explicit return-preview. Starting another operation or selecting
a retained operation preserves completed evidence. Selecting an operation does
not send a command or grant consent. Unresolved commands cannot be replaced by
selecting another record.

Storage reads reject unknown versions, another API scope, extensions, oversized
records and inconsistent command/receipt bindings. Read failure is not treated
as an empty store and never silently discards an unresolved command.

## Shared action guards

The parent import page initializes its restore lock from durable state before
the first render. Synchronous references guard source selection, clear,
cold import, independent copy and existing-Run recovery. Disabled controls alone
are not the protection: a callback captured before a rerender still checks the
current activity and source epoch.

A source change invalidates unconfirmed comparison/consent. A confirmed pending
command retains its own original source and request. Successful replacement or
return invalidates the page's older import/copy authority, requiring another
explicit archive review for those actions. Other application pages remain
usable; the backend still performs current target, global lease and dependency
checks when a command executes.

## Rejection and uncertainty

The client preserves structured status, code, operation ID, publication evidence
and blockers. A malformed, mismatched or unexpected success does not release a
pending command. Requests have the existing 120-second bound, including body
reading, with no automatic command retry.

Definitive rejection handling uses the backend's known status/code combinations.
A preparation can fail after its backup has been published, for example when
the source is outside both closed profiles. Its compact rejected record retains
the original binding and publication observation. The UI can then offer another
explicit preparation without claiming that the old backup was deleted.

A verified incomplete-preparation conflict likewise retains its original
evidence. The server cannot complete that nonce by recapturing a different
target; a new preparation requires an explicit user action and a new nonce.
Network errors and uncertain publication do not automatically take that path.
For commands, only the existing known exact status/code/operation-ID combinations
release a definitively rejected request. This includes a verified HTTP 409
unsupported-profile rejection. A 503, another operation ID or malformed response
retains the same pending request; publication evidence is never DB rollback proof.

A historical successful receipt is evidence of that command. It does not assert
that the target has stayed unchanged since then. Return-preview obtains the
current eligibility, and the writer checks it again under its transaction.

## Verification and evidence limits

The focused frontend contracts explicitly mock the HTTP boundary. They exercise
closed DTOs, response/request binding, durable storage, stale consent, uncertain
responses, source epochs and coordination with the existing import/copy actions.
They are component/client evidence, not production database integration.

The existing full/custom archive browser gate retains all its earlier scenarios.
Its full case additionally reuses the already created metadata archive and
independent copy, without another simulated match. The new
`web/acceptance/run_archive_restore_browser.py` helper:

- creates a genuine newer target Save, dirty Draft and local preferences;
- verifies that prepare stores a complete unchanged target backup and that
  prepare/review/return-preview do not write target rows;
- reloads an unconfirmed review and requires fresh consent;
- opens a second real tab on that same review, holds the native storage lock,
  queues both explicit confirmations, then proves that only the first tab sends
  its command while the stale tab cannot overwrite its pending evidence;
- forwards each actual confirmation to the server, loses its real HTTP 201
  response, reloads the page, restarts the server process and retries the exact
  original JSON for both replacement and return;
- checks preserved changes to the independent Run, original Saved history,
  raw Draft/preferences and an actual Admin open after the return restart;
- checks unchanged source archive and preparation files.

The returned dirty Draft is checked through real history readers and original
raw rows. It is not cleaned or saved merely to pass the full-export clean-Draft
gate. Monotonic immutable nodes, spent identities and the allocator retain their
existing recovery contract.

The standalone-history job also reuses its original match and copies for the
same-match prepare/confirm/restart/return flow. It checks unchanged raw sporting
rows, actual stored replay under an empty global Viewer, the original dirty
Draft and unrelated post-review changes. A lost actual return response is
resolved by exact retry after process restart. See the dedicated profile
contract for the complete scenario.

The browser workflow watches the new owned API, client, panel and helper paths.
Its previous commands, timeouts, custom archive scenario and independent
shared-history job remain intact. Exact final-head logs determine PASS.
Broader Draft-skipped and internal release gates remain separate requirements.

## Retention and remaining boundaries

Local command and audit labels are retained in the same browser/API scope to
support recovery. Server backups remain in the configured private operation
root. This slice adds no external service, dependency, historical data or
third-party asset, and makes no external release claim.

This is not a cross-browser operation catalog or migration between desktop
installations. Automatic backup deletion and downloading backups remain outside
the existing API. Broader sporting/native replacement still needs its own
faithful adapter and recovery evidence before it may be enabled.
