# Phase 11A handoff: new native FAX first week and first weekly publication

## Integration boundary

The work is isolated from Draft [#2262](https://github.com/Jasmetk0/squash-tour-beta/pull/2262)
(`7615b038377cdc8179fe3ecef95b3f4b41b65df7` when last checked),
[#2261](https://github.com/Jasmetk0/squash-tour-beta/pull/2261), and the
coordinator's separate Viewer/CI work. The ledger admits the reviewed
generated test career only with explicit experiment entry points. There is
no production cutover, product policy or authorization change, no hosted
CI run on these commits, no private FAX transfer and no merge. Windows
remains unverified.

## Review order and exact witnesses

| Lane | Published evidence | What it shows |
| --- | --- | --- |
| Restore RNG | [e67d2f5f](https://github.com/Jasmetk0/squash-tour-beta/commit/e67d2f5f1ed13cbad2b186cad71cea160b0c8534) | Historical v1 can produce Positioning 128 vs 129 after Restore despite identical sporting inputs/seed. Both exact branch replays authenticate. Documented reproduction, no RNG policy change. |
| Archived FAX v4 | [dbb8b6a8](https://github.com/Jasmetk0/squash-tour-beta/commit/dbb8b6a893c88386bc07ee05f870f8a660352673) | Real archived W5→W6 with 1,000 players, 35 distinct W5 matches, signed Restore/restart plus a separately verified 45-command anchor-free replay. Original source was unchanged. Work is separate from fresh career creation. |
| Parentless native setup | [0e201b58](https://github.com/Jasmetk0/squash-tour-beta/commit/0e201b583f8054481b65c831aa2c4298a8a0e000) | A new generated signed Run with copied reviewed package records, 1,000 players, prestart Entry/Draw and fresh initial Health. Nine exact Saved setup revisions and strict independent read; no legacy career DB and no games at this point. |
| First native play | [f95eb0d7](GEN2_PHASE11A_FAX_W1_FIRST_PLAY_20261218.md) | Two separate Draw Saves, 16 actual matches, an explicit Save and exact cold replay. 16 focused controls. |
| Complete W1 | [8778a13c](GEN2_PHASE11A_FAX_W1_COMPLETION_20261218.md) | Eight Saved slots, both confirmed Editions, 86 distinct matches, 4,577 rallies, 88 contributions and 12 exact commands cold-replayed. 10 focused controls. |
| Publish W2 | [ed34a668](GEN2_PHASE11A_FAX_W2_PUBLICATION_20261218.md) | One actual stock Week Transition and Save; 893 ranked and 1,000 Health states; all 21 past headers preserved and 13 commands cold-replayed. 17 focused controls. No W2 matches. |
| Terminal Restore | [Evidence](GEN2_PHASE11A_FAX_TERMINAL_RESTORE_20261218.md) | Explicit zero-step rollback from W2 to exact completed W1; all 22 prior headers preserved, cold replay passed. Does not allow resumed play. |
| Cold audit profile | [Measurements](GEN2_PHASE11A_FAX_W2_AUDIT_PROFILE_20261218.md) | 130.590 s across the full cold audit; re-execution dominates and individual match calculations account for 13.164 s. No speedup claimed. |
| Optional W1 mirror removal | [dff667dd](https://github.com/Jasmetk0/squash-tour-beta/commit/dff667ddda1bbdcc9a8c03966a5bef067b9c9881) | Exact Preview/Execute/Save parity for the original first Draw with stock mirror constructors disabled; 34 focused checks. No match/whole-week parity or speedup asserted. Keep separate from W2. |

Review the pinned setup and ancestry checks before deciding whether to reuse
the W1/W2 pilot wiring. Verified wire/content equivalence work for existing
readers is a separately reviewable implementation lane. Do not equate any
experimental completion/writer suffix with the normal managed L5 route.

## Remaining blockers

1. **Production source and next competition.** The generated W2 contains
   no active Edition and the stock due-rule identified `FAX-ACCEPT-WT-003`
   as currently due and unadopted. In the exact signed Package, WT-003
   appears only once as a Calendar row (S1 W2/YW38, ranked Gold with Main24,
   Q16, 4 qualifiers and 2 WC). It has no owned notice, Entry, timing,
   participation, or frozen Draw records. The signed opening History has no
   `following` provenance; Draw artifacts are exclusively WT-001/002.
   The stock four-Edition `FOLLOWING` contract requires YW30 notice,
   YW31 Main opening, YW32 Main cutoff/publication, YW33 Q and final
   commitment, and adoption/Save at clean W1 cursor 0 before W2 play.
   `fax_week_two.SecondWeekEntry` and `fax_regular_entry` do not authorize
   WT-003. Do not inject a retroactive review: the full reviewed plan changes
   the originally signed W1 ranking publication via `_root_publication`.
   Use a new explicitly reviewed versioned Gen II Run with the existing
   History/Entry/Draw builders, or bind an already authenticated same-owner
   earlier source read-only. For the latter, reuse `read_saved_fax_draw`,
   `saved_opening_draw._following_draw`, `freeze_knockout_feeder_plan` and
   the ordinary adoption service. The full four-Edition path also binds
   WT-004's W2 Draw for its W3 play; today's generated W2 blocker is only 003.

2. **Restore/Resume/Fork.** The new experiment can Restore once to its
   own verified completed W1 and re-open the restored state after restart.
   It cannot resume sports play from that rollback or Fork. The archived
   W5 continuation proof is from a different authenticated history and
   does not establish a resumable protocol here. Future deterministic RNG
   decoupling needs a versioned opt-in and explicit product decision, not a
   reinterpretation of old revisions.

3. **Archived continuation and custody.** The inspected v4 W7 cannot
   supply indispensable Saved Draws 009/010. Do not invent a
   successor from another version or move a private original to make this
   experiment green. Actual FAX and real-season pre-alpha acceptance remain
   separate.
4. **Latency and full ORM removal.** Current execution uses ordinary
   stock sports reduction behind the private projection. The successful
   W1 and W2 end-to-end proofs each take roughly four minutes including
   both independent signed-replay passes and other operations; this is not
   a claim that a cold API call meets a 120-second cap. The first-Draw
   mirror experiment is not an end-to-end replacement for the stock path.

## Repeat an independent local audit

Use only a closed reviewed SQLite copy, not a live or private original lacking
authorization. From the engine checkout:

```sh
PYTHONPATH=src:. python tools/audit_gen2_fax_saved_pilot.py \
  --db "$APPROVED_CLOSED_COPY" --sha256 "$PRIMARY_SHA256" \
  --run "$RUN" --branch "$BRANCH" --revision "$SAVED_REVISION" \
  --root "$SAVED_ROOT" --mode terminal-restore
```

Other bounded modes are `first-slot`, `w1` and `w2`. The tool fails closed
on a sidecar, source or owner/root mismatch; only a transient private copy
is given to the existing query-only replay. Seven wrapper controls passed
and a real invocation on the exact generated first-slot witness reproduced
all nine setup and three later commands in 52.98 seconds. The source pin
remained unchanged; this is correctness evidence for the wrapper only.

The [separate W1 Draw optimization](https://github.com/Jasmetk0/squash-tour-beta/commit/4d8304b05a5ccfe437d50c8f68534359c2f8540f)
reproduced the exact second-Draw Candidate/Preview bytes in eight paired
read-only samples. Its scoped median wall was 8.656 → 5.337 s, not an overall
run, match simulation or cold-open speedup.
