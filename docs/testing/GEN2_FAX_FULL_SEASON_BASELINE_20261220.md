# Generated FAX W61 first complete sporting season — accepted baseline

Source: #2323 (5ce05530), verification-only badaebe6, [Actions 50654171486](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50654171486), job 156302197311. Generated public-design inputs, 1,040 players, 152 owned editions across two planned sporting seasons, processed S0 W1 through S1 W61 and reached S2 W1. No private reference checkpoint or artifact. All assertions passed: 75 ordinary confirmed, one Finals confirmed, 5,243 ordinary + 15 Finals = 5,258 persisted matches, zero insufficient fields, second Finals still planned, isolated-backup Restore.

## Measured baseline (one runner, not an A/B)
- Total main-process wall 4,360.4529 s, CPU 4,316.8287 s; S0 77.2476 s, S1 3,746.5551 s.
- S1 phase observations: slots 1,604.0579 s (42.81% of S1), Entry including Finals admission 616.1652 s (16.45%), transition 585.993 s (15.64%), confirmation 449.8563 s (12.01%), Draw 296.1615 s (7.90%), remainder of weekly wall 194.3212 s (5.19%). Mixed slots are shared, phases are not a pure match-engine profile.
- W55 Entry 312.14 s; entire W55 324.38 s. Finals admission + Draw + Finals-only slots + confirmation 320.9271 s (not additive with the above phase buckets).
- Cold reopen 207.0049 s; checkpoint audit 21.2822 s; DB 890,478,592 bytes after WAL checkpoint; peak main-process RSS 9,617 MiB. No worker aggregate.
- The total includes reopen, audit and Restore; Restore has not been separately timed in this report. Historical older FAX numbers are not a controlled comparison.

## First read-path change
- Stream batch-owned historical Edition authorities once per intersecting segment, verify exact directory/key correspondence, preserve authenticated body reads and strict parser validation, reject inconsistent directories and duplicate identities. No persistent memo or new Saved schema. Reuse the already loaded authority for direct winner verification; preserve the earlier canonical Race source order regardless of archive order.
- Use the same bounded archive traversal for the chronological portfolio's closed ordinary editions during native origin verification. Avoid refetching the authenticated draw receipt solely for its entry payload.
- This is a safe, scoped reduction in repeated archive work; not a claim that the 312 s Finals cost or 207 s reopen is fully explained. The large RAM peak and slot wall warrant separate profiling. The common announcement window can pin old ranking/transition history; any planned change to closing semantics needs a separately reviewed versioned policy and identical sporting/recovery evidence, not an unreviewed archive rewrite.
- Validate read counts, malformed and stale history rejection, real cutoff comparison against the former per-Edition read adapter, independent two-Finals segmented/continuous root equality and isolated Restore. Run a paired same-database large cutoff measurement before claiming performance improvement.
