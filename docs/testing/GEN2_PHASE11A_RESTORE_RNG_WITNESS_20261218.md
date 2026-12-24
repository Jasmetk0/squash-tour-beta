# Phase 11A: independent Restore continuation RNG diagnostic

Evidence on **verify/phase11a-restore-continuation-20261218**,
[3f194e94852fe0db5b8ca0355c617341876a522a](https://github.com/Jasmetk0/squash-tour-beta/commit/3f194e94852fe0db5b8ca0355c617341876a522a).
This is a documentation-only handoff. No selection in ordinary CI, no RNG
decision, no change to #2261 or #2262. Do not rerun this known-red proof simply
to recreate the evidence.

```bash
PYTHONPATH=src:. python -m pytest -o addopts= -q -p no:cacheprovider \
  tests/api/gen2_native_restore_continuation_diagnostic.py
```

Actual Linux/Python 3.11.18 run: **1 expected parity failure in 63.28 s**.
The test evolved a generated eight-player W52 branch, signed real cup matches,
restored the earlier draw, restarted, and replayed the same logical operations.
Both resulting histories passed independent genesis replay without a K-26
anchor: 10 steps / 8 revisions before Restore, 14 steps / 13 revisions after.
They agree on completed player state, seed 231, policy, weeks, played counts,
sporting match payloads and ranking points. Tested foreign Restore, stale
Restore and abandoned Execute retry were rejected; original revision
and sibling were preserved. No reference FAX data was used.

The single observed W4 attribute divergence was
`P-2030-GER-0004 / Positioning: 128 vs 129`. Readback from the same
synthetic SQLite experiment confirmed the same fractional threshold (1,098)
in both paths and this sole RNG key-component difference:

| | Authenticated source checkpoint | Positioning roll |
| --- | --- | ---: |
| Original | `6b6763d5c89fddca8d23cf430736c085fef12e7a77027b856e131ba9f803ead0` | 75,782 |
| Replayed after Restore | `c3a30ce7343e8c4d2c9711ff309d25778d90e85fd18d7780cc9b079b7fbb1b30` | 353 |

The lower roll gives the extra point. The whole checkpoint includes signed
match/event provenance that legitimately changes with the newly signed
continuation. `calendar_sporting_week.py::develop_and_recover` mixes this
checkpoint hash into the weekly development roll. Restore/replay itself
authenticated both histories; the defect is sport-outcome equivalence
across independently signed continuations, not corrupt storage or
non-determinism when replaying the same exact signed history.

## Owner decision proposal, not implementation

1. Preserve exact v1 key derivation and serialization for existing Runs;
   absence of an RNG version continues to mean legacy v1. Do not re-sign old
   snapshots or reinterpret old output and audit roots.
2. Consider new-Run opt-in `weekly-development-rng.v2`, bound to signed genesis.
   Canonical structured domain-separated key: logical week/calendar namespace,
   explicit seed, versioned development policy, stable player ID and attribute.
   If a design needs sport-state-dependent randomness, add only an explicitly
   versioned allowlist of authoritative sporting inputs, not a whole signed
   checkpoint digest. Keep checkpoint, request and match hashes for integrity;
   verify full input and fail closed on unknown versions. Restore/Fork inherit the
   version; they don't use the host default. Do not retarget any match RNG here.
3. Before any policy switch: golden v1 serialized bytes and genesis replay;
   v2 equality after Save/Restore/Fork/restart with the same logical inputs;
   changed supported seed and changed facts as controlled negatives;
   rejection of unauthorized Restore, stale receipt, tampered signed data,
   missing required v2 fields and unknown versions. A new small parity
   fixture is sufficient for design iteration; no 25-season re-run is needed.
