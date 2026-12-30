# Open a career first, verify its past seasons beside it (experiment, 30 December 2026)

`SQUASH_GEN2_VERIFIED_HEADS=background`. Off, outside the profile. Turning it on is a
decision of the owner, because it changes when damage is reported.

## Why

The first open repeats the complete verification of every past Edition, Draw and Finals.
With profile `fast` that adds 14 to 16 s for each past season (measured up to 10 seasons:
135 s; modelled for 25 seasons: 6 to 9 minutes, see `GEN2_GROWTH_20261230.md` on branch
`claude/project-thread-nx9w4n`). The player only waits.

## What happens

1. The Admin authenticates the lineage and strictly decodes, validates and fingerprints
   the open window, as before.
2. One read-only child opens the same Saved head with the complete verification.
3. Meanwhile the career can be read and played in its Working Draft. Every unsaved step is
   journaled as usual.
4. The first Save, Restore or Fork waits for the child. The store refuses any new revision
   until the head has passed.
5. Without an answer, or with a negative one, this process verifies the head itself. If it
   fails, every command, Save and overview is refused with the integrity error.

## Guarantees

| | Today | `background` |
|---|---|---|
| Extent of the verification | complete | the same |
| New revision on an unverified past | impossible | impossible |
| Damage in a past season is reported | instead of opening | after opening, before the first Save |
| Something stored as a proof | no | no |
| Viewer trusts the open career | after opening | after the check has passed |

`stored` is the other way to a fast open. It keeps proofs in a file and skips the
verification on later starts. This experiment never skips it.

## Measurement

Linux, 4 cores, 16 GiB, profile `fast`, disk cache warm, Admin routes in one process.
Order plain, background, background, plain. One long single-process test ran beside the
measurement, so differences of some percent mean nothing.

| Career | Until the page is usable | Until the first Save is done | Peak of all processes |
|---|---:|---:|---:|
| End of season 2 | 19.5 and 18.8 s, now **1.1 and 1.1 s** | about 22 s, now about 21 s | 2.8-3.0 GiB, now 2.7 GiB |
| S2, before the Finals | 8.8 and 8.3 s, now **2.0 and 2.0 s** | not limited by the check | 2.0 GiB, now 2.3 GiB |
| S1, week 18 (one pair) | 3.2 s, now 1.3 s | the first Save waited 2 s | 1.7 GiB both |

The fingerprints after the same commands are equal. A Save during the check is not faster
than today: a player who saves at once waits as long as before.

### After five seasons

The growth career at the start of season 6, `fast`, code `e5d86bfcd`, order off, on, on, off,
seven steps with equal fingerprints. Each run opens the career twice.

| | Off | `background` |
|---|---|---|
| Open | 98.4, 82.9, 78.1, 78.2 s | **3.4, 3.2, 4.5, 3.2 s** |
| First Save | 0.06 s | waits 103 and 104 s until the past is verified |
| Main process at its peak | 1.6 GiB | 1.4 GiB, the checking child not included |

The past is not verified faster. The pages, Preview and Execute are usable about 75 seconds
earlier, and the first Save of the session then takes that long.

## Limits

- Matches are played in the main process until the child has ended, so slots are slower
  meanwhile. No other helper starts beside it, which keeps memory bounded.
- The Admin starts the child only with about 4.6 GiB of free memory. Otherwise it verifies
  before opening, as today. A computer with 8 GiB may therefore see no difference.
- In the managed Admin a waiting Save or Fork also holds the requests of the other careers.
  That needs a change in the managed proxy before the switch could be recommended there.
- The page does not show yet that the check is running. Saving simply takes longer.
- Windows, a real browser and careers beyond five seasons were not measured.

## Tests

`tests/experiment_gen2/test_head_check.py`: a real career through runtime and Admin, the
same result as without the switch, a lost child, a stuck child, another writer, damage in
the past, a repeated Working Draft, Restore, Fork and the end of the child.

An independent review found that nothing is written too early. It also found that the Viewer
trusted an unverified career, that a stuck child blocked Save, and that a reload could block
Save until a restart. A second review of these fixes found that history readers could still
start beside the child, that the guard ended with the runtime, and that a sleeping computer
looked like a stuck child. All of this is fixed and tested, the last fixes without a third
review.
