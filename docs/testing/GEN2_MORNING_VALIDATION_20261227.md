# Generation II morning validation · 27 December 2026 · HOLD

This local candidate is based on [Draft #2472](https://github.com/Jasmetk0/squash-tour-beta/pull/2472)
at `a0e3a8deecc2ba62b44f85ac36e0601bc693529b` and GitHub `buuk`
`c0adda32e6f395b9d2a374657316fba438ca16db`.
The overnight source was `cb57c43469df0fa353aaba56705e214290db8adb`.
The fixture delta from `f1ae271dead1551ed4edfada348acea3737cdbb0` is
`29e4a8f738fab3f50231e618d2bead52de81448f` here. The FAX tools and tests
are `779f153bba69f8f84098894481a3dc968f69dd50`.
Internal validation only. The prior GitHub checks belong to #2472.

## Match fixture and JSON resume

I copied only the final regression test onto #2472. The test failed with
`TEST_RNG_V3_NATIVE=0` and `=1`. After one draw the parent seed 918273
took the legacy route and differed from the fresh v3 fixture seed
196827480368541466794284155907119952607. The production resolver now uses
the signed v3 fixture when the standard parent already has a cursor.
Legacy and subclass handling stay the same.

An independent probe used career seed 803 and fixture seed 918273.
Before the fix, full simulation with a used parent gave 77 rallies and
153 timeline and stamina entries. The fresh Python result had 44,
87 and 87. In the additional probe a fresh start followed by parent
draws during resume also diverged from continuous play. With the fix
the full result and JSON resume after every rally agreed after 0, 1
and 7 prior parent draws. The exact JSON SHA-256 was
`f9d6d023a373b3fd12b7c45f5d31d2139dbf811c90c73da1fb709c769f772a8a`
in Python and with both the native RNG and arithmetic in verify mode.
The test also checks the live parent cursor against a control.
The frozen legacy SQLite and JSON witnesses are untouched.

The persisted authoritative live-match path constructs a fresh engine
from the recorded seed. No affected production Working state was found
in the checked paths. An older manually produced Working snapshot
that combined v3 metadata with the legacy fixture has no recorded
cursor history. Keep it with its original build for review against the
signed Replay before attempting continuation. No migration of old
Working or Saved state is part of this candidate.

## Acceptance tools

The chosen night delta is limited to the benchmark profile and FAX
receipt and log checks. Paired reports must refer to the actual last
S1 revision and its S2 child, both rankings, ordinary counts, complete
Finals and the expected Restore revisions on independent backups.
The checker recomputes these identities. The timings are reported
measurements from the benchmark processes. A canonical comparison of
Finals distinguishes JSON booleans from integers. In validation,
fast-verify keeps its writer mode. An inspection starts with a cleared
performance profile and takes only individually specified overrides.

- 108 tests passed on the integrated tree in the broader session.
  Covered fixed fixture, older Saved v1 and v2 histories, W52 and W61
  v3 careers, native loader, numerical contract, retirement, Finals,
  cold open, Fork, Restore, worker recovery and root Replay.
- 29 acceptance and report tests passed on the final tool sources.
  The test group above overlaps with this group. Invalid receipt
  roots, rankings, counts, mixed Restore receipts and corrupted log
  records were rejected. These small report tests use test doubles.
- The strengthened W52 test passed separately on the final sources.
  The synthetic calendar and three-edition portfolio use actual L5
  simulation and SQLite. S2 W1, 12 ordinary matches and 15 Finals
  matches (12 group and 3 knockout), 1,328 rallies, 2,629 timeline
  entries and 2,629 stamina transitions. Both rankings exist.
  Both simulated benchmark stops ran isolated backup Restore and
  matched the independently derived revision roots. The second
  leg opened the existing career. Independent root Replay passed.
  Saved rev-000133 root
  `cfd43542f60d9bfc9e065e5fcc9fcce86f3d611e646efcb6aba0c2705d341c6f`.
- Local native build check and Ruff F/E9/B023 passed. Pytest reported
  956 warnings in the 108-test batch and 344 in the final W52 test.

## FAX 1040 opt-in v3

I reopened a byte-for-byte copy of the #2472 FAX 1040 v3 prefix
(source SHA-256 `ca7abefedf6f7af03da9414939fc55d80f84cdd6bdab162fdeb95ee8ff86e364`).
The reference profile has 76 editions, seed 2030001, W61, offset 37
and the three-season clock for opening S2. I ran `accept_fax.accept`
with `prefix=True, rollover=True, logs=True` in a fresh process. The
native writer, shared field sets and history compaction were explicit.
The Replay used the Python sporting stream without an anchor.

At S1 W18 the tool verified 31 drawn and 29 confirmed editions, 1,857
played matches, 98,911 rallies and 195,965 entries in each of timeline
and stamina. The physical checkpoint contains 176 events. SQLite
integrity, the retained file SHA-256, ranking, head and root agreed
with the prior evidence. Independent Replay executed all 258 steps
and matched rev-000258 at
`8b8fda89aa27b10d15e3ad7d1623c5cf6910b54009de74d4621c7d80e186c5bf`.

| Phase | Wall s | CPU s | Peak MiB so far |
|---|---:|---:|---:|
| Cold open | 76.71 | 81.20 | 2155.30 |
| Checkpoint audit | 6.75 | 13.84 | 2155.30 |
| Physical log inventory | 22.56 | 22.50 | 2155.30 |
| Independent root Replay | 591.18 | 589.17 | 2390.80 |
| Total acceptance | 702.59 | 711.50 | 2390.80 |

A separate FAX recovery run reopened W18, audited its checkpoint and
restored rev-000104 (S1 W05) on an isolated SQLite backup. The target
and restored roots matched the prior #2472 evidence. The Restore
command took 6.99 s. The full recovery, including both opens and
creating the backup, took 164.85 s and peaked at 2322.17 MiB.
Restored root
`77dd8bfc9d8fce8f8481f6898ae6ef1808e260c95af8f3eb9bdb1ae3c1e5eca2`.

The W52 case exercised both genuine backup receipts with a synthetic
portfolio. Full paired W61 receipts and real FAX Finals remain open.
The retained W18 data and the W52 synthetic career belong to different runs.

Local Windows x64, CPython 3.12.10, Pydantic 2.12.5 and Zig 0.13.
At intake, 16 226 MiB total, 4 029 MiB available, 12 logical CPUs and
237 GiB free disk. The historical full-season process reached
9 617 MiB before backup and Replay. Guarded runs stopped if the main
process reached 2 650 MiB RSS or the system had under 1 050 MiB free.
The repository's full FAX acceptance remains HOLD. Use the private
W61 runner procedure and both saved reports on a host with enough
headroom for simulation, backup and root Replay.

## Production performance

I tested cold opens of a frozen FAX 1040 v3 S1 W13 database containing
1,314 matches. Four sequential fresh interpreters saw the same source
SHA-256 `99accb57eb3a659610d2e15505ff9d3ef6c88a89ef32125f7127c9b2f9d14ee2`,
root, checkpoint and tour fingerprints, ranking, counts and SQLite
integrity. Profile off, native writer and compaction enabled explicitly,
one reader, zero match workers, existing operating-system cache.
The experimental override changed the published queue limit in memory.

| Read-ahead | Wall s | CPU s | Peak MiB | Read B |
|---:|---:|---:|---:|---:|
| 3 | 50.28 | 52.63 | 1396.38 | 138003588 |
| 2 | 42.09 | 44.61 | 1364.03 | 138003588 |
| 2 | 44.32 | 46.36 | 1363.02 | 138003588 |
| 3 | 42.41 | 44.84 | 1390.07 | 138003588 |

Smaller prefetch saved 27–32 MiB in both pairs, with mixed wall and CPU
results. Other local work overlapped the first pair. The candidate uses
the existing queue setting. A follow-up should measure pending inflated
bytes rather than just the number of events, with a tighter budget for
large saved slots and tests for ordering, cancellation and corrupt reads.

Two measurements identify further targets. The #2472 W05 profile spent
3.82 s in native model encoding and 2.66 s in Pydantic validation.
A candidate for the slot path is to carry canonical UTF-8 bytes through
staging and compression, with both independent serializations intact,
and compare saved roots and rally logs against the current path.
The W18 checkpoint audit and physical log count read 278.5 and 277.7 MB,
respectively. An ordered callback over already authenticated checkpoint
events could let the acceptance tool inventory the logs during its
checkpoint audit while keeping an independent semantic Replay. Neither
change has measured end-to-end benefit here.

GitHub Actions require a separate owner decision for this local head.
Compare CI on its exact SHA and complete reference Finals, S2 W1,
backup Restore and independent Replay before clearing HOLD.
