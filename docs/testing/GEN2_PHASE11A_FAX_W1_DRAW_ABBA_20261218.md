# Phase 11A: narrower confirmed W1 Draw proof

Independent candidate `1f3a9fea1dab922681730a09a9aa188dd920b709`. It
removes duplicate full due-Draw checks inside one synchronous preparation
call; it does not persist a cache, reuse mutable authoritative models
across commands, bypass prior adopted bindings, or change the standalone
`plan_for` / ordinary stock migration and regular entry paths. The original
frozen source and Draw geometry are still derived exactly.

## Experiment

- A: unchanged `682351383539aab2a36524413506f671e648f043` engine.
- B: matching runtime source of `fd76c0289ce4a36d2593f8bebd82d470a1df1e5b`.
- Exact read-only, reviewed generated 1,000-player W1 witness after first
  Draw Save and before any match; sealed primary SHA-256
  `0374b85f8295dc4c60dac280dd1bbe49b39a43d4202d15937cf74ecde4fd7ee9`.
  Head `saved-pilot-0`, root
  `6601fcac731433416bc02b2e93eedeccc064706d67a8d7e5cabe7f1e8df3f262`.
- Opened each executable once outside timing with the same original
  in-memory projection. Sequential order **A B B A B A A B**, using
  the exact original second-Draw acceptance command each time. Measured
  candidate-input derivation and the ordinary Preview separately.
- All eight calls reproduced the exact stored original Preview fingerprint
  and byte-equivalent candidate inputs plus Preview wire
  (`55f807a03b0672ad34ef34689f89f1b8ac7f59af7fe2f66c6c1c3ccf06ecbeec`).
  No Saved writes, Drafts, new matches or change of source bytes.

| Median (four samples per arm; seconds) | A | B |
| --- | ---: | ---: |
| Candidate-input derivation wall | 3.922 | 2.404 |
| Preview wall | 4.661 | 3.169 |
| Measured combination wall | 8.656 | 5.337 |
| Measured combination CPU | 8.635 | 5.320 |

The combined median wall improved by **38.3%** on this exact second Draw.
That is not a game, Save, cold-open, overall season, or hosted CI speedup;
no RAM gain is claimed. Twenty-nine focused tests passed, including
freshness across calls and negative stale/foreign/dirty/tampered inputs,
exact plan and request bytes, and no removal of stock checks. The measured
Arm B is a separate branch, not in the primary W2/Restore proof.
