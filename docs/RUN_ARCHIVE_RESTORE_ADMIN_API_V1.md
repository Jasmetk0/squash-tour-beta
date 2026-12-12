# Server-owned Admin Run recovery operations

Base: archive head `e7e0560f8954f83bca9d9eb235f84a2fd0e2a49f` in Draft
PR #2055, originally integrated with `buuk 68b5da690a168493edf48e617c9918ead5cf940f`.
This candidate also incorporates `buuk e3bddaf57ad44ecbe6836d25d87809dd7f4e63f9`:
calendar/history acceptance tooling from #2099/#2104 is preserved unchanged.
Product authority is Master §24.2. Final-head execution evidence belongs to the
PR checks; an earlier green head does not establish this candidate's result.

## Implemented boundary

The Admin HTTP API composes the existing complete SQLite backup preparation,
independent restore verification and explicitly confirmed Run replacement/return.
The [closed metadata profile](RUN_ARCHIVE_METADATA_RESTORE_V1.md) is unchanged.
A separate [same-original-match profile](RUN_ARCHIVE_STANDALONE_RESTORE_V1.md)
retains the identical original standalone match and complete ordinary Branch
roster while allowing supported later Viewer Saved history to differ. Both
recorded Saved storage formats are retained. General sporting replacement,
native, Task, legacy, checkpoint and unknown state remain blocked.

The server selects the profile from the verified archive and binds it into the
existing closed review and external consent hash. No request accepts a profile
selector; original metadata hashes, routes, operation records and request schemas
remain unchanged. The CS/EN panel displays the verified scope after preparation
and reload. See the same-match contract for physical runtime and restart proof.

The existing archive import/copy preview is unchanged. Preparing recovery is a
separate explicit action because it writes evidence to the server's filesystem.
Preparation, review and return-preview never write to the target database.
First replacement and return retain their original transaction, immutable-ID
reservation, global-lease, stale-target, audit and receipt guarantees.

The [CS/EN restoration controls](RUN_ARCHIVE_RESTORE_ADMIN_UI_V1.md) now consume
this API with durable pending commands and a real replacement/return browser
scenario. Existing comparison, copy and non-colliding cold import remain
available. Runtime PASS belongs to the exact final candidate's checks.

## Opaque operation storage

The server derives the default root from the database actually opened by the
repository (`PRAGMA database_list`, `main`): for `/data/engine.db`, it is
`/data/engine.db.run-restore-operations`. The constructor and runtime dependency
do not inspect files or open the database. Resolution is lazy, after pure request
validation and, for commands, after the exact committed-receipt lookup.
File-backed SQLite is required for new preparations. A startup-only
`create_app(run_restore_operations_root=Path(...))` option may select another
existing-parent location; no HTTP field can set a path.

A preparation nonce is 1–128 ASCII characters matching
`[A-Za-z0-9][A-Za-z0-9._:-]*`. The operation ID is the lowercase SHA-256 of the
canonical `run_restore_operation_request.v1` schema plus that exact nonce.
The reserved request also binds the exact source archive digest and target Run ID.

Each private operation directory contains:

- `request.json`: the immutable nonce/source/target binding, published first;
- `preparation/`: the existing sealed source archive, manifest and independently
  recoverable whole-database SQLite backup, with no new files inside that bundle;
- `operation.json`: the original preparation fingerprint, reviewed UTC time and
  review fingerprint, published last after the preparation and dry-run review.

Records have strict closed canonical JSON schemas and a 16 KiB read limit.
Exclusive creation, symlink checks, owned-file identities, no-overwrite publication
and file/directory synchronization reuse the existing backup I/O boundary.
Unexpected entries, changed bindings and unsafe file types fail closed.
A directory-fsync limitation remains explicit in the store's publication evidence;
these checks do not claim a simulated test is a physical power-loss guarantee.

A repeated nonce with the same source and target reopens the original ready record
and independently reproduces its original review. It does not recapture a later
target or generate a new reviewed time. Changed source/target yields
`prepare_request_id_reused`. A previously reserved but incomplete operation yields
`operation_incomplete` and retains its evidence. A caller may explicitly start a
new preparation with a new nonce; no incomplete operation is silently overwritten.

Read/review performs no directory creation or repair. There is no automatic
retention cleanup and no backup download/static mount. Completed backups remain
available for return. Restart support is for the same installation, database and
configured root; migration between build-specific desktop default directories is
outside this slice.

## HTTP contract

All paths below are under `/admin/run-archives/restore`.

| Method and suffix | Input | Success |
| --- | --- | --- |
| `POST /prepare` | Raw archive bytes; exactly one `target_run_id` and `prepare_request_id` query field | 201 prepared review |
| `POST /operations/{operation_id}/review` | Original preparation and preview fingerprints | 200 reproduced review and current replacement blockers |
| `POST /operations/{operation_id}/confirm` | Original replacement consent fields | 201 original or newly committed replacement receipt |
| `POST /operations/{operation_id}/return-preview` | Original pins, replacement command ID and its recorded resulting fingerprint | 200 current return eligibility |
| `POST /operations/{operation_id}/return` | Original return consent fields | 201 original or newly committed return receipt |

The upload uses the existing raw-body transport and 128 MiB limit; no multipart
dependency is introduced. Control routes require `application/json` and at most
16 KiB. Duplicate JSON keys, nonfinite values, extra fields, coercions and duplicate
or unknown query fields are rejected. Control routes accept no query parameters.
No route accepts a filesystem path or client-selected backup locator.

Preparation/review responses have schema `admin_run_restore_preparation.v1`:

~~~json
{
  "schema_version": "admin_run_restore_preparation.v1",
  "operation_id": "<64 lowercase hex characters>",
  "prepare_request_id": "<original nonce>",
  "preparation_fingerprint": "<original SHA-256>",
  "preview": {
    "preview_fingerprint": "<original SHA-256>",
    "reviewed_at": "<original UTC YYYY-MM-DD HH:MM:SS>",
    "can_replace": true,
    "blockers": [],
    "same_run_comparison": {}
  }
}
~~~

The example abbreviates the existing preview; the actual response also contains
the exact archive/backup/target/candidate/return bindings, profile, preserved areas
and Draft outcome. `same_run_comparison` is produced by the existing authenticated
Branch/revision comparator from the independently restored original backup,
before the replacement dry run. It is not a later live-target comparison.
This additional human view does not change the closed core review or its hash.

Reopen uses exactly `preparation_fingerprint` and
`expected_preview_fingerprint`. Original evidence is independently reproduced;
current blockers can change without changing the original review pins.

Replacement confirmation requires exactly:

- `command_id`, `preparation_fingerprint`, `expected_preview_fingerprint`;
- `reviewed_at`, retained exactly from the original response;
- `explicit_confirmation: true`, `operator_label` and `audit_reason`.

Return confirmation has the same command, pins, explicit confirmation and audit
fields, and replaces `reviewed_at` with `replacement_command_id` and
`expected_current_fingerprint`. The current fingerprint is the parent's recorded
`after_fingerprint`, not an arbitrary newer state observed by the client.

HTTP command IDs must be `<operation_id>.<32 lowercase hex characters>`.
The parent replacement command uses the same operation prefix. This lexical
binding is checked before any receipt or filesystem read. It prevents a route
for one operation from replaying another operation's command without changing
the existing core request schema or historical receipt fingerprints.

Command responses have schema `admin_run_restore_result.v1`, the operation ID
and `result`, the unchanged closed core receipt. Exact retries return that same
historical result. The success status alone does not imply a new write.

## Read-only return eligibility

Return-preview requires the two original external pins, parent replacement
command ID and recorded post-replacement fingerprint. It validates the committed
parent against those pins, independently reproduces its sealed review and then
reads a fresh transaction containing the parent, current target and global gates.

Its `preview` has schema `run_existing_restore_return_preview.v1`,
`can_return`, explicit `blockers`, the unchanged expected fingerprint and a
separate observed `current_target_fingerprint`. Changed target state, an active
global writer lease, a consumed return, conflicting original Run name or required
identity blocks a new return. The name/identity/retained-reference preflight is
the same read-only helper used by the actual writer. Unrelated Run changes remain
preserved when those gates pass. Reading eligibility neither creates consent nor
renews the reviewed target fingerprint.

## Retry, uncertainty and client obligations

The exact command lookup occurs before resolving the operation store, opening a
backup or checking current target state. A successful response lost in transit
can therefore be resolved after restart, after later target changes, after return
or even after operation files are no longer available. A different audit, pin,
mode or time under the same command ID is rejected.

Before the Admin UI sends its first confirmation, it durably retains the exact
operation ID and complete immutable request. A retry sends those same bytes and
does not invent a new ID, audit label, reason or timestamp. Reopening an
unconfirmed review starts with unchecked consent. Discovery metadata and a
self-consistent stored hash never substitute for the original external pins.

Errors retain structured `code`, `message`, `operation_id`, `published` and
`blockers`. Invalid input is 400, an oversized request 413, wrong control media
type 415, a missing operation 404 and state/binding conflicts 409. Typed storage,
deadline and publication uncertainty is 503. `published` concerns filesystem
evidence that exists or may have been published; it is not proof of a DB commit
or of rollback. No error triggers automatic backup removal or a new command.

## Verification

Focused contracts use production HTTP/SQLite and the same genuine v1/v2 metadata
fixtures as the command layer. The main flow prepares, reviews, confirms, restarts,
retries, reviews return, returns and resolves original receipts after removing
the operation files. Additional contracts cover invalid/extra/duplicate control
fields, operation namespace binding, frozen original pins, stale target, unrelated
changes, foreign name conflicts and typed publication failure.

Filesystem contracts exercise exclusive nonce reservation, source/target reuse,
strict bounded records, file replacement/symlink/hard-link rejection, incomplete
and published-but-uncertain outcomes, owned cleanup and fresh-process reopen.
Actual execution results must be read from the exact published head.

~~~sh
python -m pytest tests/infrastructure/test_run_restore_operation_store.py tests/api/test_admin_run_restore_api.py --maxfail=1 --durations=20
python -m pytest tests/infrastructure/test_run_restore_replacement.py tests/api/test_run_restore_replacement_api.py tests/domain/test_run_restore_command_receipt.py --maxfail=1 --durations=20
~~~

The [UI acceptance contract](RUN_ARCHIVE_RESTORE_ADMIN_UI_V1.md) extends the
existing full archive Chromium flow with actual metadata replacement/return,
reload, exact retry and cold process restart. Existing custom, shared-history
and cross-Run acceptance remain compatibility evidence. The closed metadata
profile and broader release gates are unchanged. The independent standalone
history job now exercises same-match replacement and return over its existing
source, copies and real original replay.
