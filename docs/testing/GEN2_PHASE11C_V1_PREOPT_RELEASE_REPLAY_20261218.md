# Phase 11C: cross-release replay of pre-opt-in v1 matches

Have the actual pre-opt-in code `7615b038377cdc8179fe3ecef95b3f4b41b65df7`
create an eight-player synthetic native career through its unmodified default.
The old and new exact previews are equal and lack a weekly-RNG marker.
The old Admin plays a real three-match cup, confirms it, and publishes the
ranking. Then close the old process and open the exact existing file with
`f589d985105f6210f0395ae9a6a8ccaddf1ebd5a`. No v2 option is passed.

Candidate readback matched the complete old Saved state, all player summaries,
rankings and contributions, exact match evidence, and both fingerprints.
Independent anchor-free replay re-executed all 10 commands over seven
successors from the original genesis, including all 145 recorded rallies.
Saved head `gen2-saved-e55c0b2d62844b8bab2ea3140fe1290e`, root
`ee40e66a72986e4170d4204c0ee20348ea4396bf69bb4df894911d163c9265fa`.
Original 471,040 B primary unchanged throughout candidate read and replay
(SHA-256 `995ce8be4c72f4f065877ee85a29b216d7d26bfd7d9789202e1fcdcf4ca61a1f`).
Elapsed 22.761 s on CPython 3.11.18/Linux. This is representative exact
compatibility on one true old runtime, not a claim for every legacy save.

```bash
PYTHONPATH=src:. PYTHONHASHSEED=0 python -m tests.api.gen2_weekly_rng_v1_release_replay \
  --base EXACT_PREOPT_CHECKOUT --candidate EXACT_CANDIDATE_CHECKOUT \
  --output NEW_PRIVATE_PROOF_DIRECTORY
```

The checkouts share the pinned config tree, and the script is launched from
the candidate repository so relative test fixtures resolve to this tree.
