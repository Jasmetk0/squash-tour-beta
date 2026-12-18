# Phase 11A: optional W1 projection without the stock SQLite mirror

This is a distinct experiment based on the verified W1-completion tree.
It is not combined with the separately verified W2 publication branch.
Default pilot and completion opens are unchanged.

`FaxW1PilotRuntime.open(..., without_stock_mirror=True)` and the matching
completion option admit the restricted W1 actions with the existing
authenticated Setup, World, Health, Entry and Draw authorities. They avoid
the transient Gen I-model SQLite mirror for those actions. The replacement
projection preserves the Signed Tournament Applications component and
reproduces the exact original first non-slot change: an absent Tour Entry
Trigger component becomes present and empty. It does not conflate an
originally absent component with a forged present-empty one. Unsupported
prospect/ranking inputs remain rejected by the narrow W1 projection; genuine
future transition or diagnostic SQL needs the original stock mirror and
validation.

## What was proven

- Engine commit `ed5378b4d76c4280b82a5a15b62065b125a7b262`.
- On the exact 1,000-player reviewed generated Stage-9 witness, explicitly
  set the opt-in flag and hard-disabled both stock mirror constructors.
  Previewed and Executed the original first reviewed adoption, then saved
  it. Reproduced the exact former physical revision 10 root
  `6601fcac731433416bc02b2e93eedeccc064706d67a8d7e5cabe7f1e8df3f262`,
  the entire header and referenced blobs. No games or policy changes.
  The signed source and reference input digests matched before/after;
  SQLite quick check passed. 38.726 s and 352,012 KiB process peak RSS for
  this unpaired correctness check.
- 34 focused tests passed on the same code, including strict missing/empty
  comparison, unsupported inputs, unchanged default and stock fallback.

This does **not** prove equivalent play and replay of all 86 matches under
the new optional projection, prove W2 without a mirror, or establish a
speedup. The fully played W1/W2 witnesses used the original narrow sporting
mirror. Do not combine the experiment before end-to-end equivalence evidence.
