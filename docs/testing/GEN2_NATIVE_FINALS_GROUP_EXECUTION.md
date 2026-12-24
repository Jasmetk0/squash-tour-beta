# Native Gen II Finals Draw, matches, points and recovery (#2317)

Stacked on #2316 documentation head `3751c34af22e2ba2b89d26914734d7c46c5a05b8`.
No source PR may be independently duplicated. No merges or private checkpoint uploads.

## Implementation boundary

The existing Portfolio workflow now confirms a separate `finals-draw` stage
from the exact Saved admission at its Run-clock cutoff. The optional
`calendar_finals_draw_evidence.v1` binds the Race selection, admission
fingerprint, command and source Saved head. It feeds the existing
`build_from_finals_participant_selection` resolver and generic group topology,
not synthetic applications or a separate MatchEngine. Group seed and all
global slots are package-owned. Old authorities omit the optional field and
retain their original execution fingerprint.

Only the actual Saved group Draw can unlock Finals slots, with the same
common pre-slot snapshots, partial matches, Save, result confirmation and
ranking publication as other native sporting commands. Explicit shared-slot
ownership includes the exact Finals schedule. Conflicting committed ordinary
and Finals players in overlapping slots fail closed instead of silently
dropping an entrant. The archived authority verifies the same Schedule,
announcement, cutoff admission and Draw using authenticated source ancestry
and complete historical contributions; actual results can close normally.
The existing v1 Race and single same-week hybrid reservation scope still
applies. Withdrawal/replacement choice and genuine exact-tie acceptance
remain separate sporting tasks.

## Verification

- First code candidate `b7997c22bac40156c8444509659b4de10d5d95ed`,
  [run 50615139167](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50615139167):
  177 passed (54 reservation/domain, 122 prior Finals, 1 actual W52 L5).
  The 72-player synthetic career verified 14 ordinary published awards, 8
  qualified players, actual group Draw, partial Slot Save/restart, 12 group
  matches and 3 knockout matches, eight composed point awards and W11
  Official ranking publication, physical reopen and independent replay.
- Strengthened parent proof and Restore candidate
  `36132de7596457e34ba111ef314dbef8b73e41df`,
  [run 50615575238](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50615575238):
  59 focused and 122 existing Finals tests passed; the actual W52 Restore
  case passed (79.96 s). Restore from after ranking publication to the
  partial first slot retained its exact frozen schedule, Race and ranking
  cutoff; re-playing the unfinished matches rebuilt the identical sporting
  checkpoint fingerprint. A proposed W12 accelerated scenario was rejected
  at creation by the existing W52/W61 configured Q/Main restriction; this
  protection was not weakened.
- Test-only successor `971a0c13401309d71222a727581773937afe0fd6`,
  [run 50615841662](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50615841662):
  actual full W52 season continuation passed (85.26 s); W52→next-season W1
  publication retained Finals contributions and frozen historic selection,
  and independent replay passed. The long scenario is marked smoke,
  not added to the Fast CI critical selection.
- A broader historical regression found that the terminal ranking seam
  also accepts old duck-typed authorities without the newly optional property.
  Final production code head `ea6f55521d518f25cb96d1213f382830a6c08b80` preserves that optional access
  without relaxing owner or played-source verification. The final regression
  run is [50616059579](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50616059579);
  173 safety/history cases passed. All 3 real ordinary multi-/cross-week cases also passed (83.62 s) on the final code head. Across the focused predecessor and final regression runs: **359 successful cases** (59 + 122 + two actual W52 acceptance cases + 173 + 3). The failed W12 setup and initial legacy seam regression are explicitly recorded above; the final compatibility change was isolated to the optional terminal-owner lookup.

## Next coordinator tasks

The existing `tools/bench_fax_v03_full_season.py` still constructs only the
75 ordinary sources and calls the separate experimental Finals executor.
Change its production mode to the actual 76-entity
`build_fax_v03_portfolio_document` and drive the same Portfolio and global
slot commands. Derive counts from the Saved native ledger, including actual
Finals matches/confirmation, preserve explicit ordinary-only/resume mode
and reject incompatible package identities instead of rewriting old saves.
Perform its Restore timing on an isolated DB copy so the reported final
head is also the retained database head. Then run the actual W61 FAX
reference with private storage and measure per-phase time, RAM, SQLite,
cold reopen and admission verification cost. No large FAX run or benchmark
speedup is claimed by this patch.

This slice proves actual synthetic W52 hybrid play and season continuity, not
that every 76-edition FAX selection/clash/tie case succeeds. One hybrid
reservation per portfolio remains an explicit limitation, and the next
season test verifies carry-over, not a second automatically generated Finals.
