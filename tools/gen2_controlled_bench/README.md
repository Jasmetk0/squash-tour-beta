# Controlled Gen II runtime matrix

Run the same Saved Tour workload in fresh processes on one Linux machine. Each
case makes a real Run via the HTTP/SQLite setup from the integrated runtime,
then migrates its clean Saved head once. Every arm receives a private copy
of the same checkpointed file and verifies its SHA-256. Opening, measuring,
closing and replaying use the real L5 implementations from the pinned trees.

## Coordinates

| Arm | Runtime | Workers | Input | Local ranking |
| --- | --- | ---: | --- | --- |
| A | #2031 original L5 | 0 | – | off |
| B | #2145 integrated L5/K-27 | 0 | – | off |
| S | candidate control | 0 | – | off |
| P | candidate | 4 | full | off |
| K | candidate | 4 | compact | off |
| C | candidate | 4 | compact | on |

Compare B → S for the inactive path, S → P for parallelism plus process
overhead, P → K for compact transport, K → C for the ranking decoder, and
B → C for the overall candidate. A and B run with their native sequential
paths. Mode names here belong to this matrix. The old #2096 A/C/D worker
modes correspond to P/K/C here.

The candidate, original and integrated engine sources are independently
checked out. The schedule checkout provides the unchanged entry, draw,
competition, preparation and transition sequence of #2096. The four pinned
trees are recorded in `settings.json`. All processes share the same locked
dependencies, Python interpreter, hash seed, workload seed 231 and hardware
within a matrix job. A fresh setup may produce a different physical SQLite
file. Only compare arms from the same job.

## Measurements and evidence

- The final process checks a cold restart and replays all committed commands
  from the migration root with no audit anchor. Every process opening is
  checked against the prior logical state and physical root.
- Each week includes one in-process Admin inspection, all previews, executions,
  saves, blocker checks and the transition. The runtime performs the same
  inspection projection as its internal HTTP adapter. HTTP transport and the
  initial fixture preparation are outside the timed trials.
- The trial aggregate includes process startup, cold reopens, simulation,
  closure and replay. Command and match hashes are collected inside the week.
  Timing by operation excludes proof hashing. Engine phase timers can nest.
- Audit data include SHA-256 of every confirmed payload, preview, result and
  accepted match, ordered checkpoint and Tour fingerprints, every Saved identity
  and root, and logical Lifecycle and Health history accumulators. The K-27
  storage layout changes physical roots. A therefore compares logical history
  and Saved identities. Every candidate mode must also reproduce every B root.
- CPU uses process time and reaped child CPU. The parent high-water mark uses
  Linux getrusage. The concurrent tree RSS peak samples live descendants at
  roughly 100 ms and sums their resident pages, including shared pages. DB
  sizes include the WAL at week boundaries, followed by checkpointed file sizes.
  Pool counters distinguish simulation from replay and report serialized input
  and total payload bytes. IPC framing is outside these totals.

## Reproduction

The dedicated workflow records the exact settings for each scenario. From
a separate directory holding checkouts under `engines/{original,integrated,
candidate,schedule}`, use the pinned Python dependencies and run the same
`matrix.py` command as the workflow with new work and output directories.
The original schedule creates editions two weeks ahead. The source starts
at S0W4 with two four-player draws. The second week and S1W1–2 are lighter
than the dense weeks. Use the per-week match counts and command hashes to
identify like-for-like early and late windows. These synthetic calendars
exercise season boundaries and ranking history. Full FAX acceptance has
separate population, scheduling, authority and release requirements.

With `--profile-next`, the harness copies C's final checkpointed SQLite
after replay, then starts independent B and C processes from these same
bytes. One additional week runs in both. C's parent uses cProfile with
process CPU time, including instrumentation overhead. Cumulative profiling
times overlap. No profile time contributes to the paired measurements.
The two additional weeks must also agree on ordered results and Saved roots.
