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
