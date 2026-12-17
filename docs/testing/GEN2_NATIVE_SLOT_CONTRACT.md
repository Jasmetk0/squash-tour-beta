# Gen II replacement evidence: native slot order and recovery

**Runtime baseline:** #2261 at `c2b20fa89d4e735b6bcf7beb8355287e9fc010e8`.
This experimental branch adds a smoke test and this note, not runtime changes,
workflow routing, release approval or permission to retire Gen I tests.

| Contract | Existing coverage to keep | Isolated native addition |
| --- | --- | --- |
| Simultaneous matches read one frozen input; actions cannot make valid results order-dependent | Shared `tests/domain/test_calendar_global_slot_contracts.py`; stock HTTP `tests/api/test_calendar_global_slots.py::test_batch_matches_reverse_order_save_and_engine_free_reads` | `test_native_slot_batch_and_reverse_match_order_have_same_sporting_outcome` compares batched semifinals with explicit reverse individual matches from one verified clean draw |
| Working Draft durability, retry and Save | Existing stock write/engine-free-read tests, migrated and bridge checks in `test_gen2_internal.py` / `test_gen2_native_fork_admin.py` | Real Gen II Admin processes; a normal process exit during the partial unsaved slot, exact retry without logical SQLite changes, conflict on changed payload and on stale Save, then explicit Save and another cold reopen |
| Ranked result and signed history | Shared BO5/result/points rules, existing `test_gen2_native_sporting.py` tournament, fork and Restore test | Independent, anchor-free audit for both command histories from the parentless root, plus exact accepted match bytes, published point rows, contributions and checkpoint parity |

Both arms create separate disposable SQLite copies of one generated native L5
career. The public built-in World configuration generates eight players from
a seed, and a checked-in miniature fictional Cup supplies the exact W52
edition configuration. The test does not download, migrate, or inspect a
protected career. It checks all three actually played matches including
rally, timeline and stamina evidence; the semifinal winners must feed the
final. A clean reopen uses the same saved projection. Two distinct sequences
of commands need not, and should not, share the same command receipts or
revision heads.

Keep the old stock test while stock projects, migration/retention duties,
or its warm engine-free reads are supported. That warm-path assertion,
historical Restore, migrated input or bridge fallback, full seasons, group
walkovers, W61 reference-scale performance, browser Viewer behavior and release
acceptance are **not** certified by this miniature experiment. Shared sporting
and domain tests must remain regardless of storage generation. A test solely
about the retired stock schema, an exact compatibility read, or explicit
Gen I fallback is separate from tests of shared behavior; remove none until the
coordinator signs off the supported recovery/migration boundary.

Independent exact-scope local command (locked CPython 3.11.18):

```sh
PYTHONPATH=src python -m pytest -o addopts= -q \
  tests/api/test_gen2_native_slot_order.py
```

## Follow-up: native Restore and re-signed continuation (HOLD)

`tests/api/gen2_native_restore_continuation_diagnostic.py` takes the same
public, generated eight-player W52 Cup past a different boundary: publish,
Restore the original pointer back to the authenticated W3 draw, exit the
process, re-review the same four logical operations and publish W4 again.
It is deliberately **not** in default pytest/CI discovery and is expected
to fail on runtime `c2b20fa89d4e735b6bcf7beb8355287e9fc010e8` at the final
player-roster comparison. No skip/xfail changes this diagnostic's signal.

```sh
PYTHONPATH=src python -m pytest -o addopts= -q --tb=short \
  tests/api/gen2_native_restore_continuation_diagnostic.py -k reproduces_owned_publication
```

This path exercises a real loopback Gen II Admin process and native L5
SQLite. Fixed synthetic IDs replace only the test process's receipt UUID
factory so the previously observed pair of valid histories is reproducible.
Different IDs still bind each signed action and revision normally. No private
career, migration/fallback, reference FAX or ordinary browser is involved.

* A real alternate Saved pointer with the same sporting owner is still
  outside the original branch's lineage. Its revision cannot be previewed
  or executed as a Restore target, and its own pointer never moves. After
  Restore/reopen, both the old Restore review and old Execute request
  fail without logical SQLite mutation. The actual restored draw matches
  the earlier owned sporting state exactly.
* Both authentic result histories are independently re-executed from the
  parentless native root, without a verification anchor. The pre-Restore
  audit covers 10 commands/8 revisions; the second covers 14 commands/13
  revisions, including the original publication and the Restore edge.
  The original published revision remains reachable and unchanged.
* The same three matches retain their semantic results, including rally,
  timeline and stamina records, while separately signed receipt provenance
  changes. Rankings retain the same official places and points. This does
  **not** establish equality of the complete next-week sporting state.

The observed W4 `Positioning` for one generated player is **128 versus
129**. Caller seed 231, policy, completed roster and played counts are the
same. `src/beta_engine/api/gen2_admin.py` issues a new Restore/Save identity;
`_freeze_slot` in `domain/tournaments/calendar_global_slots.py` binds the
current played Saved head, and `continuation_anchor` in
`domain/players/calendar_continuation_match.py` signs that source and request.
`project_native_sporting_birth_advance` in
`domain/players/calendar_native_sporting_intake.py` then passes the full
checkpoint to `develop_and_recover` in
`domain/players/calendar_sporting_week.py`. The step salts its per-attribute
roll with that checkpoint fingerprint. The two rolls straddle the observed
**1098** threshold (**75782** and **353**, modulus 520000). The differing
attribute is real sporting data, not a hash or publication wrapper.

Do not infer a failure of exact-input determinism or remove receipt bindings:
both fully authenticated histories replay correctly. Master (PAQ-127) ties
reproducibility to the saved state, configuration/version, seed and command;
this pilot consumes different reviewed head/receipt inputs and does not
explicitly reseed Restore as an alternative. The remaining product question
is whether a Restore to the identical sporting state should insulate weekly
development randomness from its new administrative identity. That is a
separate acceptance decision; no runtime behavior or Gen I test was changed.
