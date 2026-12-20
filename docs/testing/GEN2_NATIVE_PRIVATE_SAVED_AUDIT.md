# Private exact native Gen II Saved verification

Use this offline diagnostic on a **closed** copy of a reference career. Never
upload the database, private report, or identifiers into the public repository.
Obtain the expected SHA-256, Run, Branch, revision and Saved root from the
independently reviewed export / manifest rather than calculating an alleged
expected root from the untrusted database. A missing pin is not a successful
audit. There must be no WAL, SHM, journal or pending draft. Keep sufficient
temporary disk space for another primary-file copy.

```sh
PYTHONPATH=src:. python -m tools.audit_gen2_native_saved \
  --db /private/closed-reference.sqlite \
  --sha256 REVIEWED_FILE_SHA256 --run REVIEWED_RUN --branch REVIEWED_BRANCH \
  --revision REVIEWED_REVISION --root REVIEWED_ROOT
```

The default checks SQLite quick_check, authenticated parentless native L5
header ancestry and the selected checkpoint fingerprint re-derived from
complete events. It does **not** replay matches, revalidate every ranking,
establish completeness of a season, or authorize writing. It reports a
checkpoint-only scope. Append `--replay` to invoke the engine's existing
anchor-free sporting replay of the entire selected native lineage; this is
expensive. A replay result must start at the creation root, cover all revisions,
and reproduce the pinned head. Legacy, exhibition and special inert FAX setup
schemas are outside this tool's scope.

The original input is hashed before and after the operation, not opened by
SQLite, and never written. Only a disposable private copy is opened via
read-only inspection and query_only; neither an audit anchor nor a repair is
written. An error is a failed audit, not permission to repair the database.
