# Phase 11B: Read-only FAX activation preflight

Use the existing pinned local pilot audit entry point with `--activation-sources WORLD_SHA256 CALENDAR_SHA256` in a four-Edition mode. Supply the primary SQLite SHA-256, exact Run and Branch, exact Saved revision and signed root, and independent reviewed document hashes. No newly supplied sources or historical substitutes are needed or used. The result uses the separate `phase11b-fax-activation-preflight.v1` schema.

The preflight checks the disposable closed copy, exact supported pilot milestone, signed ancestry, absent draft, explicit receipt source digests, and independently replays the setup prefix. It does not replay sporting steps or certify post-W3 source authority. It is not a loader, does not register a career and always reports activation disallowed: the ordinary Managed successor writer and Restore path do not support this schema. A terminal W3 report also explicitly records that authenticated successor inputs are not verified; earlier checkpoints are not complete W3 authority. To verify actual W3 sporting replay use the original audit without this flag. No source was guessed or transferred.

Reproduce on Python 3.11.18:
`PYTHONPATH=src:. python -m pytest -o addopts= -q tests/tools/test_audit_gen2_fax_saved_pilot.py tests/experiment_gen2/test_fax_neutral_setup.py tests/experiment_gen2/test_fax_managed_admission_boundary.py`
34 passed in 4.42 s, including actual signed setup acceptance as structurally verified but not activated, wrong reviewed document and stale head rejects, zero audit writes and byte-identical source file. The terminal 42-revision artifact was not physically present in the current environment and was not retrieved. No ordinary writable FAX, W4 or browser acceptance is claimed.
