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
--saved-head HEAD --source-content-hash HASH --root ROOT --command-file COMMAND.json`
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
