# Native Gen II module in the Windows app and the Python fallback

24 December 2026. Base: `buuk` e1bed543. No switch changes its default and no sporting rule,
RNG contract or Saved format changes. The C++ source is unchanged.

## What changed

- The portable Windows app now always contains `_g2_canonical`. Until now only the optional
  fast-profile build had it, so the switches that rely on it were slower in the normal package.
- `experiment_gen2/native_module.py` is the only place that loads the module. Six callers used
  to import it on their own, with different checks.
- The builder writes `_g2_canonical.build.json` with the SHA-256 of the module and of its sources.
  The file is compared with this record **before** it is loaded. Then a few known results of the
  Python reference are repeated.
- Any objection means that Python does the same work. The reason is logged once.
  `SQUASH_GEN2_NATIVE=0` leaves the module out on purpose.
- `launcher.log` says at each start whether the module is in use.
- The package build fails if the module is absent, differs from its record or needs a library
  that the package does not contain.

## Found on the way

Half of the module file ended the whole process with SIGBUS during import on Linux. A Python
`except` cannot catch that, hence the check before loading. The SHA-256 guards against damage
and mixed builds, not against an attacker who can also rewrite the record.

A `verify` switch still fails without the module. That is intended: it compares both sides.

## Fallback tests

`tests/experiment_gen2/test_native_module.py`, 16 tests, passed on Linux and on Windows
(runs 51659573186 and 51665399168): missing, empty, half and one changed bit, no record, other sources, wrong
Python or engine version, missing function, wrong result, refused by the system, switched off.

The 19 test files that touch the native code were run on Linux with the module: 377 tests passed and
one failed. `test_gen2_hybrid_handoff.py` counts the calls of the module and also counted the new check
at loading. Its order was corrected, its assertions are unchanged, and it passes. The full regression
was not run.

## Paired measurement

`python -m tools.desktop.compare_native_gen2` creates one FAX career (1,040 players), plays it to
its first result and continues copies of it on the same machine with the same switches: the
proposed fast profile plus `SQUASH_GEN2_CPP_CANONICAL=on`. Numbers are for the continuation of
commands and Saves clicked through the real page, **not** for a whole season.

Linux, 4 vCPU, source tree, 60 commands, in the order of the rows:

| Leg | Open | Play | Peak of the main process |
| --- | ---: | ---: | ---: |
| module | 21.7 s | 149 s | 1,808 MiB |
| Python only | 32.8 s | 331 s | 2,879 MiB |
| module, C++ writer off | 30.8 s | 239 s | 1,819 MiB |
| module, C++ writer off | 31.0 s | 239 s | 1,824 MiB |
| Python only | 25.4 s | 224 s | 2,852 MiB |
| module | 16.1 s | 121 s | 1,819 MiB |

This machine became faster during the run, so only the outer comparison is usable: with the module
the section takes about half the time (0.45 and 0.54). These rows do **not** show what the module
is worth with the C++ writer off.

Packaged app on a `windows-latest` runner, 40 commands (run 51665399168, commit 37e2ae74):

| Leg | Open | Play | Peak of the main process |
| --- | ---: | ---: | ---: |
| module | 13.1 s | 62 s | 1,261 MiB |
| Python only | 22.0 s | 128 s | 2,576 MiB |
| Python only | 20.5 s | 118 s | 2,575 MiB |
| module | 13.7 s | 58 s | 1,262 MiB |
| damaged module | 21.0 s | 118 s | 2,577 MiB |
| missing module | 20.9 s | 118 s | 2,578 MiB |

All six Windows legs stored the same 1,418 records after 93 Saves, all six Linux legs the same
1,492 records after 100 Saves. `launcher.log` named the right reason in each Windows leg. An earlier
run (51659573186) gave 55 and 55 s against 110 and 111 s. It ended red only because its comparison
still included the random Save names described below.

The careers are compared record by record. Each Save has a random name, which later commands and
fingerprints repeat, so names and fingerprints are blanked first. Two runs with the module differ
in them as well. Everything else must be equal: scores, seeds, dates and points.

`SQUASH_GEN2_CPP_CANONICAL` is not part of the profile that the Windows acceptance used so far.
The module gives most of its gain only with it. The profile work (#2414) adds it.

## Limits

- No whole season was played with this build. A whole Windows season with the module and the fast
  profile passed earlier on the joint tree (run 51625424259).
- The app is not signed, so an antivirus program may quarantine the module. Python then takes over.
- Windows on ARM and Python other than 3.12 have no module in a package.

## Dead ends

- Comparing the Tour fingerprint, or the head revision without its receipts: both contain the random
  name of a Save, so even two runs with the module differ.
- Giving the page fixed command names was necessary, but not sufficient. The server names each Save.
- Checking the module only after import: half a file ends the process before any check can run.

## What I would do next

1. Join with #2414. The merge has no text conflict, but `compare_native_gen2.py` imports `FAST_PROFILE`,
   which #2414 removes. Whoever comes second replaces that import and the `os.environ.update` call with
   `os.environ["SQUASH_GEN2_PROFILE"] = "fast"`.
2. Play one whole Windows season with that profile on the joined tree, once.
3. Then decide whether the profile becomes the default. The module alone does not require it.
