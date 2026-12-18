# Phase 11A: first actual WT-003 games after its earlier W1 Draw

The separately reviewed four-Edition, generated 1,000-player FAX Run
played the first W2 slot with **8 actual WT-003 matches**. WT-003 used its
same, exact W1 adoption rather than a new W2 Draw. Before that slot,
the stock reviewed WT-004 Draw was Previewed, Executed and explicitly
Saved at W2 cursor zero; it is for W3. An unsaved Draft cannot substitute
for this Save. WT-004 remained byte-identical and did not play in W2.

## Exact evidence

- Input signed W2 publication, root
  `24a908e7dd5cf0fa82cfc04f7785daf80b1371e817481b5987ae3073e42235ed`,
  primary SHA-256 `b14e2eb6d7bd641182575c10af8917e0af779636b43a70eb204a1d0a125649da`.
- WT-004 Draw Save `saved-four-w2-draw-wt004`, root
  `c7dad433017839e9fb47b60460715638283185508fb815fa1bb1960e6198d13a`.
- First real W2 slot Save `saved-four-w2-first-actual-slot-1` (sequence
  25), root `b0bab8491ed8d6813458079557a107318a8aa80d77b5525bfb7aa7264cea8b19`;
  primary 18,399,232 bytes, SHA-256
  `e89a25b6489c161cf25c331d95c9bf2c498228c1b9a333ed03183140236505e6`.
- All 23 prior signed headers preserved, SQLite integrity and foreign-key
  checks passed, no Draft. A new query-only process replayed nine setup
  revisions and **16 exact commands** without an anchor. It rebound the
  actual retained WT-003 W1 cursor-zero source and exact WT-004 W2 cursor-zero
  source; no input bytes changed.
- 29 focused authority and history controls passed. Total execution and
  independent replay **342.16 s**, not an HTTP latency or speedup claim.

The proved route is terminal after this first slot. Completing the rest
of WT-003 is a distinct proof, and no W3 play, default enablement, private
data movement, or actual FAX season acceptance is claimed.
