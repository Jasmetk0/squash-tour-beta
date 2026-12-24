# Phase 11A: Native Gen II FAX, 18 December 2026

**Boundary:** this is a review handoff, not a merge or release decision. Draft
[#2262](https://github.com/Jasmetk0/squash-tour-beta/pull/2262)
was still at `7615b038377cdc8179fe3ecef95b3f4b41b65df7` on readback.
No coordinator branch, CI, frontend, Viewer, default policy or branch
protection was changed. No private career file or input was published.

## Evidence and recommended review order

1. **Extracted native readers.** Compare
   [package reader](https://github.com/Jasmetk0/squash-tour-beta/commit/ff6106973f588e0f2d02e3c1732db0da9c5d2779),
   [week/Health/lifecycle](https://github.com/Jasmetk0/squash-tour-beta/commit/66a6c9cf15be3b013fd0b5cc1877672a9b66b8ca)
   and the
   [combined reader candidate](https://github.com/Jasmetk0/squash-tour-beta/commit/bab7ef8b05117875c51d8f8cd29c84a5256501fc)
   against the exact integrated head before selection. This removes dependencies
   on legacy persistence in specific saved-read paths, not the entire Gen I
   writer/runtime. Validate ordinary Admin rather than treating a private
   pilot as a drop-in replacement.
   The separately reviewable [Tour command contract cut](https://github.com/Jasmetk0/squash-tour-beta/commit/64099d19ac71cc1e47820378f6bd20224db308b4)
   removes the writer import from 14 validation-only native consumers.
   The wire contract and class aliases were preserved; 61 checks passed,
   including genuine Managed HTTP Fork and native transition readiness.
   Select this commit separately; the stock writer is still needed for
   paths that actually execute through it.
   The follow-on [Saved Draw boundary cut](https://github.com/Jasmetk0/squash-tour-beta/commit/09e2b5f9eb719974da699ddbf560faaf93a61ae4)
   moves the exact opening slot policy and package decoding out of the
   stock playback/persistence imports. Pinned replay skips loading the
   live feeder. Evidence: 26 scoped plus 3 adoption cases, including
   rejection of invalid historical participation and untouched storage.
2. **Read/restore compatibility on existing careers.** On a verified copy of a
   real archived FAX v4 1,000-player career, played 35 distinct matches at W5
   after Restore, Saved and reopened at W6. All 45 anchor-free replay commands
   matched and the archive was unchanged
   ([evidence](https://github.com/Jasmetk0/squash-tour-beta/commit/6cc0b7479ff559e53b819429470de0ce3a951e9e)).
   W7 v4 lacks authenticated Saved Draws 009/010; do not manufacture them or
   reconcile them with another version by name.
3. **New native setup → sport → next ranking.** The independent generated
   four-Edition, 1,000-player test career starts with a parentless Gen II root
   and nine signed setup revisions. Reviewed prestart admission covered
   1,838 entries. There is no pre-existing legacy career DB at the root.
   [W1](https://github.com/Jasmetk0/squash-tour-beta/commit/ff4f59dcdfb7801fd47bac744f1fcb00556b028e):
   two confirmed Editions, 86 matches, 4,577 rallies, 13 exact replay commands.
   [W2](https://github.com/Jasmetk0/squash-tour-beta/commit/9ec3fcff7ec09f141bbf89f43d7ff5dd79c1ae64):
   WT-003 confirmed, 35 matches and 1,844 rallies; WT-004 retained unchanged,
   23 exact replay commands after setup. Exact steps count excludes setup
   revisions.
   [W3 ranking](https://github.com/Jasmetk0/squash-tour-beta/commit/1b4020cc37bc66a3cb04ac3917ceb136d84cf2c5): 894 ranked, 1,000 Health states, all 32 predecessor headers preserved and 24 independent commands without an anchor. The audit used its recorded CPython 3.11.18.
   [W3 completion](https://github.com/Jasmetk0/squash-tour-beta/commit/93c4f9df24dfb4a39e4413bc48666b432abd30d1):
   WT004 confirmed after eight stock slots, 51 matches and 2,614 rallies.
   Exact cold CLI replay matched nine setup revisions and 33 commands. All
   four Editions total 172 matches and 9,035 rallies; W4 was not opened.
   The W3 full exercise took 481.54 s with both cold passes and all Saves;
   the W3/CLI scoped suite passed 51 cases on both tested file forms.
4. **Do not bundle experiments into the production path.** A separate
   [paired pilot](https://github.com/Jasmetk0/squash-tour-beta/commit/821919849d21061ed66a886b3e21f84547b2b884)
   proved terminal W2 → W1 Restore, preservation of old W2, and cold replay.
   This is not arbitrary Restore/Fork for the four-Edition path. A separate
   [synthetic W61 fixture](https://github.com/Jasmetk0/squash-tour-beta/commit/2372af88f3259dca042ddac4e45e8b30c0186e89)
   closed a Q/Main path and entered S2 W1 with Restore/resume and 68 exact
   replay commands; it is not reference FAX season acceptance.
   The [original Restore RNG finding](https://github.com/Jasmetk0/squash-tour-beta/commit/e67d2f5f1ed13cbad2b186cad71cea160b0c8534)
   remains documented: Positioning 128 vs 129 on the known v1 parity
   diagnostic, while both authenticated histories replay. Keep the existing
   policy and decide any signed opt-in version separately.

## Performance

- On the tested second Draw, paired order ABBA/BAAB (four per arm), median
  candidate-input + Preview wall time went **8.656 → 5.337 s** (−38.3%) with
  identical Preview and unchanged source
  ([evidence](https://github.com/Jasmetk0/squash-tour-beta/commit/4d8304b05a5ccfe437d50c8f68534359c2f8540f)).
  No season, API, or full Admin speedup is implied.
- On the separate archived W7 cold-streaming A/B, wall medians were
  **30.055 → 29.896 s**, effectively flat; keep it out of the selected changes.
  The original mirror-free first Draw 
  [experiment](https://github.com/Jasmetk0/squash-tour-beta/commit/dff667ddda1bbdcc9a8c03966a5bef067b9c9881)
  is opt-in and not full-season acceptance.

- A separate [whole W1 mirrorless cold read](https://github.com/Jasmetk0/squash-tour-beta/commit/892af202b8bb063d972b92d95f62698ab7fd4f33) replayed 86 matches
  with both Mirror constructors disabled, no writes, 137.898 s and
  792,320 KiB peak RSS. No paired speed or mirrorless live writer claim.

## Remaining work

Bring the reviewed setup and a bounded real continuation through ordinary
native Admin on an approved, immutable FAX input; verify Save/restart,
Restore/Fork, long-history latency, then Season Transition before expanding
coverage. The generated pilot is not the reference whole season, 25-season
Master gate, production W4/successive seasons, hosted CI or Windows acceptance.
