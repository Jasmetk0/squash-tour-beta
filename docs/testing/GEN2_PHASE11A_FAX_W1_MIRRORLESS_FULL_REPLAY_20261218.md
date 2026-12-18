# Phase 11A: Full cold read of the paired W1 pilot without the stock Mirror

On the reviewed **generated two-Edition W1** artifact, opened the sealed
Saved head in a new CPython 3.11.18 process with explicit
`without_stock_mirror=True`. Both L5 and L2 stock Mirror constructors were
instrumented to fail on any call. No Mirror was created. The store was
query-only; no SQLite changes, Draft, or sidecars were introduced.

- Exact source runtime `ed5378b4d76c4280b82a5a15b62065b125a7b262`.
  Verified no non-document path differences from the executed local checkout
  `dbc63318e2371f451f4d9456392d4658eceb4918`.
- Sealed input digest `d2f229f66bb9e54908567126f908a97b94a9f31e5ef29a0a58e718e5cd0ec537`
  and exact terminal head `saved-completion-confirm-2` /
  `b17f202fb43793c59a43827d405bc343dd4fad38f9dec8111188829a08a2143f`,
  sequence 21. Primary bytes and sidecar absence matched before and after.
- The strict cold open traversed nine setup revisions and **12 exact
  sporting commands**: eight scheduled slots, **86 distinct actual matches,
  4,577 rallies** and both confirmations. Saved state and replay matched.
- Cold read and assertions took **137.898 s**, single-process peak RSS
  **792,320 KiB**. There is no paired timing comparison for this full read,
  no proof of meeting a 120-second HTTP cap and no change to default Admin.

The previous first-Draw test verified one opt-in Preview/Execute/Save
without stock Mirror. This new check is read-only replay of already-Saved
sporting steps, not newly played live matches through a mirrorless writer.
No W2/W3 mirrorless runtime, reference FAX or whole-season claim.
