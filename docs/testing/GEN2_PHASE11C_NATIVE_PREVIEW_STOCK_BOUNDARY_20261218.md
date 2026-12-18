# Phase 11C: Native career Preview without stock execution imports

Exact runtime: `227d21888e34130bd6ee8dd673c8c59b30b02b03` over `09446d9dc1e5629b7545d7eceeba3932fbf9e29e`. The unconfirmed native creation path validates the same reviewed package and opening, but does not configure the stock runtime. The four stock executor class definitions have unchanged ASTs; only loading is deferred. Normal confirmed Create still configures the existing execution bridge. No change to signed schemas, RNG, persistence checks, coordinator branches, frontend or CI.

## Evidence

Use CPython 3.11.18 and the repository's existing dependencies:

```bash
PYTHONPATH=src:. python -m pytest -p no:cacheprovider \
  tests/experiment_gen2/test_native_creation_import_boundary.py \
  tests/api/test_gen2_native_creation.py \
  tests/api/test_gen2_native_qmain_pilot.py
```

5 passed in 120.01 s. The actual eight-player Preview ran with SQLAlchemy and legacy DB/service imports blocked, published no files, and preserved the review fingerprint. Confirmed native creation retained authenticated Save, Restore and independent replay in the existing tests. The Q/Main test retains the real execution path.

Cold-process paired order ABBA/BAAB (four per arm), same bundled eight-player request, no target writes. Old median 3.744 s, candidate 1.628 s. Identical review fingerprint `38a5867d319875b53ed745824d6f320d82a29fd1edf19a5b40c03452145df79e`. This is the complete small Preview call including interpreter imports, not confirmed Create latency, a reference FAX proof, or a full-Admin/API benchmark.

Review after the independent staged Fork cuts; leave the confirmed stock executor and its tests in place.
