# Phase 11C: staged Fork and compatibility L2 read boundaries

## Staged Fork

Exact runtime `09446d9dc1e5629b7545d7eceeba3932fbf9e29e`, based on `557fdaa6`. Match evidence, InitialWorld, and Run prospect snapshots use the existing strict readers directly. Missing and malformed component cases reject or return absent as before with ORM imports forbidden. Full checkpoint, Health/Lifecycle chain and physical source authentication remain in place.

Pinned checkout, Linux CPython 3.11.18, disposable local SQLite:

```bash
PYTHONPATH=src:. python -m pytest -p no:cacheprovider \
  tests/experiment_gen2/test_native_fork_saved_component_boundary.py \
  tests/api/test_gen2_native_fork_staging.py
```

**4 passed in 928.02 s.** Existing integration test uses inherited and owned matches and verifies staged draft, Save, Restore, chain replay, and tamper rejection. This is a staged Fork test, not ordinary FAX browser acceptance. The elapsed time includes the integration fixture and is not an operation benchmark.

## Legacy L2 compatibility

Exact runtime `b51a459b4bbb4883acc76065d5341231ce73b542`, based on the separate [Preview evidence](GEN2_PHASE11C_NATIVE_PREVIEW_STOCK_BOUNDARY_20261218.md). Opening/draft acceptance imports five existing shared decoder primitives directly. Mirror, actual SQL writes, checkpoint and full history validation are unchanged. Common L5 already used those shared cold readers before this cut.

```bash
PYTHONPATH=src:. python -m pytest -p no:cacheprovider \
  tests/api/test_gen2_internal.py::test_internal_gen2_migration_play_replay_and_gen1_fallback \
  tests/api/test_gen2_branch_ownership.py::test_pointer_requires_its_own_saved_head
PYTHONPATH=src:. python -m pytest -p no:cacheprovider \
  tests/api/test_gen2_branch_ownership.py::test_clean_migration_and_branch_writes_preserve_competing_draft
```

**5 passed in 179.05 s**, and **1 passed in 96.26 s** on the exact runtime. Migration, HTTP play/Save/restart/replay and competing draft/owner checks remain green. Existing SQLAlchemy PoolEvents warnings remain. No throughput benchmark, new RNG, FAX configuration, CI, frontend, or merge.

Review staged Fork first, separate native Preview second, then the small L2 change if the compatibility route remains in the selected integration. No approval to retire the stock executor.
