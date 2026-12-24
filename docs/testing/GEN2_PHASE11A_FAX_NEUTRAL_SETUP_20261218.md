# Experimental Gen II-L5 native FAX setup, without activation

`fax_neutral_setup.create_neutral_setup` creates an isolated native L5 SQLite
file with exactly one immutable, neutral Saved revision: name, own Run,
Timeline 1 as Viewer Branch, inert v1 time frame, empty components and clean
draft (no pending tail). It does not create population, Health, Entry,
Draw, rank, sporting checkpoint or competition authority.

`admit_reviewed_sources` is an explicit second Saved revision in the same
experimental schema. It requires the exact neutral HEAD revision/root,
plus the operator-confirmed Preview fingerprint from the same existing
copied opening-v87 gate. It saves the exact typed World and Calendar source
documents rather than rereading their live locations. The receipt binds
the requested opening, both documents, the parent and the Run/Branch.
The optimistic HEAD check is repeated under the SQLite writing transaction.
This is source admission into setup, not ordinary Run package adoption,
and does not accept a Finals plan.

Independent `replay_audit` on a fresh SQLite reader verifies both neutral
and source Saved revisions, revalidates canonical exact persisted documents,
re-derives the reviewed Preview (including the opening plan and points gate),
and checks the exact receipt and HEAD. The stored Preview fingerprint covers
`pre_alpha_fax_reference_preview.v1`, including its current point-review
recipe. Future point or timing review semantics must preserve that recipe
for this setup version or introduce separate versioned dispatch; a new
global default is not authority to reinterpret an old review. Integrity is via the ordinary L5
content roots, not an external signer. An authenticated setup does not prove
that a historical source or a future sporting result is official. This
test-only interface trusts its local source adapters and operator review;
it is not a new route or catalog entry.

No sporting L5 open, fork/restore action, pending tail or anchored replay
is supported for this experimental setup. The configured and empty v1
schemas and archived roots are not reinterpreted. A later sporting activation
would need its own reviewed replay step deriving and checking the bound
prestart history/publication/legal Entry and Draw receipts, lifecycle,
Health and W1 sporting projection. Do not copy approved receipt hashes from
another Run or assume the reviewed Calendar includes those proofs.

Focused local SQLite witness: both neutral and source Saves, independent
fresh-reader replay, exact first revision preserved, stale HEAD/foreign
Run/changed reviewed source no-ops, a true second-connection competing write,
rehashed-but-unsupported sporting state rejected, and standard sporting
runtime refuses activation. Existing native empty-ledger tests also passed.
Only generated fixture Calendar metadata was used (no 1,000-player simulation,
no archived FAX access, no remote work).

The focused matrix (four setup tests, five existing manual-ledger tests and
two existing configured-native API tests) passed in 45.06 s, 227,948 KiB
maximum child RSS, ~2 MiB test scratch. The final four setup tests passed
again (1.76 s) after adding a fresh-process check which blocks both the
stock ORM and sporting runtime during real read-only SQLite replay.

## Independent witness on the reviewed release-test source

On the exact `a1de8dc` engine, used the already verified copied World input
and test-points registry with the stock file-backed source builders. The
experiment created an empty L5 revision and saved a single, separately
verified source child for **9 World entities and 80 reviewed Calendar
Editions**. A fresh process with SQLAlchemy and stock database imports
blocked independently rebuilt the exact reviewed receipt, with SQLite
integrity/foreign keys green, no Draft and original inputs unchanged.
The two-stage witness took 1.49 s; it did not generate players, install a
sporting Package state, simulate, or approve any production FAX points.

## Third revision: explicit installation of reviewed World and Calendar

`install_reviewed_packages` now writes the owned `RunPackageState` as a
third experimental Saved revision. This step requires the exact reviewed
source HEAD and root, reuses both authenticated source documents without
adapter reads, and rebuilds the exact PackageState on independent replay.
It links the previous source review and keeps direct references to its
unchanged source documents. It still creates no sporting or player state.

Both existing first-two headers and receipts remain byte-identical.
Configured native v1 and this installation share one pure allocator.
Entity IDs always follow input order (World then Calendar here); only
explicit installation adds the stock version ordering by
`(package_id, source_version)`. Documents with entity references are not
installable by this bounded helper, even if a future resolver can prove them.

The formatter, SQLite store, and RUN/Branch identity checks are the existing
ones. A stale/foreign/wrong stage cannot append; failure after inserting
but before advancing the pointer rolls back the new revision and blobs.
Independent fresh-process read-only replay refuses a valid but different
PackageState order, even when the changed component has a valid fingerprint.

## Independent stock PackageState parity and earlier archive compatibility

On `efe8f56`, opened a byte-identical disposable copy of the two-stage
reviewed test FAX setup made on the preceding engine. The third Saved command
installed **90 exact World and Calendar entities** (including Calendar
metadata). The complete package state matched the independent stock Saved
package state after substituting only the new Run/Branch owner. The first
neutral and source-review revisions remained exactly equal to those stored
before installation. A fresh no-ORM process rebuilt all three Saved revisions
exactly; SQLite checks passed, no Draft existed, and both input databases were
unchanged. This isolated proof took **1.67 s** and did not generate players.
The focused installation, manual ledger and configured-native suite passed
15 tests in 43.07 s. Fresh-process replay is the positive proof; a separate
control rejects a rehashed but different PackageState during replay.

The preceding exact neutral/source engine `4a3831a` (published as `fd402d4`)
also replayed **45/45 actual commands over 26 successor revisions** from the
archived v4 FAX origin to its signed W6 head, independently and without an
anchor (181.020 s, source unchanged). This is evidence for old archive
compatibility of the earlier neutral/source engine; it is not replay of the
newly installed W1 package state as sport.
## Fourth revision: v87 InitialWorld and initial Lifecycle only

`generate_reviewed_population` binds to the exact Installed Packages revision
and content root. The command ID is derived from that package-stage identity.
The generation seed and count are not caller inputs: they come from the
independently authenticated reviewed source receipt. The inert origin clock,
package/Run/Branch identity, and historical Turn Pro owner are verified by
the existing detached pool and reviewed v87 population algorithms.

The Saved revision adds only the stock-shaped InitialWorld and initial
Lifecycle components. No new Health, Entry/Draw history, ranking, Tour or
sporting checkpoint is emitted. Turn Pro evidence in the generated World
is the existing v87 bootstrap projection, not acceptance of an authored
historical timeline or a played season. Package admission and all earlier
Saved ancestry remain unchanged; ordinary sporting open is still blocked.

The existing pool Preview fingerprint includes the Python version. This
setup also records implementation/version in its receipt and checks those
before independently deriving exact World/Lifecycle bytes again. A runtime
mismatch or a drifted pinned v87 Turn Pro/lifecycle policy fails closed; no
new cross-platform or cross-Python replay guarantee is claimed.

A real local SQLite fixture generated 1,000 players from a synthetic authored
one-country World and the reviewed Calendar test shape. It preserved all three
prior headers, passed the strict InitialWorld reader and lifecycle coupling,
then independently re-derived the fourth Saved revision in a new read-only
process with stock ORM and the sporting runtime blocked. The wrong runtime
was refused before sampling. The 14-test setup/manual matrix passed in
12.71 s (169,924 KiB peak RSS, 2 MiB test scratch). The shared exact-quota
DTO extraction removes a hidden stock ORM import; existing Calendar/World
Preview and shared quota JSON Schemas match the previous source byte-for-byte.

Independent use of the already verified **reviewed 80-Edition test
World/Calendar fixture** populated the persisted three-stage Run with
**1,000 players, including 893 professionals**. A separate cold process
replayed all three setup actions in 6.03 s with stock persistence imports
blocked. The earlier neutral/source/Package headers remained exact, with no
Health, sporting checkpoint or working tail. Original test inputs and the
successfully reopened copy remained byte-identical across the check.
This is the reviewed test fixture, not an official product FAX Run.

## Fifth revision: reviewed W1 prestart History and timing bindings

The operator supplies the typed Entry tuning and one typed review per
opening Edition. `prepare_prestart_review_fingerprint` commits to the complete
canonical `fax_setup_prestart_review_inputs.v1` snapshot, including
`entry_tuning_snapshot.v1` and `fax_edition_timing_reviews.v1`. The explicit
`install_reviewed_prestart_history` call requires that exact configuration
fingerprint and the exact population Saved revision/root. It detaches and
validates all inputs before persistence; replay never reads a live
configuration file. No default Entry or RNG policy changes.

The reviewed W1 v87 population and exact approved original source are bound
to the existing detached prestart History and Edition timing calculations.
This saves History records and historical binding metadata in the owned
PackageState only. Proposed decisions and known publication records are not
accepted application slots or verdict receipts. No WC assignment, Draw,
Health, live ranking, Tour, games, or activation is written. The W1 plan's
explicit v1 61/37/2000/50 clock is kept independent of mutable defaults;
no following/v5 mode is inferred.

The first four Saved revision envelopes remain exact. The new revision
commits only when its parent is still current and no pending Draft is present.
A fresh, read-only process reconstructed the entire five-revision setup with
stock ORM and sporting-runtime imports blocked. The same test refused a
valid but earlier PackageState wired to the final Saved revision without the
new History; matching physical hashes alone are insufficient.

Focused local fifth-stage SQLite batch: 6 tests in 28.85 s (231,608 KiB
peak RSS), including the generated 1,000-player setup, two timing bindings,
typed review/no-op controls and exact cold replay. The deliberately malformed
Pydantic input emitted its expected serialization warning. Fifteen existing
stock historical timing (real W61 HTTP Save/reopen/Fork), setup and manual
ledger controls passed in 11.83 s (277,720 KiB peak RSS, existing SQLAlchemy
warnings). No match, season, or hosted job was run. The separate real reviewed
source witness, if performed, is independent of this synthetic fixture.

## Sixth Saved revision: explicit, complete reviewed W1 Entry

`preview_reviewed_prestart_entry(store, *, run_id, branch_id, expected_head)`
pins the owned stage-five revision and root, verifies every predecessor,
and returns `fax_setup_prestart_entry_review.v1`. Its fingerprint covers
all three stock Entry evidence component shapes (decision slots, resolved
validation slots, and application submissions) and the owned PackageState
with exact Calendar validation audit metadata. It also binds the prior
History receipt, original Lifecycle digest and complete slot/verdict counts.
Preview writes nothing. `confirm_reviewed_prestart_entry` accepts the same
parameters and the exact `expected_review_fingerprint`; the action is
atomic and never accepts a caller-supplied partial component set.

The sixth revision reuses the historical Entry planner, existing canonical
component readers and stock Calendar audit transformation, not an
alternative Entry rule. Only the reviewed opening, no following plan, is
supported. No additional first-live-Entry step, Wild Card execution, Draw,
Health, runtime, Tour, games, or activation is authorized. The first five
revision envelopes are unchanged and independent replay rederives this
entire review without reading live tuning, ORM state or stock databases.

## Independent native Entry confirmation on the reviewed test source

On exact `3ddf0f6`, the 1,000-player native test fixture confirmed both
reviewed historical Entry slots and **758 exact verdicts and valid
submissions** from the previously Saved History. It rejected a wrong review
fingerprint without moving the branch. All five prior headers remained
exact; only the reviewed Calendar audit and three stock-shaped Saved Entry
components were installed. The unchanged FAX Draw input verifier accepted
all of them. A fresh no-ORM process re-derived the complete setup and exact
receipt, unchanged on disk; SQLite checks passed and no Draft, actual Draw,
Health, sporting state or match was written. End-to-end 54.90 s included
review, negative confirmation, valid Save and full cold replay, not an
isolated latency/speedup claim.

Independent read-only stock comparison: exact complete Archive Package
state/audit and all three component encodings match at separately signed
prefix/final Saves with 580 and 756 submissions. The existing Draw input
verification accepted each final projection and the source bytes were
unchanged. The focused generated sixth setup and 38 existing Entry lineage
tests passed. This does not claim that the old and new Run give the same
player decisions across different owners.

## Seventh and eighth revisions: reviewed Draw Package and fresh W1 Health

The exact complete Saved Entry authority now explicitly previews and writes
only the reviewed opening Draw Package. Its reviewed fingerprint binds the
canonical predecessor/root and exact gapless setup allocator high-water.
The existing strict Draw builder reproduces the original sporting geometry;
previously installed or changed sources, a foreign/stale head or incomplete
Entry are refused. Earlier Package rows including locally edited Calendar
bindings remain unchanged. This appends data; it does not execute Wild Cards,
adopt a Draw into a live Tour, schedule a match or make a Run playable.

The next explicit Preview/Confirm accepts only that exact reviewed Draw and
the owned W1 InitialWorld/Lifecycle. It uses the stock fresh Health request
and baseline serialization. Only `player_health_state` is added: sorted
player IDs with no injury, consequences, training, or match effects. No
existing records or defaults are overwritten. Each phase independently
replays prior Saved authority and its own exact components/receipt.

Independent actual opened test fixture: the new Draw stage appended **six
rows, 1,745 to 1,751 entities**, changed only Package state, preserved all
six prior revisions and passed a fresh no-ORM full replay (77.89 s). Then
Health initialized **1,000 identity-only profiles**, preserved all seven
prior revisions and passed a separate fresh no-ORM full replay (83.60 s).
Times cover Preview/Confirm plus complete replay, not an isolated operation
or a speedup. Input copies and fresh readbacks were byte-identical across
checks. Neither proof runs a game.

On the independent older signed stock Draw pair the same append recipe
matched the entire Package component: **1,737 to 1,743**, prior Calendar
and all existing rows exact. Five explicit source/owner/allocator/duplicate
or missing-Entry controls rejected invalid proposals. A separate generated
SQLite stage-seven test passed including stale/foreign/fork/Draft/review,
rehashed Package substitution, and fresh no-ORM replay (149.37 s). Its
reviewed test geometry, reserved Wild Cards and physical-round test points
were completed in the fixture only; no runtime validation was relaxed.

The compact Health witness passed in split checks: a real eighth SQLite Save,
strict wire-JSON reading of all 1,000 identities, a new-interpreter no-ORM
replay, and refusal of a rehashed record with its Health component missing.
A complete rerun of the compact test after correcting its fixture/JSON read
was in progress at this checkpoint. The independent reviewed test-source
Health proof above already passed on unchanged engine code.

## Ninth revision: exact W1 opening frame, still not playable by default

The new optional Saved child contains the independently rebuilt starting
L5 frame and coupled `FaxSportingRoot`/Tour, with zero matches, slots or
live results. It derives its own ID from the exact Health parent/root and
versioned setup scope, keeps the actual Health revision as the population
source, and binds the Tour's opening-frame owner to this new Saved child.
The existing L5 start encoder is shared; its old native and migration entry
points still select the same mirror and write the same sequence-one header
and transaction. The new rehearsal writes no stock mirror and is neither a
migration nor a default sporting open.

The actual reviewed test source with 1,000 players independently generated
and re-opened this exact frame: all eight earlier Saved headers unchanged,
zero events, exact parent/current root, exact query-only replay and no
Working Draft. Wrong review and stale head failed; ordinary sporting open
remained blocked; corruption of a nested physical checkpoint root was
rejected. The original verified Health source was unchanged. This test and
a separate clean reproduction confirmed the same frame root, not an actual
match. An eight-player configured-native control produced byte-identical
SQLite and original creation responses across the shared encoder extraction.
Independent experimental read/open/Draw adoption/Play remain distinct gates.

## Dormant W1 Draw launch gate

A prepared selector binds the two approved W1 Edition IDs to the exact
runtime-verified current Saved W1 frame, clock, Package and Draw fingerprint.
Persisted summary facts alone cannot grant that authority. It uses the
approved W1 feeder source and never falls through to the regular/migration
providers. The first Draw has to be adopted and Saved; the second is only
reviewed against the new authenticated head. A Draft adoption never counts
toward available Play. The default engine has not yet been wired to this
trust signal or permitted to open an experimental setup for games.

20 focused checks passed in 5.279 s, including actual strict FAX Draw
extraction for both W1 geometries, the two distinct Saved transitions, and
stale root, foreign branch, changed clock/Package/Draw/schedule or injected
facts refused. Existing regular/migrated controls remain green. Separately,
the final compact stage-eight generated Health test finished successfully
(218.72 s), including full round-trip and missing-baseline refusal.
