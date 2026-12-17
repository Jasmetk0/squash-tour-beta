# Controlled Gen II runtime matrix

Run the same Saved Tour workload in fresh processes on one Linux machine. Each
case makes a real Run via the HTTP/SQLite setup from the integrated runtime,
then migrates its clean Saved head once. Every arm receives a private copy
of the same checkpointed file and verifies its SHA-256. Opening, measuring,
closing and replaying use the real L5 implementations from the pinned trees.

The preparation step owns its temporary HTTP server. After the worker stops,
it disposes the SQLAlchemy pool before migration and cleanup, also on failure.
Keep `native_fixture.py` next to `segment.py` when copying the harness. The
settings include the helper's digest. The focused fixture workflow checks
pool cleanup on Linux and Windows and runs the pinned preparation on Linux.
The full matrix still uses Linux-specific process accounting.

## Coordinates

| Arm | Runtime | Workers | Input | Local ranking |
| --- | --- | ---: | --- | --- |
| A | #2031 original L5 | 0 | – | off |
| B | #2145 integrated L5/K-27 | 0 | – | off |
| S | candidate control | 0 | – | off |
| R | candidate | 0 | – | on |
| P | candidate | 4 | full | off |
| K | candidate | 4 | compact | off |
| C | candidate | 4 | compact | on |

Compare B → S for the inactive path, S → R for sequential ranking sharing,
S → P for parallelism plus process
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

## Original measurement commands

The manual workflow offers the scenarios below on the final validated
candidate. The short push check also deliberately edits copies of real evidence
to verify rejection of altered match, history, restart, replay and worker data.
For historical timing reproduction, use the named harness commit and the
candidate SHA from that row. Replace WORK, OUT and TREES with fresh absolute
paths. Pass the options below after the common invocation.

```sh
python tools/gen2_controlled_bench/matrix.py --work WORK --out OUT --trees TREES
```

| Harness SHA | Candidate SHA | Scenario and additional arguments |
|---|---|---|
| `91c8068b7a90c281e1eded6f827e99ae20ea4ec3` | original/integrated only | compatibility · `--population 32 --width 8 --editions 2 --size 4 --weeks 8 --block 4 --order BA` |
| `8f58bfdfeb8e91f6fa223f57b0ac921d26a97e8c` | `--candidate 6cd4dfe0599b6772bf0bd619ded60b398bffc442` | smoke · `--population 32 --width 8 --editions 2 --size 4 --weeks 8 --block 4 --order BC` |
| `8f58bfdfeb8e91f6fa223f57b0ac921d26a97e8c` | `--candidate 6cd4dfe0599b6772bf0bd619ded60b398bffc442` | season · `--population 256 --width 52 --editions 2 --size 8 --weeks 53 --block 13 --order BCA` |
| `8f58bfdfeb8e91f6fa223f57b0ac921d26a97e8c` | `--candidate 6cd4dfe0599b6772bf0bd619ded60b398bffc442` | dense · `--population 1040 --width 52 --editions 16 --size 8 --weeks 5 --block 5 --order BCSPKKPSCB` |
| `465983020bcd96481dbafd3099bce499f0d6a757` | `--candidate ec7732f5d7f527d85648fe8fa580d45c57d0dc08` | validated · `--population 256 --width 8 --editions 8 --size 8 --weeks 8 --block 4 --order BCCB --profile-next` |
| `465983020bcd96481dbafd3099bce499f0d6a757` | `--candidate ec7732f5d7f527d85648fe8fa580d45c57d0dc08` | dense-validated · `--population 1040 --width 52 --editions 16 --size 8 --weeks 4 --block 4 --order BC` |

The verifier measures result and accepted-match JSON sizes only after the
profile interval. Compare accepted bytes with actual worker return bytes before
attributing any fraction of the transfer to result content.

## Sequential ranking trial

The `ranking` scenario uses the validated engine at
`ec7732f5d7f527d85648fe8fa580d45c57d0dc08` and
`--population 1040 --width 52 --editions 16 --size 8 --weeks 5 --block 5 --order BSRRSB`.
All three arms use zero workers. R enables only the command-local decoder.
Each real slot records the number of participating authorities, accepted matches,
ranking rows, distinct row tuples and distinct mutable calendar objects. Populated
slots require one row tuple per authority in B and S and one shared tuple in R.
All arms require one separate mutable calendar per authority. R must include
populated slots. The timed process now imports its command helper ahead of
the measured weeks. Its initialization remains inside the whole-process time.
Compare intervals only within each run.

## Small native-from-creation probe

For a single generated career with no Gen I migration, see the
[native Gen II scale probe](../../docs/testing/GEN2_NATIVE_SCALE_BENCHMARK.md).
It exercises real Admin HTTP, a ranked Cup, Save, fresh server, Restore and
standalone replay on short native scenarios. It does not replace this
controlled migration matrix or release acceptance.

### Profile one exact cold Saved Admin read

Use a **checkpointed, synthetic** file only, with the verified physical digest,
Run, Branch, Saved revision and root from its evidence:

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.cold_saved_inspect \
  --synthetic ./generated.sqlite --sha256 CHECKED_SHA256 \
  --run-id RUN --branch-id BRANCH --saved-head REVISION --saved-root ROOT --profile
```

The operator tool refuses a nonempty WAL/journal, unknown/dirty ownership or
digest mismatch, makes a disposable file and calls the real native Admin
ASGI lifespan and GET without issuing writes. It checks the source and copy
again after shutdown. The report separates app startup and first Admin GET,
and includes the signed sporting fingerprints. CPU profiling lists only
repo-relative source locations and distorts wall time; omit `--profile` for
a plain comparison, and compare the same exact input and flags. This is
in-process transport, not a network SLA or reference FAX/ATP acceptance.
