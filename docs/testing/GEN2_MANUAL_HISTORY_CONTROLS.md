# Phase 10F native manual Saved controls

Manual exhibition careers can review and restore a reachable Saved revision in
place, or create a separate Branch from that revision. This is the opt-in manual
L5 route, not a change to the stock Admin, Viewer, Tour or RNG policy.

- A confirmed Restore appends a Saved revision, using the selected Saved state
  while retaining the previous Saved future. Its authenticated audit carries
  a pre-Restore safety checkpoint pointing at the exact old visible Saved
  revision and root. The checkpoint, revision and HEAD compare-and-swap commit
  in one SQLite transaction. Nothing is copied onto a different history store.
- A Fork uses the existing L5 branch-binding envelope internally. The new
  Branch's initial **Saved** head is exactly the selected revision and its
  root. The envelope records immediate source Branch provenance, including
  nested historical forks selecting a shared ancestor; it is not shown as a
  second Saved revision or checkpoint. Shared results and history are not
  duplicated. The initial Viewer Branch remains unchanged.
- Both operations require a clean draft, matching reviewed proof, and explicit
  approval. An identical request can recover its durable receipt after later
  writes or restart. Mismatched and foreign targets are refused. Each new
  branch or post-Restore path uses versioned roster commands, avoiding reuse
  of the fixed v1 exhibition ID. Historical v1 bytes and RNG inputs remain
  replayable as recorded.
- Saved list/detail are scope-based, oldest first, and do not read unsaved
  results into Saved. The public parent and sequence describe the visible
  Saved lineage, not internal alias headers. Match detail is scoped to the
  selected Branch's Saved/live state; a previously removed result can be
  inspected by opening a historical alternate Branch. This does not implement
  Fork from a dirty Working Draft, archive/delete, or Viewer reassignment.

## Reproduced evidence

On `310cd7f9f1a725fcf1c98ab70caf4e4c097191c3`, the real local HTTP/SQLite
tests in `tests/api/test_gen2_manual_saved_history.py` passed (2 in 32.82 s).
They cover confirmed Restore, repeated forks from inherited historical points,
actual matches and dirty journal recovery after a process restart, and child
and ancestor replay in fresh processes. Negative controls cover foreign
revisions, stale review, dirty draft, missing confirmation, wrong repeated
request, missing authenticated safety checkpoint and a same-name fork race
across two SQLite connections. DB integrity remained clean before the explicit
disposable missing-checkpoint test. The scope is a tiny synthetic roster.

A separate synthetic SQLite generated with exact pre-Phase 10F source
`f773910352d5a2ff9e6bb7f7b4610bde6ee1820c` was independently reopened
byte-equivalently. Pre-fork SQLite SHA-256:
`603765904487da927c9e35dbcbedb8f0510f6887dcffb82968d7d7bc9b2d2fb7`.
The actual v1 match Saved root remained
`16e22a3ebdaa4626ddfadad2adcf3fe98d5af9ed2ee8d3165fd51f7c65e5bf1f`
when inherited by a new Branch; a fresh-process independent replay verified
three original commands. This is raw SQLite compatibility, not authorization
to import a cross-engine archive.

`tests/api/test_gen2_manual_saved_history_portability.py` exercises the existing
`squash.reference.sqlite.v1` transport (1 passed in 27.82 s). A single clean
manual Branch exported after Restore was recovered with the original file
inaccessible, exact manifest receipt and independent replay verified, and a
real match and Save succeeded on the recovered copy. A second Branch then
made the same whole-store export fail its existing single-Branch gate, with
no archive published.

[#2207](https://github.com/Jasmetk0/squash-tour-beta/pull/2207) was verified
open at `a8342ebdf0dac2f6995e88d8529a8f95de7e8a61` on its separate private
recovery base. Its pack reader requires exact manifest engine/scope and
delegates SQLite recovery/replay to the existing transport. No alternate format,
managed registration/import authority or Drive integration was added.
Multi-Branch portable recovery would need complete branch-graph authentication
and collision/reservation/restart semantics in that existing ownership path;
do not weaken the gate or publish a GUI import action that bypasses it.
