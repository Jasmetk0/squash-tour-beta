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
