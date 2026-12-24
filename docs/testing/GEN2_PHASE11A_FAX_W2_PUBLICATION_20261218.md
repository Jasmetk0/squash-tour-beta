# Phase 11A: first Official weekly ranking from a natively created FAX test Run

This is a reviewed generated FAX release-test witness, separate from archived
FAX history, not evidence that the actual FAX calendar is fully playable. It
adds one explicit operation: the stock W1→W2 Week Transition after both
original Editions were played and confirmed. No new sporting, ranking or RNG
policy was introduced, and no W2 competitions are enabled by this mode.

## Exact chain

- Closed terminal W1 input: 1,000 players, 86 played matches, 4,577 rallies,
  both terminal confirmations. Saved revision 21 `saved-completion-confirm-2`;
  root `b17f202fb43793c59a43827d405bc343dd4fad38f9dec8111188829a08a2143f`;
  input SHA-256 `d2f229f66bb9e54908567126f908a97b94a9f31e5ef29a0a58e718e5cd0ec537`.
- On a disposable copy, `FaxW2PublicationRuntime.open` replayed the exact
  Saved W1 lineage. The ordinary `transition` Preview had no blockers,
  Execute used that exact Preview fingerprint, and an explicit Save wrote
  revision 22 `saved-phase11a-native-test-w2`. Root:
  `b21142421a8eff67b03f92830027d8c7720288be847717855c978d11b09bb3de`.
- The W2 Official ranking contains **893 ranked players**. The previously
  confirmed Editions contributed **36 and 52** results; no new competitive
  results were generated. Ranking fingerprint:
  `0f030aac8dbf210e9de9141f0af9ef92261fa809b2d8d67f22830d68bbd9a214`.
- W2 Health covers **1,000 players**; fingerprint
  `9fbc465ca62b86966f2220ac917b646fc38d17ee034c8197d84cb1e1820b50d3`.
  Prior ranking/lifecycle/Health and the complete W1 slot and result history
  were preserved, all 21 previous signed headers compared exact, no Working
  Draft remained, and SQLite integrity and foreign-key checks passed.

This mode is terminal by design. It does not admit a second command,
Restore, Fork, a new policy, a new W2 Draw or a change to the normal open
path. Existing stock checks for prospect, ranking and Health sources
still apply. Advancing W2 requires real reviewed authority for subsequent
Editions; do not infer a review from a calendar row.

Read-only inspection of the exact signed W2 Package and Tour identified
`FAX-ACCEPT-WT-003` as the sole currently due unadopted Edition in this
generated Run via the existing `missing_opening_editions` rule. Both W1
Editions are in closed history; the W2 current Edition window is empty.
This does not establish requirements for any other FAX reference/version.

## Cold independent proof

A new process using the read-only/query-only SQLite connection verified all
nine setup revisions and replayed all **13 exact commands**, including the
single W2 publication, without any anchor. It reproduced the terminal
Saved head/root exactly and checked closed-history blobs and the stock K-27
history. The generated W1 input digest stayed unchanged.

Final primary: **15,835,136 bytes**, SHA-256
`8ca1192e2e4d491291ce78d5921ff7e403da9f54e7609ef250e8530cfdfe086c`.
Admission, command Preview/Execute/Save, storage checks, and cold replay
together took **259.14 s**. This is not a request latency or a benchmark
speedup. Seventeen focused Linux policy, lineage and historical preservation
controls also passed; no hosted CI or Windows results are claimed.
