# Hard ends of the program in the middle of play (1 January 2027)

**Result: no data was lost or changed.** The composed tree, with and without `HELD_WEEKS` and
`PREVIEW_AHEAD`, was ended with SIGKILL 41 times in the second FAX season: inside the Save, the Execute,
the Preview and at random moments. Every time the career opened again at the last complete Save or with
the executed Draft, went on, and gave the same root, checkpoint and Tour fingerprints as an undisturbed
season.

| Case | Ends | Saves compared | Different |
|---|---:|---:|---:|
| both options, first trial | 5 | 17 | 0 |
| both options | 18 | 43 | 0 |
| no options | 18 | 36 | 0 |
| helpers killed, both options | 5 helpers | 58 | 0 |
| helpers killed, no options | 5 helpers | 57 | 0 |

- After 15 of the 36 ends of the two long rows the career opened with an executed but unsaved Draft. It was
  the next step of the reference each time and its Save gave the expected root.
- No helper process outlives the program: after 0.3 s only ended entries wait for the system to clear them.
- A lost helper never changes a result. Match helpers are not started again in the same session, the
  program plays on alone until it is restarted. This is a loss of speed, not of data.
- Opening the career after ten seasons with both options and one reader killed on the way: same content,
  but 449 s instead of 129 s, because the pool of readers ends with its first lost process and the program
  reads the rest alone. One run each, and a small test ran beside the slow one. Not changed: a reader that
  runs out of memory gives back only its one event and the others go on, so this needs a kill from outside.
- SIGKILL ends a process, not the computer. A power cut, a full disk and Windows are not covered here.

The finished tool repeated four more ends and four killed helpers with the same result.

Tool: `tools/gen2_phase2/crash_season.py` (Linux only, its text has the call).

# Play after ten seasons

Five weeks (40 steps) in the middle of season 10, `fast`, 5 GiB for the program, pauses of 1, 0.5 and 1 s,
one run each, equal fingerprints after every step:

| | No options | Both options |
|---|---:|---:|
| waiting for 40 steps | 37.0 s | 22.4 s |
| per step | 0.93 s | 0.56 s |
| opening | 120 s | 107 s |

The whole second season needed 0.83 and 0.48 s per step (CP-059). Steps hardly grow with the age of the
career. What grows is the opening.
