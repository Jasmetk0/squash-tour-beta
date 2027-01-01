# Independent continuation check

Run from the pristine I1 worktree with the same Python environment as fixture
creation. Set `U` to the absolute path of this experiment, `D` to a private
directory of closed generated fixtures, and `A`, `B` to separate stock SQLite
files rebuilt by the two laboratory decoders for that calendar.

```sh
export PYTHONPATH="$U:$PWD/src:$PWD"
python -m pytest -q "$U/test_oracle.py"
python "$U/oracle.py" "$D/w61.sqlite" "$A" "$B"
# Repeat with the W52 fixture and its own reconstructed files.
```

A single candidate emits a JSON object. Multiple candidates emit an array in
argument order, reusing one baseline leg. Errors fail the entire invocation.
Only use the small synthetic X fixtures from `fixtures.py`. Inputs must be
closed, exclusive, sidecar-free I1 databases with no draft and with zlib
bodies. The comparison caps SQLite values and inflated objects at 16 MiB.
X's fixed branches, revision identifiers, slot sizes and complete longest
lineage are test preconditions. Production careers and Portable archives fall
outside this adapter's scope.

* Independently of the experimental codecs, check SQLite integrity, exact I1
  schema and typed table contents in primary-key order. This includes index
  locators, revision headers, roots and referenced or unreferenced blobs.
  Preflight each zlib stream, authenticate via the I1 stock reader, require
  strict UTF-8 and compare canonical bytes directly. The `repacked` counter
  reports distinct compressed envelopes with identical canonical bytes.
  SQLite page layout and implicit rowids can vary.
* Compare inputs before continuation. Copy each input into a temporary directory
  and run the stock engine on the copy in a fresh interpreter. Replay from the
  root of the longest lineage, require coverage of all X revisions and audit
  each saved checkpoint. Fork the published branch, Restore to qualification
  (W52) or draw (W61), preview and execute one complete slot, then Save.
  Reopen and compare all new match details in both batch and individual order,
  including rally, timeline and stamina evidence. Audit the new checkpoint,
  replay the new branch from root and check every sibling head.
* Compare full temporary trace records byte by byte, including return values,
  checkpoint and tour models, slot results and ordered detailed matches.
  Check reconstructed logical database contents again. Require exactly one
  new branch and three new revisions. Only aggregate counts, saved root and
  trace fingerprint leave the comparison. Private traces are temporary and
  must stay out of version control. Input SHA-256 values are rechecked on exit.

This follows the small scenarios from X at `5d4b5d905` and the ordered trace
and independent process approach from Y2 at `43e940ba3`. Neither the
experimental encoding nor an encoder-produced digest is an oracle. Stock
engine errors shared by both arms can still pass a differential comparison.
The focused unit tests use miniature SQL fixtures and deliberate mismatches.
A real Replay result requires the separate CLI run above.
