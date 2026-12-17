# Gen II stock migration planning boundary (candidate)

`python -m beta_engine.experiment_gen2.internal plan-migration SOURCE --run RUN`
reads a consistent SQLite backup of the stock Run using the existing stock
Saved revision authenticator. It publishes no destination, issues no commands
and never edits the original. The temporary source is disposable. The output
identifies the current persisted stock Viewer pointer (distinct from each
revision's historical snapshot of Viewer), actual owned Saved HEAD, content
hash, payload and sporting schema, draft status and structural blockers per
Branch. A fingerprint identifies exactly the returned advisory report; it is
not an authorization, a proof of full migration, or a token for later writes.
Every actual migration still rechecks its source at execution.

The currently supported scoped conversion is one directly owned clean native
v13 / Tour v5 Saved HEAD. Real stock native alternative Branches use
`native_fork_saved_root.v2` and an authenticated overlay of prior source
competition authority and their own suffix. It is not equivalent to a Gen II
ledger-only fork, which shares original sporting ownership. Their adapter
must preserve actual baseline source binding, derived lifecycle/Health,
historical match and ranking provenance, receipt/replay identity and distinct
fork commands. Inspecting the stock record does not imply L5 can decode it.
The existing migration entry point refuses that specific format before the
expensive L2 import. It continues to support a selected compatible Branch
irrespective of whether the current stock Viewer points elsewhere.

Full Run migration and Run-level Viewer staging/Save/recovery are explicitly
unsupported. No current Viewer pointer is invented in L5 from a historical
Saved payload. A future adapter must bind all eligible real stock Branch heads
(and record unsupported ones rather than discard them), then implement durable
selection, explicit staged draft and atomic Saved revision + audit and recovery
checkpoint. Do not mount a stock wire DTO before these semantics exist.

Acceptance uses one generated eight-player stock Run, a real stock native fork
through public preview/confirmation, staged and saved Viewer selection, actual
read-only source planning, incompatible-fork refusal before publication,
selected direct native migration and scoped real HTTP parity, and a negative
copy with corrupt Viewer pointer. No pre-migration history, full FAX/native
fork migration, browser, or release claim.

The dependency inventory of each actual stock native fork identifies its
immutable original Saved revision and complete component binding, fork
installation root, previous journal Saved heads, and current checkpoint,
tour, lifecycle and Health fingerprints. It resolves the historical
original source, not the current source Branch HEAD. Nested forks add
the recursive original source manifests and union exact dependency metadata
once per Saved revision. This is diagnostic metadata on the stable copy,
not a serialization of playable Gen II state or a migration transaction.
An additional generated eight-player test materially advances the source
and the fork after a nested fork binds their historical revisions.

## Physical input staging (not an operable Branch)
`stage-fork-inputs SOURCE TARGET --run RUN --branch BRANCH --saved-head HEAD
--source-content-hash HASH` authenticates a clean actual stock native fork
on a consistent disposable copy and atomically stages only that fork's bound
Saved inputs in the existing compressed content-addressed L5 blob store.
Long stock and native fork authority components are partitioned into frames
and referenced canonical elements/subcomponents; immutable parts can share
one stored digest. Every complete stock Saved envelope hash is checked.

The returned root must be retained independently; `inspect-fork-inputs TARGET
--run RUN --branch BRANCH --saved-head HEAD --source-content-hash HASH --root ROOT`
cold-reopens exact inputs, verifies their Saved hashes, dependency binding,
and reconstructs the original-vs-owned competition match evidence without
accessing stock SQLite. No normal L5 Branch, revision or Working Draft pointer
is installed, so normal serving, Save, replay, global Viewer and execution
remain unavailable. This is a staged input representation, not a complete
lineage export, new trust anchor or supported product migration. The existing
stock repository authenticity proof is required at capture. An independently
anchored root, not merely a self-rehashed bundle, is required on reopen.
The targeted synthetic fixture tests a real nested fork, independently advanced
ancestors, exact unchanged historical match ownership and content hashes,
source-independent cold read, and missing-source / wrong-root rejection.

Cold original v13/v5 sporting reads use their strict model parsers and compare
both scope/fingerprints, including the Tour's checkpoint fingerprint and clock.
Do not call the stock prevalidated-session shortcut outside that proof context.

## Read-only one-command preparation (no Gen II commit)
Staging v2 also binds the actual clean stock Working Draft version inside the
externally anchored root; old v1 input-only bundles remain readable but may not
prepare commands. `prepare-staged-fork DATABASE --run RUN --branch BRANCH
--saved-head HEAD --source-content-hash HASH --root ROOT --command-file COMMAND.json --report-file REPORT.json`
strictly decodes the original opening/world, source Tour/Health/lifecycle,
prospects, inherited command identities and current selected Run calendar
from the actual immutable Saved inputs. Only the single next-match action is
allowed. It uses the common deterministic native fork reducer, requires the
exact HEAD/checkpoint/Tour inputs and refuses completed branches, inherited
command identity collisions and stale confirmation inputs. This is a pure
preparation preview/result with candidate fingerprints and match hashes,
not explicit confirmation, draft update, Save, or a normal L5 Branch.
The acceptance independently runs stock HTTP preview/execute/Save on a
disposable oracle copy of the exact source, compares the full prepared
preview/result, entire sporting runtime fingerprint (before explicit confirmation appends its receipt and journal entry; the confirmed stock Tour/version is verified separately),
draft version and old/new match-owner/content hashes. The original source
and staged L5 file must remain byte-identical.


## Internal typed migration boundary and one confirmed Working Draft

The isolated native-fork draft experiment activates an explicitly selected
empty staged v2 copy, after authenticating the externally pinned input root and
exact stock Saved head, content hash, owner and clean draft version. A distinct
native authority header at migration sequence 1 preserves the stock HEAD ID;
it is not a new stock Saved revision or full ancestry import. Normal Gen II
Admin/ordinary L5 open, audit and lineage reject this authority. No product
routing, Save, Viewer, Restore or ordinary L5 write-gate change is granted.

The internal CLI `activate-native-fork-draft`, `execute-native-fork-draft`
and `inspect-native-fork-draft` use the exact Run, Branch, source HEAD,
source content hash and staged root. Execute additionally requires a reviewed
commit (same stock CalendarTourCommit, explicit confirmation and preview
fingerprint) and externally reviewed draft tail; inspect requires that tail too.
The draft inspect and execute commands and all native-chain commands also take
a required new `--report-file` destination. Use a private local directory.
The report file contains the same complete JSON, including potentially private
participant identities. CI should keep private reports out of logs and uploaded artifacts.
The first command is limited to next-match. Under BEGIN IMMEDIATE the writer
proves the exact header/HEAD, single-pointer boundary and actual empty draft,
uses the shared reducer and confirmation, appends one canonical hash-linked
journal row, and commits atomically. No Saved HEAD movement. Exact lost-response
retry returns the already confirmed result; a different request conflicts.
The cold reader re-runs sporting preparation and confirmation and compares
the complete result and runtime/Tour/checkpoint/match proofs; changing a row
and rehashing it does not establish sporting authority. The caller must retain
the returned tail, and the migration base still requires the external input
root. This is not a fully authenticated external backup mechanism.

Actual stock Execute selects inherited prospects while stock replay selects
the command Saved revision's prospects. This slice fails closed if those
validated prospect sources differ; changed-epoch support requires separate
stock-semantic evidence. No source reinterpretation or stock fix here.

The bounded synthetic acceptance extends the eight-player nested fork oracle:
two rollback injection points, ordinary-route rejection, exact real stock
HTTP Execute/Save parity, persisted Working Draft and fresh-process recovery,
stale/conflicting retry and rehashed journal/header rejection. The whole
selected input set is materialized on each reopen, so this is not FAX-scale
latency evidence; holding BEGIN IMMEDIATE during replay is a deliberate
bounded-first implementation, not a throughput design. Multi-command drafts,
atomic Saved revision plus audit and draft cleanup, recovery after actual
process crash, parallel writer stress, Restore, pre-migration ancestry export
and product HTTP routing remain separate obligations.


## First native Saved successor and independent replay

The next isolated internal acceptance extends this exact Working Draft to one
immutable Saved successor. `save-native-fork-draft` takes the external stock
input root/HEAD/hash and exact reviewed dirty tail/version/Tour fingerprint,
unchanged recorded Viewer, fresh revision and audit identities. It recomputes
the confirmed sporting event, constructs the full stock-compatible Saved
content with the existing stock canonical hash and original stock sequence
(source sequence + 1), separate from L5 migration-relative sequence 2. It
writes deduplicated physical parts, immutable confirmed step and audit blob;
an explicit native audit index, new revision, HEAD CAS and exact draft cleanup
are all in one BEGIN IMMEDIATE transaction. Save increments draft version again
and does not change sporting state. The audit timestamp is not part of the
deterministic event (the ID, kind, owner, Saved ID and payload are). The
unchanged Viewer is preserved, not reselected by this internal path.

`inspect-native-fork-saved` requires the original independently pinned input
root and the externally pinned new Saved HEAD/root. It reads the exact actual
migration/current header, re-runs the complete confirmed sporting command,
re-derives the stock-compatible Saved envelope, compares every split component
blob, confirmed step, audit payload/index and both header roots, and refuses
extra revisions/pointers/drafts. It uses no ordinary K-26 trusted flag, no
ordinary product serve, no writes on cold replay. The first candidate retains
all eight-player migration/draft negative proofs and adds real stock HTTP
Save identity/payload/content hash and audit parity, stale draft/Tour/tail/Viewer
rejection, transaction faults, actual process death before COMMIT, independent
fresh process Saved replay and forged header/audit rejection. Caller must retain
returned external Saved root. Lost Save response recovery is a separate concern.

This experiment supports exactly one post-migration Saved successor. Additional
commands on that successor, ordinary HTTP routing, Viewer edits, complete
pre-migration lineage, native Restore, scale/throughput and concurrent writer
stress remain separate. No migration of real user data is implied.


## First native Restore with actual stock draft identity

Input bundle v3 extends the same independently pinned clean v2 Saved proof with
the actual persistent stock draft ID, current unchanged active/writable Viewer
and absence of pending native task parents (production predicate on the
disposable stock copy). v1 remains read-only, v2 can still prepare and execute
the previous path but neither can invent a Restore draft ID. v3 intentionally
refuses an unavailable Viewer, mismatch between live/saved Viewer, or pending
native task; global Viewer/task migration is not implied.

The internal read-only Restore preflight pins the current first native Saved
successor and migration-base target, clean version, unchanged Viewer and root.
The explicit Restore appends a third typed immutable revision rather than a
pointer rewind. It retains the current Run calendar/horizon, uses the target
state, builds the full stock-compatible branch_restore Saved envelope, the
pre-restore safety checkpoint hash with actual stock draft_id/version, and the
audit. Their physical records/indexes, new Saved revision and HEAD CAS share
one transaction; the prior Saved successor and its confirmed fourth match
remain reachable and unmodified even when the restored target has three
matches. Cold replay independently re-executes the prior Saved step and
re-derives the exact restored envelope, safety checkpoint, audit and header
from externally pinned authorities. This internal path does not switch Viewer
or write a normal K-26 audited anchor.

The synthetic acceptance attempts the real production HTTP stock preflight
and Restore on its disposable oracle only, compares full restored content,
content/checkpoint hashes, version, audit and safety identity (deterministic
fields excluding wall-clock creation timestamps), tests stale/foreign
reviews, explicit confirmation, rollback and actual process death before
COMMIT, cold replay and forged header/checkpoint rejection. Prior v2
preparation stays executable. Scope limitation: one first Saved successor
and Restore to its pinned migration base only, no branch-wide product routing,
arbitrary/repeated descendants, cross-Viewer Restore, task migration, real
checkpoint/FAX scale or full pre-migration ancestry.


### Native continuation after Restore (internal candidate)

The dedicated native chain reader replays the pinned v3 input boundary,
first Save, Restore and every subsequent typed Save. A single confirmed
`next-match` may be staged against the independently pinned current Saved
HEAD/root and tail, then atomically Saved with its distinct audit event.
Restore's earlier Saved revision and safety checkpoint remain immutable.
The eight-player synthetic independent stock HTTP oracle exercises one
additional cycle after Restore, exact payload/hash/ sporting parity,
rollback and tamper rejection. Cold replay walks the complete chain and
is not a FAX performance result; arbitrary extra Restore, slot/week actions,
multi-command drafts and ordinary product HTTP authority remain out of scope.
No private checkpoint is uploaded; native typed headers continue to be
rejected by the ordinary L5 reader.

The generic v3 chain reader can now replay a same-owner migration-relative
sequence of typed Saves and Restores, rather than requiring a fixed first
Restore prefix. Restore resolves only an earlier reachable independently
replayed node, keeps current Run calendar/horizon and unchanged Viewer,
and appends a new checkpoint/audit with unique identities. A distinct
oracle step restores the earlier postmigration Save after the second Save.
Other ancestry outside the migration boundary and product HTTP remain out
of scope. Full replay is deliberately not a scaling or FAX claim.

A separate focused synthetic partial-slot candidate adds reviewed next-slot
batch continuation, preserving all earlier match ID/owner/hash identities
and requiring the exact new selected match set. Walkover-containing slots
are refused pending a distinct oracle; transition, broader actions and
multi-command dirty drafts remain out of scope. The dedicated workflow
runs only this new case, not the longer existing full lineage fixture.

A separate native week candidate adds reviewed result confirmation and ordinary
week transition through the same deterministic reducer and typed Save replay.
It preserves all prior accepted matches and requires exact one-week advance;
synthetic stock oracle compares rankings, Health, lifecycle, players, receipt,
and entire Saved envelope. Season transition remains a distinct native fork
contract, not implied by the ordinary week test.


### Scoped native fork API-only pilot
A separate explicit serve-native-fork entry point binds an already activated
v3 native fork to one loopback Run/Branch. Configure a locally generated random
32-byte hexadecimal capability via SQUASH_NATIVE_FORK_ADMIN_CAPABILITY in the
server environment, not in command line, repository, URL or logs. Supply the
externally retained source content hash/migration bundle root and exact current
Saved ID/root/draft tail; never derive trust anchors from the selected database.
The versioned contract lives at
/admin/runs/{run}/branches/{branch}/calendar-tour/native-fork.
Authenticate each request with the Bearer capability, inspect for a reviewed
snapshot, and send that snapshot in X-Gen2-Snapshot on preview, Execute, Save and
Restore preflight/confirmation. Preview/Execute retain the actual stock sporting
result contract; snapshot/Save/Restore are explicitly typed scoped receipts,
not the ordinary full Admin or Viewer wire DTO. No Viewer change, task or season transition. Save and Restore allocate fresh IDs
on the server; independent oracle translates these generated identities before
checking the canonical stock hash. No local browser mount, proxy/public
exposure, ordinary L5 decoder, shared/unreachable ancestor or pre-migration
history is implied. Local directory must be trusted; replace-file and stale
external writer checks require explicit reopen with externally retained pins.
This cold semantic replay pilot is not a FAX latency or release claim.


### Scoped native fork multi-command Working Draft candidate

The typed chain now accepts reviewed next-match/next-slot continuation against
the exact same immutable Saved HEAD and externally pinned pending tail. Each
confirmed step is independently replayed against the preceding derived runtime,
with the stock dirty-state gate on result/ordinary-week transitions. A single
Save consumes all ordered pending entries and binds the final input draft
version and Tour fingerprint. A multi-step header explicitly binds its ordered
confirmed-step digests and the final chain link; the original single-command
header format and cold replay remain unchanged. The local HTTP snapshot covers
the current tail/version; a prior snapshot may only recover the exact most
recent Execute result, not append a new command. Older receipt recovery,
lost Save/Restore response recovery and broader product inspection remain
separate. Generated stock HTTP parity, wrong-tail/forged-event rejection,
cold restart and a single immutable Save are the intended focused gates.


### Scoped common native-fork read projections candidate

The stock native fork and dedicated Gen II chain have different physical
verification paths. Only after each path independently authenticates its
Saved/draft context, the same pure read projection produces the full calendar
Tour inspection, current player detail, transition-readiness and exact
historical match replay DTO. Stock persistence and its existing routes remain
unchanged. The scoped loopback adapter offers these read-only endpoints below
its native-fork prefix; they cannot select another authority or infer external
pins. Historical replay retains the stock clean-Save requirement and reruns the
actual deterministic MatchEngine against the original or target match's
authenticated context. The separate synthetic actual HTTP oracle compares full
DTOs at clean, dirty, saved and cold-reopened positions (only independently
allocated Saved IDs and their derived fingerprint are translated). The test
proves read-only rows and rejects foreign scope/unknown player or match.
This is not a full Admin/Viewer/browser integration or a scale claim.


### Scoped common Save status candidate
Use the actual stock calendar_tour_save_status.v1 projection, including the
recorded exact dirty version/Tour fingerprint, after each physical reader has
independently authenticated its current context. The scoped adapter supports
the same read-only statuses not_saved, saved, superseded. The test deliberately
discards the Save response body and recovers status against the authenticated
still-running process; the next cold restart is explicitly pinned to the
separately retained new HEAD/root. A cold process with only the old external
position and an unreceived new root still refuses startup. Recovery from that
distinct crash window requires an externally retained intent and proof of
exactly its unique committed child, not trust in a local pointer.


### Externally retained native Save intent candidate
A separate explicitly reviewed Save path computes the exact future Saved ID
and root in a read-only authenticated transaction, using the existing canonical
builder and a hash-only sink. A caller-generated random nonce and exact
scoped snapshot derive distinct server-allocated revision/audit IDs; the caller
retains the old current HEAD/root/tail and proposed new HEAD/root before
confirming. The write repeats the runtime/draft review and checks the proposed
root transactionally before advancing the pointer. Thus a crash leaves either
the externally held old exact position (not committed) or the independently
precomputed exact future position (committed); neither may be inferred from a
local pointer. The targeted two-pending-command test kills actual server processes both before and
after SQLite COMMIT, without ever obtaining a post-commit receipt, verifies
rollback or exact planned new root, compares stock Saved payload/hash/audit
and proves no duplicate Save. Existing direct Save remains the preceding
pilot contract; equivalent Restore intent is a separate next concern.


### Externally retained native Restore intent candidate
Symmetric explicit Restore intent preflight independently verifies the current
clean head and earlier reachable owned target/root, unchanged Viewer and
persistent draft identity/version. The existing immutable Restore builder and
hash-only sink predict the exact new root, including the safety checkpoint and
audit from distinct nonce-derived server identities. The caller retains the
old and proposed new pins before commit. The write repeats the review and
transactionally requires the identical proposed root. The separate small stock
HTTP oracle compares the complete restored payload, stock content hash, audit
and safety checkpoint; actual process death before/after COMMIT must preserve
the old exact or precomputed new exact position without transport receipt.
No Viewer changes, pre-migration ancestry, actual FAX checkpoint or ordinary
Admin/browser integration is implied.


### Scoped native fork season boundary candidate

The existing shared sporting reducer now also accepts reviewed season-transition
through the dedicated Gen II chain and scoped HTTP dispatch. It must move exactly
one ordinal, preserve all accepted matches, and obey the same clean-Save and
season boundary blockers as stock. The separate four-week, generated eight-player
oracle starts after two completed four-player global-slot tournaments and a
prospect signed before the first Tour-week transition, due at the next season
boundary. The separate late first-source Save after historical Tour transitions
remains a recorded stock correctness concern. The oracle verifies
full stock preview/result, new population, lifecycle/health/ranking and complete
Saved payload at season 1 week 1, including cold reopening and read projections.
An ordinary transition at the last week and a season transition before the
last week remain rejected. No FAX season run, ordinary product routing or private
checkpoint is implied.


### Scoped native fork played/non-played slot evidence candidate

The typed chain now admits actual reviewed group walkovers through existing
next-match/next-slot dispatch. After authenticating all source and fork owners,
the shared reducer resolves the frozen slot. The chain verifies separate
immutable played and non-played ID sets, exact unchanged earlier evidence,
unchanged inherited owners, unique and disjoint identities, exact new owned
selection and player effects derived only from newly actually played matches.
The ordinary standalone staged-next-match pilot retains its prior limit.
No new withdrawal operation, rule invention, new Saved format, or ordinary
Admin routing is implied. Result confirmation and week transitions may not
change accepted W/O evidence. The generated real HTTP/SQLite oracle resolves
a signed withdrawal, single W/O, played remainder and mixed slot, checks
reverse resolution order, forged W/O receipt rejection and full Saved/cold
read parity; W/O must not enter MatchEngine replay. This is a focused candidate,
not full FAX acceptance.


### Scoped native fork group withdrawal authority candidate

The typed chain and local scoped HTTP adapter admit the already shared
stock group withdrawal command. Existing stock eligibility restrictions
remain in force (pure groups, zero Official group-win rewards, actual
prior play, unfinished group, one withdrawal per group). The chain binds
an exact new owner, source HEAD/checkpoint, command identity and signed
reason; prior withdrawal records, accepted played and W/O results, week,
physical players, lifecycle, Health, and other Tour authority cannot change.
All other reviewed commands must preserve withdrawal records.
The generated actual stock oracle stages a fork after real play in a
partially resolved frozen slot, signs a withdrawal, rejects invalid and
duplicate requests, reopens its confirmed draft pin, resolves the induced
W/O, and verifies complete stock Saved/reopen parity and forged-record
rejection. This remains a scoped pilot, not ordinary Admin routing or a
new eligibility/points policy.


### Initial absence epoch for a late first prospect-source Save (focused acceptance)

A Saved global v5 Tour may have actual history before the first explicitly
signed Run prospect source. Its earlier birth events used the existing
in-memory empty source identity, not a persisted v1 source spanning all
ordinals. The v3 source-epoch format stores exactly one explicit
null absence marker at ordinal zero and canonical immutable v1 snapshots
only from the first authenticated next ordinal onward. Reconstruct the
same historical empty-source fingerprint for that interval. First sources
before global authority retain v1; ordinary existing v2 epochs retain
their byte format; later append of v3 preserves the absence prefix.
Prior Saved component bytes must not change. The existing future-birth
and sibling-history checks apply to the first late addition as well.
A missing old source can extend only to the explicit absence epoch;
downgrade, forged/reordered marker, and retroactive birth are rejected.
Do not enable Restore of a pre-source Saved target that existing
shared-Run source checks already refuse. Native fork source-publication
remains unsupported. The separate generated four-week HTTP oracle signs after actual W2–W4
Tour transitions and six matches, preserves the old hashes, and proves
the next-season birth after migration through the scoped Gen II chain
and cold read. Focused source-epoch units and actual HTTP test passed in
[49848621212](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49848621212)
on exact diagnostic `31cb338bd4c5954549868c1c2a7752bab749385e`; the latter
took 364.32 s and preserved the six matches. This verifies the synthetic
late-first-source boundary, not the protected actual FAX W6 acceptance.


### Scoped Saved Viewer Tour projection (focused acceptance)

The stock Viewer and separately authenticated native Gen II chain now use
one read-only Saved Tour publication projection. The local scoped GET
`/viewer/runs/{run_id}/calendar-tour` supports the same historical ordinal
and DTO as stock; it authenticates the current HEAD/root and pending tail
but projects only the immutable Saved runtime. It refuses to publish a
foreign Viewer Branch, does not select or mutate Viewer, and retains the
existing loopback Host/Origin and capability boundary. The normal product
router and non-fork Gen II pilot remain unchanged.

[49850329917](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49850329917)
completed SUCCESS on exact diagnostic `208d932db870b70a3d9a3a694d559787d7eddc43`.
The real stock/Gen II S0W4→S1W1 HTTP test took 336.10 s, demonstrating
Saved ordinal 3 during a dirty transition, ordinal 4 only after Save,
historical equality, future/foreign/unauthorized rejection, cold reopen
and unchanged read rows/source inputs. The existing two-week stock Viewer
regression also passed. Ordinary product UI/selection and protected FAX W6
remain separate gates.

### Scoped Signed Viewer records, season summaries and Admin Saved career

The scoped Viewer records and season-summary projections share the stock
serializers. They use authenticated Saved lifecycle, sporting history and
prospect-source inputs, never a pending birth or live catalog. Viewer
selection is not modified; a foreign Viewer Branch is refused. The scoped
Admin career route `/players/{player_id}/career` likewise uses Saved history
but is Branch-scoped rather than Viewer-selected. A not-yet-born or unknown
player returns 404; an unauthenticated or invalid scope remains rejected.

Focused Signed Viewer diagnostic
[49858661933](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49858661933)
passed at `a502d1addc1487ccdb2864ea1405e44154798d1b` (non-workflow parent
`699cb0f784847e817413049757d6dbcbdad0b309`): actual S0W4→S1W1 stock parity,
six played matches, historical records/season and Saved-only publication.
Combined Admin career diagnostic
[49873312724](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49873312724)
passed at `cde41266290cec9fbcd69a7f02a16527b73bd53d` (non-workflow parent
`ff7349f7def3291a606bcffd3bfd2ad32cc624d4`): C++/syntax, existing career retirement contracts and the
actual eight-player S0W4→S1W1 HTTP test (293.74 s). This includes existing
player career history, newborn 404 before/during dirty and before birth,
post-Save exact stock DTO, cold reopen, authorization and immutable reads.
The scoped Admin is not the ordinary product Admin route.

### Transaction-scoped authenticated staging read reuse

The native continuation chain previously decoded and checked all staged
records twice in the same SQLite transaction. It now reuses the already
authenticated records in that transaction only. Each new transaction
independently authenticates staging and all lineage/identity checks remain.
[49871193274](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49871193274)
passed on diagnostic `25f3890e80dd32b99c6b170070189808e58fcc96` (source
`5a5f50bf56a95fc29ec54811293535181d0d92c6`), proving one physical staged
read in each of two independent transactions and existing six-match/four-
revision exact stock Save and replay parity. No paired speed percentage
or cross-transaction cache is claimed.

These independently verified code slices are combined in `ff7349f7def3291a606bcffd3bfd2ad32cc624d4`.
The delivery PR's exact-head standard CI remains a distinct gate. Full
ordinary product Admin/Viewer/browser integration, broader reports,
protected actual FAX W6 and owner-approved full acceptance remain open.
