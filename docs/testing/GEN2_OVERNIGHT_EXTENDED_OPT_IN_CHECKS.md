# Verified local optional attribute mode and extended Gen II checks

Exact tested source `cb0f38b7735547ea1ce1206b128d8d3b82a55200`, tree `421640f5e37e6daa846ba1cead97e78c170e7958`.
The only runtime option added by this candidate
is `SQUASH_GEN2_COLD_ATTRIBUTE_PAIRS=1`; omitted, zero or unknown
values leave it off. It is isolated from the default product integration.
The earlier 1.04 GiB W18 post-GET result belongs to the dedicated measured
experiment, not the newly wired option itself.

Two independent normal native cold reads of the actual synthetic S3 W1
with the explicit option 0 and 1 returned the same 2,323,269-byte complete
body (SHA `47f99956bcbccce8ab5cee9c3d98cbf4e17d159da9a0996499145210b64dcdec`)
and identical authenticated checkpoint/Tour fingerprints. No data
changed. The cold S3 window has one event, so this is not a latency or
retained-memory comparison. Safe flag/unit coverage remains separate.

The wider scoped Linux suite (`tests/experiment_gen2` plus
`tests/api/test_gen2_auto_deadline.py` and
`tests/api/test_gen2_auto_saved_receipt.py`, no marked long seasons)
first surfaced ten outdated synthetic direct-adoption stubs. Exact
non-opt-in baseline reproduced all ten failures. Only the test fixture
was brought to the live contract (explicit absent linked draft, no
wild-card entrants); the positive and nine refusal cases were preserved.
The module then passed all 62 cases. No production guard was changed.

After building the repository's optional C++17 CPython 3.11 writer
locally and passing its separate ABI/byte-conformance probe:
**378 passed, zero skipped/failed** in 307.22 s on GCC 14.2.0.
Verified binary SHA
`455d4fe45f167f2a1b0fbab91a5f5791190c6b5448e4460c606d51d96acc1332`.
The binary is not committed and the writer remains opt-in. Existing
SQLAlchemy deprecation warnings remain visible. No hosted runs and
this is not all backend tests.
