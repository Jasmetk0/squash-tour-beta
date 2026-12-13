# Gen II consolidation · 13 December 2026

The historical measurements below come from the linked experimental reports.
Each link pins the reviewed branch head. The PR contains the measured revisions,
fixtures and scope. No historical branch is a merge candidate as a whole.

The [internal runtime](GEN2_INTERNAL.md) in #2145 is comparison B at
`580e8ffb6d095c5f932e9aa7b209dce547338a6f`. The current integration base
`86ff6924eb311894cb69a9bc6af8d9c4abcc60e8` adds selection and audit changes
to B. The [controlled matrix](../tools/gen2_controlled_bench/README.md)
uses independently pinned engine trees and byte-identical copies per job.
Its candidate C corresponds to historical variant D from #2096. The benchmark
records the actual candidate SHA for each measured run.

## Runtime and worker experiments

| Experiment | Depends on | Evidence and integration decision |
| --- | --- | --- |
| [#2031](https://github.com/Jasmetk0/squash-tour-beta/pull/2031) · [`02d8173b9`](https://github.com/Jasmetk0/squash-tour-beta/tree/02d8173b95afd7415e0ea51ad31add79e69d1a00) | Original L5 | Reference A. The segmented ledger and checkpoint hash support bounded live state and replay. Use the exact historical tree for comparison. Its full collection of experimental switches exceeds the internal runner contract. |
| [#2088](https://github.com/Jasmetk0/squash-tour-beta/pull/2088) · [`ba230a364`](https://github.com/Jasmetk0/squash-tour-beta/tree/ba230a36466322b129c923e74e129e430f99b7d5) | #2031 | Lifecycle and Health prefixes. At 1,040 players late weeks fell from 117.51 to 114.13 s and reopening from 5.429 to 3.827 s. The integrated profile already includes K-27. Replay from the migration root remains the independent check. |
| [#2046](https://github.com/Jasmetk0/squash-tour-beta/pull/2046) · [`571052e6c`](https://github.com/Jasmetk0/squash-tour-beta/tree/571052e6c47efee0bdee6cb786110e8521c068d2) | #2031 | Compact inputs cut worker payload by 44.2% over two small weeks with equal output. Port only the participant state required by the actual continuation function, retaining complete parent-side authority. |
| [#2082](https://github.com/Jasmetk0/squash-tour-beta/pull/2082) · [`349324709`](https://github.com/Jasmetk0/squash-tour-beta/tree/349324709387ac83dc3ec0ae431da6395ba4413e) | #2031 | Streaming the ranking input hash preserved parity but median drive grew from 222.8965 to 224.8080 s. Defer. |
| [#2092](https://github.com/Jasmetk0/squash-tour-beta/pull/2092) · [`649b5a5dc`](https://github.com/Jasmetk0/squash-tour-beta/tree/649b5a5dc832d7bb156d0e0ba7e02f4501d15598) | #2088 | Sharing validated ranking rows shortened a single dense slot by 26.7%. Limit decoded data to one command. Recheck ownership, calendars, fingerprints and malformed input. |
| [#2096](https://github.com/Jasmetk0/squash-tour-beta/pull/2096) · [`77ea3b7d5`](https://github.com/Jasmetk0/squash-tour-beta/tree/77ea3b7d5ae828e5d92f04505ee96d4d04e3b2db) | #2092 + #2046 | Selected for #2159. Three weeks with Save fell 27.74% on the historical experimental stack. The 60.30% reduction concerns one late slot with Save. Its reopen cost grew. Measure the independent integrated control and report recovery costs. |
| [#2106](https://github.com/Jasmetk0/squash-tour-beta/pull/2106) · [`ba30c99a9`](https://github.com/Jasmetk0/squash-tour-beta/tree/ba30c99a920fd3a79820d32ef4aaef86bb7506eb) | #2096 | Streaming result decoding reduced queued text, while parent RSS grew on the large fixture and total times varied. Retain the negative result. |
| [#2112](https://github.com/Jasmetk0/squash-tour-beta/pull/2112) · [`e3bb760b2`](https://github.com/Jasmetk0/squash-tour-beta/tree/e3bb760b2b995b64fde4ee72802fe038790b343d) | #2096 | Closed. Removing a repeated serialization improved 64-match slot time by 4.56%, while elapsed time including restart increased 0.84%. The 32-match total also grew. Defer. |

## FAX, results and long history

| Experiment | Depends on | Evidence and integration decision |
| --- | --- | --- |
| [#2129](https://github.com/Jasmetk0/squash-tour-beta/pull/2129) · [`512f0f0da`](https://github.com/Jasmetk0/squash-tour-beta/tree/512f0f0da6633015909c2f838f3eaad8d0b13c2d) | #2127 | Read-only historical ranking lookup at a pinned Saved revision. Two W61 lookups dropped from over 120 ms to about 4 ms. Candidate after porting lineage and publication proofs. |
| [#2130](https://github.com/Jasmetk0/squash-tour-beta/pull/2130) · [`92e9e357c`](https://github.com/Jasmetk0/squash-tour-beta/tree/92e9e357cc9e06441c84734430d40eb0226e329b) | #2127 + slot experiments | Saved Draw v4 adoption after migration and W14 ranking changes. Requires the FAX calendar, entries and persisted draw authority stack. |
| [#2131](https://github.com/Jasmetk0/squash-tour-beta/pull/2131) · [`cfb672c7a`](https://github.com/Jasmetk0/squash-tour-beta/tree/cfb672c7af1d84e68cf5ce53fbaa8e8f5b0995cf) | #2129 | Closing rankings across rule changes. Exclude the archive write from FAX v4 migration due to #2134. |
| [#2132](https://github.com/Jasmetk0/squash-tour-beta/pull/2132) · [`3e7492e6d`](https://github.com/Jasmetk0/squash-tour-beta/tree/3e7492e6d2dd8898163dc6421465d706cd1b156c) | #2131 | 25 season changes and 150 matches with 64 players and two editions per season. Useful endurance fixture only. |
| [#2133](https://github.com/Jasmetk0/squash-tour-beta/pull/2133) · [`bf0cc6917`](https://github.com/Jasmetk0/squash-tour-beta/tree/bf0cc6917ecb4dece33dd124a8ea769423cf6238) | #2131 | Read-only season results and titles. Reconstruct from the actual Saved state before the transition when available, preserving gaps. |
| [#2134](https://github.com/Jasmetk0/squash-tour-beta/pull/2134) · [`db96d0b01`](https://github.com/Jasmetk0/squash-tour-beta/tree/db96d0b01810c23163a564d33f48914e7a1e877d) | #2131 + #2130 | Reject archive write. Same scores in 86 matches still gave 145 changed player records at W14 under Python 3.11.16. Changing the adopted draw root altered logged provenance, checkpoint and development input. |
| [#2135](https://github.com/Jasmetk0/squash-tour-beta/pull/2135) · [`dda039e5c`](https://github.com/Jasmetk0/squash-tour-beta/tree/dda039e5c590f09a6e790191cb392e923b883b67) | #2132 | Verified batch reads cut directory queries from 1,570 to 5 at the last small-population boundary. #2160 isolates the read algorithm on integrated K-27 without importing the archive writer. |
| [#2136](https://github.com/Jasmetk0/squash-tour-beta/pull/2136) · [`472c7ce32`](https://github.com/Jasmetk0/squash-tour-beta/tree/472c7ce3244f0bc6a4777926fb93e88b60c7a0c9) | #2130 | W14 commitments through W21 publication, 86 matches in W20. Requires the same v4 draw and entry stack. |
| [#2137](https://github.com/Jasmetk0/squash-tour-beta/pull/2137) · [`303ac65eb`](https://github.com/Jasmetk0/squash-tour-beta/tree/303ac65eb4228ea9c589616c39220679d0558925) | #2136 | 1,040 players and 430 matches across ten selected FAX editions through W61. Preserve the scenario as a rollover probe. Full acceptance requires all 80 editions. |
| [#2138](https://github.com/Jasmetk0/squash-tour-beta/pull/2138) · [`a4f507cea`](https://github.com/Jasmetk0/squash-tour-beta/tree/a4f507cea79e55a29ad003cbc095a86c4380a2c0) | #2133 + #2136 | Preferred read path. As-of publication reads preserved the DB and reported 310 Tour matches through W21. Keep the write exclusion and test the as-of boundary. |
| [#2139](https://github.com/Jasmetk0/squash-tour-beta/pull/2139) · [`2035ec678`](https://github.com/Jasmetk0/squash-tour-beta/tree/2035ec678adc26ca5401f1f84fce1ec18f691803) | #2136 | Isolated W20 reopen 17.131 to 8.479 s. Process-wide garbage collection changes are unsuitable for a shared service. |
| [#2140](https://github.com/Jasmetk0/squash-tour-beta/pull/2140) · [`edc3d480f`](https://github.com/Jasmetk0/squash-tour-beta/tree/edc3d480f2dcf4b3e80bfc06b02a2c87b371e3e6) | #2137 | Four simultaneous W19 operations and 98 applications recovered. Admission and conflicting participation rules remain a separate feature dependency. |
| [#2141](https://github.com/Jasmetk0/squash-tour-beta/pull/2141) · [`23164730d`](https://github.com/Jasmetk0/squash-tour-beta/tree/23164730dcc247b0cd0cad5b5d751ae59f710969) | #2138 + #2140 + #2139 | Reopening matched across copies through W21, including player state. Preserve this cross-check when the full FAX authority path is available. |
| [#2142](https://github.com/Jasmetk0/squash-tour-beta/pull/2142) · [`027f9b990`](https://github.com/Jasmetk0/squash-tour-beta/tree/027f9b99031254e52e7393850b82c8fc0facb607) | #2139 | Shared-process W20 reopen 18.581 to 11.116 s with a combination of changes including an optional C++17 comparator. Profile the corresponding integrated hot path before adopting a native dependency. |
| [#2143](https://github.com/Jasmetk0/squash-tour-beta/pull/2143) · [`d384e65d1`](https://github.com/Jasmetk0/squash-tour-beta/tree/d384e65d1b616da7726f841c4781577037fcfd9e) | #2140 | Provisional application retraction before the Main deadline, including restart. Requires the matching calendar windows and explicit decisions. |
| [#2144](https://github.com/Jasmetk0/squash-tour-beta/pull/2144) · [`ce452f9a6`](https://github.com/Jasmetk0/squash-tour-beta/tree/ce452f9a63a81e766164152082a3fd7fb07bf1d0) | #2143 | Pre-draw promotions worked. Equivalent participation after different withdrawal histories still changed 124 of 1,040 players. Treat this as a separate sporting provenance question. |

## Acceptance boundary

Replay comparisons must include every accepted match and its provenance, the
post-transition player state, Lifecycle and Health history, ranking and Saved
lineage. Run in isolated processes with pinned Python and dependency versions.
Use the same migrated bytes for each pair. The initial population preview
itself records Python version. A match-only comparison can miss changed
development even when the score and all rallies agree.

The real pilot checkpoints from the pre-season FAX branch include
`fax_sporting_root.v1`. The integrated runtime cannot decode that
checkpoint during L5 open. The diagnostic in #2162 tracks the first blocked
operation. Completing the real FAX season requires the original authority
and entry proofs, followed by W61 with at least 1,000 players and 80 scheduled
editions. The internal native synthetic benchmark exercises a separate path.
