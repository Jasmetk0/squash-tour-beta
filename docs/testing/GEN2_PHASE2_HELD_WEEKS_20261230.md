# Finished weeks held undecoded (`SQUASH_GEN2_HELD_WEEKS=1`), experiment of 30 December 2026

Off by default and outside the profile. It gives the smaller open window of
`GEN2_PHASE2_CLOSING_V2_20261230.md` to careers that already exist, without a new
format: nothing that is stored changes by a byte.

## How it works

Closing rule v1 keeps finished weeks in the stored open window as long as an
overlapping Edition is open, up to eleven weeks. A load decodes all of them into
strict models. With the switch a load finds the first week which an Edition that
is not closed yet needs, and holds the weeks before it like archived history:

* every held text is read, checked against its digest and hashed into the
  checkpoint fingerprint, but not decoded,
* its match keys come from the text and go into directory segments that exist
  only in memory, so all readers of archived history find them,
* what a Save writes (window, closed directory, resumable hash state, index,
  counters) is still computed by rule v1 from the kept digests and rows.

A Replay never holds weeks, nor does the first revision of a new or migrated
career. If an event's text does not tell its keys, that event is decoded. If no
event begins the first needed week, or a held week has another owner, another
weekly RNG, or an Edition from before the window, nothing is held and the
ordinary load decides.

The switch can be turned on and off between any two starts of the program.

## Measured

One four-core Linux machine, FAX reference season, `fast`, no other work, each
variant three times in alternating order. S2 W18, 81 events in the stored window.

| | v1, today | v1 with held weeks | new career with v2 |
|---|---:|---:|---:|
| First open | 42.9 to 43.9 s | 13.0 to 14.0 s | 9.5 to 10.4 s |
| Peak memory of the main process | 2.2 GiB | 0.85 GiB | 0.78 GiB |
| Events decoded | 81 | 17 | 17 |

`WINDOW_READERS`, measured on 29 December, needed 30 s and more memory for the same
load. It is not needed beside this.

Playing two weeks (14 slots, 218 matches) from there gave the same result digest
in every run. The machine became slower during those runs, from 9.8 to 12.4 s for
the same code, so no difference in slot time is claimed.

## Same content

* From S2 W18 to the end of the season with Finals and the change of the year, and
  separately from S2 W05 to W12, a career was played with the switch. All 630
  revision roots, all 11,220 rows of the stored index and the whole set of 4,651
  stored texts equal the reference career played without it.
* `tests/api/test_gen2_held_weeks.py`: equal Save parts and index rows with and
  without the switch, Restore, Fork, a full Replay audit, damaged and missing
  texts, texts that need decoding.
* The rows taken from the texts equal those of the strict models for every sixth
  event of a two-season career, and for a further two in fifteen.

## A long session with 5 GiB (31 December 2026, CP-051)

`tools/gen2_phase2/session_switch.py` with a limit of 5 GiB for the program, `fast`, one run each on the
code of CP-050: opened at S2 W18, 22 weeks played, Fork, four changes of the Branch, Restore, then played
on to the end of the season with Finals. The fingerprints after all 360 actions are equal.

| Seconds | Without | With held weeks |
|---|---:|---:|
| First open | 53.6 | 17.0 |
| Create the first Fork | 53.9 | 17.9 |
| Open the Fork, back, again, back again | 8.8, 13.2, 8.3, 8.9 | 6.6, 11.8, 6.3, 6.8 |
| Restore | 16.3 | 13.6 |
| 216 actions before, 144 after | 282, 211 | 264, 193 |
| Finals admission | 6.7 | 6.8 |
| Peak of the main process | 4.4 GiB | 2.2 GiB |
| Peak of all processes | 4.7 GiB | 2.9 GiB |

An independent review of the combination compared all stored tables and several hundred pages with and
without the switch, all equal. It found one fault: an import, whose strict load is what refuses a crafted
archive, would have held weeks too. Now only the Admin and the public pages ask for held weeks
(`may_hold_weeks`). An import and every other verification load everything as before.

`sh tools/gen2_phase2/compose_all.sh FOLDER held` adds this option to the composed tree of CP-050.

## What a load no longer proves

For the held weeks only: strict validation of the models and the comparison with
their canonical encoding, also for the roster of a week. Content that is invalid under a correct digest would be
reported when it is read or replayed, as for archived weeks, not at the load. A text
that is valid but not canonical, and the roster of a week, are reported only by a Replay.
Damage on the disk is still found at once, by the digests.
Switching this on is therefore Radim's decision.

## Before it could be used

* The history of a Saved position (`gen2_managed_history.py`, owned by #2484) must
  read a closed Edition across both parts. Without that fix its page of such an
  Edition fails with an error, now also for existing careers. The patch with a test is
  part of the option above, not of this branch.
* Windows and a career of ten seasons were not run.
