# Phase 11C: native confirmation validates its staged root without stock ORM

The reviewed native creation path writes exactly its unopened, parentless L5
root, validates it with a query-only read snapshot without installing a stock
sporting Mirror, verifies ownership/packages/World/Lifecycle/Health, rederives
the checkpoint, and checks SQLite integrity before the same atomic
no-overwrite publication. It rejects a remaining nonempty staging WAL. It
does not make the regular sporting Admin or live migration ORM-free.

A generated eight-player confirmation with SQLAlchemy, the stock DB package
and CalendarTourService imports explicitly blocked succeeded. The exact
unmodified normal baseline yielded byte-identical JSON and SQLite:
`80c697f4ba1ca2d5e9eceefc727cc842de6ae4fac15176ff53c87630b7b4066d`,
77,824 B. A baseline attempt with those same imports blocked refused.
The SQLite connection witness now requires each confirmation to open only
its own writable staging file and query-only readback, not a stock in-memory
database. No semantic audit, source binding or Live output was dropped.

Paired confirmation-only subprocesses on generated 256 players, same CPython
3.11.18/Linux/config and same exact reviewed fingerprint. Base
`644b2647855bdd23b2144d7f5d9702db2e15ef9c`, fresh ABBA/BAAB; excludes the one
preparatory Preview. All eight arms produced byte-identical JSON and SQLite.
Root `94b03d453ac6bae142d54d68aee490efeae8f922717b608e01dfd8b6bb23a964`,
SHA-256 `11308fbd5eda25e7a6b1b0ba0abf86593d28551eb10990c09dd6097a8d480d3f`,
208,896 B. No file size change.

| Median | Baseline | Pure staged confirmation |
|---|---:|---:|
| Wall | 3.7376 s | 2.1815 s |
| CPU | 3.7127 s | 2.1683 s |
| Peak subprocess RSS | 161,036 KiB | 118,588 KiB |

Scope only: around 42% less time and 26% less peak RSS for this measured
confirmation. Not an engine-wide CPU, startup, Save or gameplay benchmark.
Combine carefully with the separately proven FAX encoding-only boundary;
there should be one shared inert-frame primitive, not two sporting copies.

```bash
PYTHONPATH=src:. python -m tools.probe_gen2_native_create_confirm \
  --base EXACT_BASELINE_CHECKOUT --candidate EXACT_CANDIDATE_CHECKOUT \
  --temp-root PRIVATE_TEMP_ROOT --players 256
PYTHONPATH=src:. python -m pytest --import-mode=importlib -o addopts= -q \
  tests/experiment_gen2/test_native_creation_import_boundary.py \
  tests/api/test_gen2_native_creation.py tests/api/test_gen2_native_qmain_pilot.py
```

Final focused run on this implementation: 7 passed in 79.16 s, including
ordinary real Create/Save/Restore/replay and native Q/Main continuation as
well as the pure import and staging-WAL guards. An independent read-only
review found no blocking change to the publication or validation contract.
