# Experiment 01 — Round 13: E, bounded hashing during exact-match lookup

## Decision

Do not promote E to production candidate. With B and C held constant, the exact-match path already bounds its largest qualifying slice to about 7.56 million characters in the authentic W15 parent/target traversal. Incremental hashing reduced this replay's measured process peak by about 14 MiB, but wall/CPU time differences are small and individual timings overlap. No production source changes. B/C remain the two recommended independent candidates. D remains exploratory. No shared workflow changes or new CI dispatch.

## Input and provenance

- Baseline source: be945627247998984b065050d9f473dd9bd172cd (original match, encoder).
- C's index add: d3ba7258782267ab677ce2466a7a172f1c2348f0. B's object_hook decoder enabled in all arms, A and D excluded.
- Same authentic after-W15.sqlite from artifact 15245414522, SHA-256 3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304; seq94 parent and seq95 target. Read-only SQLite; authenticate physical node bodies and reconstruct exact text and ordered parent value marks. Populate original index using chunked C add, release parent text, materialize target.
- Local source-isolated run, no full checkout (git ls-remote still failed DNS). Encoder transcription checked against pinned source: 7081 characters, FNV-1a d75622c8. Original match transcribed directly, supporting helpers/constants equivalent on this valid input; not claiming full package execution. Committed reproduction harness selects source by AST instead. Wrapper not independently executed in checkout.
- Linux x86_64, Intel Xeon Platinum 8573C, CPython 3.13.5, 4-core cgroup quota, 4 GiB memory limit. Fresh process per case. Setup includes reads, auth, parent indexing, target reconstruction; separately timed, excluded from encoder time. Peak RSS includes setup and encoding, excludes final report. Not actual HTTP, DB write or restart.

## Measured profile

Separate instrumented original match run with B/C: encoder wall 1.929912 s, CPU 1.927508 s. Exactly 125 SHA calls, 216,598,021 characters (including overlap), 45 calls >1Mi character, largest 7,555,251 characters; total slice/encode/hash wall 0.456826 s. Index 6263 entries, 122 reused references, 745 emitted nodes. Target 223,378,060 characters.

E changes only the SHA input construction in match: for spans >1Mi characters with valid bounds, feed SHA-256 incrementally in 1Mi-character chunks; preserve exact UTF-8 bytes and full digest comparison. Small/out-of-range behavior remains original. No candidate ordering changes, no cached verification or new authority. Neither A's redundant digest memo nor D's worker pool is used.

## Uninstrumented ABBA

| Case | Encoder wall s | Encoder CPU s | Setup wall s | HWM before KiB | HWM after KiB |
|---|---:|---:|---:|---:|---:|
| BC A1 | 1.933939 | 1.926950 | 4.376476 | 534996 | 556748 |
| BC+E B1 | 1.872146 | 1.865685 | 3.777051 | 535112 | 542408 |
| BC+E B2 | 1.660778 | 1.657013 | 3.842488 | 535012 | 542308 |
| BC A2 | 1.738546 | 1.735904 | 3.560241 | 534920 | 556660 |

Mean encoder wall 1.836242 -> 1.766462 s (-3.80%), CPU 1.831427 -> 1.761349 s (-3.83%); individual timing ranges overlap, no robust speedup claim. HWM 556704 -> 542358 KiB (-2.58%, 14.01 MiB lower). This is an isolated component peak, not full Save. Setup uncontrolled filesystem/host variation. Two runs per arm.

All four runs and separate profile produced the original authenticated target root 41305f4aeedd21b8c20eceb691369ad3ce94a73be7f5425878fc7182927c84cd, emitted map SHA-256 273ba13021df77e215e05127e5117bb19150d409f55861c6cbff054189d73f50, ordered value-mark SHA-256 7638e7a7be8539bde04d7cb9dc789187b396dde269e181c8ac2b7e6776d7eb55. Identical counts and root; no database mutation. This check compares content-addressed output and spans, not a new whole application integrity/restart test.

## Reproduce

From repository checkout containing f0c5bf0eda3910cc6f9af8c20334597cc989b44c, extract same SQLite snapshot from artifact 15245414522 into work/after-W15.sqlite. Confirm SHA above.

    python scripts/profile_saved_v2_match_chunking.py work/after-W15.sqlite profile
    for v in base candidate candidate base; do
      python scripts/profile_saved_v2_match_chunking.py work/after-W15.sqlite "$v"
    done

New diagnostic only; no production patch for E.

## Next step / completion criteria

The worthwhile isolated targets identified in this experiment have been tested. Stop speculative optimization of these paths. Return B and C separately to the coordinator for authorized production evaluation, with exact component results, isolated short Save/restart gates, and non-additive combined replay results. If a full production checkout and existing late fixture become available, run the bounded actual late Save A/B, comparing exact authenticated history after process restart. Otherwise mark experiment complete with explicit long-Save evidence gap. Do not retry DNS or repeat completed small tests without a material change in conditions. Keep Draft DO NOT MERGE.
