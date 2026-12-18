# Phase 11A: experimental native FAX Restore of the exact prior W1

This is a bounded rollback witness in the reviewed generated Gen II test
Run. It does not enable continued play, branching, a Viewer/API route, a
policy change, or a Restore of private/archival FAX data.

The separate `restore_fax_w2_to_w1` operation requires explicit current
W2 and target W1 IDs **and** roots. It only accepts the current verified
publication at revision 22 and its own exact completed W1 parent at
revision 21. It replays the original history before using the existing
branch writer lock and checks (same-file identity, expected current
pointer, no Working Draft, unchanged SQLite data-version). It atomically
appends a zero-step Restore envelope as revision 23. The copied state
components and summaries preserve exact original W1 encoding; the parent
of the new revision is the real previous W2. There is no pointer rewind
or attempt to re-seed history.

## Actual saved restoration

- Source W2: `saved-phase11a-native-test-w2`, root
  `b21142421a8eff67b03f92830027d8c7720288be847717855c978d11b09bb3de`,
  pinned primary SHA-256
  `8ca1192e2e4d491291ce78d5921ff7e403da9f54e7609ef250e8530cfdfe086c`.
- Target W1: `saved-completion-confirm-2`, root
  `b17f202fb43793c59a43827d405bc343dd4fad38f9dec8111188829a08a2143f`.
- Saved Restore: `saved-phase11a-native-test-restored-w1`, root
  `1fe0edf84dc989ddc210647e50ea1059e04c36a2dd898938500b9f43fd0caafc`.
  All 22 previous signed headers (including the original W2 publication)
  matched exactly. The new `top`, components (including Lifecycle and
  Health), summary, Tour and checkpoint fingerprints matched the
  authenticated W1 target as-is. The restored revision recorded no
  sporting step. No Draft remained and SQLite integrity/FK checks passed.
- Together with the previous W2 controls, 22 focused tests passed.
  Includes forced failure at pointer publication (entire insert rolled
  back), dirty or stale/foreign inputs, replayed IDs, terminal-lineage
  enforcement and rejection of altered freshly hashed Restore headers.
  Compact transaction fixtures do not pretend to re-execute FAX sport.

## Cold independent proof

A new process using SQLite mode=ro/query_only verified the nine setup
revisions, replayed all 13 original sport/administration commands
(including the archived W2 publication), and rechecked the exact terminal
Restore envelope with no anchor. The restored Tour and sporting checkpoint
were the original completed W1:
`325a7ae89e0870f2c49778ca656e9d9f11cfff684f6fa118cb921a95312d72ee` and
`647ba90bde237e7d0d66248cffc8f4a17e5ca52a33fa47da0710aaed362fb29d`.
The original W2 input bytes stayed unchanged. Final primary 15,839,232
bytes, SHA-256 `cc8f69f90ced409b0d7c1e969b76aba12bb018a82b6d99c8769c28ab2002962c`.
Admission, rollback write, SQLite checks and the fresh-process replay
together took 282.39 s. This is not a request latency or a speed claim.

This test proves the restorable state and the unchanged saved history, not
that this experimental career can resume play or that Restore has a
semantic RNG invariant. The separate historical v1 divergence witness
still applies; no RNG policy was changed.
