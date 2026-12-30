# Y2 · What made the W52 final expensive?

Local Windows evidence, 30 December 2026. Runtime and quality gates unchanged.
[Commands and file map](Y2_RESUME.md) · [medium evidence](Y2_manifest.json) ·
[nine-operation evidence](Y2_witness.json) · [input](corpus/y2_final.json).

**Finding for C/I.** In this short Cup, starting four match helpers can cost
more than the work they save. They were using CPU during a one-match final
without having supplied a single match. Turning off just `MATCH_WORKERS`
in the measured fast process reduced the final in both orders of the
full Python comparison and its shorter witness. The largest measured change
was inside Execute. The original effect depends on whether workers start.
The causal test covered this short Cup only. Both long Replay investigations
remain outside this experiment. No change to a default is proposed here.

## Identity and protocol

- Parent Y `ad69f78797715560d9d59d4a51c71f0dd2109e4e`. The measured engine is always
  `ecdf78ffa25f32352c27218dd91f1fd3f3369db0`. The lab revisions, SHA-256 of executable inputs,
  Git trees, command arguments, compiler, per-build fingerprint, binary
  SHA-256, seals and leg-level observations are in the linked JSON.
- Windows x64 10.0.19045, 16,226 MiB physical RAM, 12 logical CPUs,
  CPython 3.12.10, SQLite 3.49.1. No physical 8 GiB acceptance. No Actions.
  Each fresh leg uses a new interpreter, disposable SQLite and no prior
  engine session. The final itself runs **warm**, after the saved semifinals.
  OS caches, frequency, background work and thermals are uncontrolled.
  Benchmarks ran sequentially, separately from tests and compilation.
  Host busy seconds are Windows kernel plus user minus idle. Subtracting
  Job CPU seconds and dividing by wall time estimates load outside this leg
  in logical cores. It cannot identify a program or eliminate all interference.
- The MSVC command returned **NOT RUN** (CLI 2). Neither `cl.exe` nor
  `vswhere.exe` was present. Existing binaries had no matching verified
  provenance. No installation. The compiler string MSC 1943 belongs to Python.
  The owner explicitly authorized a separate **Zig 0.14.1 / Clang** measurement
  with `-target x86_64-windows-gnu -std=c++17 -O2 -ffp-contract=off -shared`.
  It uses this interpreter's headers, import library and exact extension suffix
  `.cp312-win_amd64.pyd`. The two toolchains are distinct.
- Fresh native build per experiment and SHA. No binary from another ref. The
  pinned C++ source digest was `667650b784118567fef4710c2cc56ef172214c2821bed720a69e2e94fa09bbe6`.
  Preflight checks both source and file identity, runs the archived builder's
  official probe and `--check`, then includes the artifact in the experiment
  key. Every measured child verifies the actual native loader, file, API,
  Python minor and a known output before configuring its profile. Python legs
  use a separate archive with the extension switched off. Even a loaded
  module can be idle. Counters measure calls across the command through Save,
  excluding capture. They cover the store's writer, not every native API.
- W52, eight players, seed 802, logical-week.v2. Each series comprises
  two fresh pairs AB then BA. The numbers below are descriptive medians
  of two observations per side. No tail or population estimate. Operation wall
  covers command setup and checks as well as Preview, Execute and Save.
  Capture includes reads, oracle work and writing the frame, timed separately.
  Process CPU includes its threads. Windows CPU clocks are quantized.
  Job CPU covers the full process tree, with sampled concurrent working set
  (shared pages may count repeatedly) and Job peak commit recorded separately.

## Final operation, separate capture and whole-leg cost

All **40/40** measured medium legs in ten series passed. Within each pair
the unmodified comparator inspected all 13 operations. The independent oracles,
saved record checks and SQLite integrity and foreign-key checks passed.
All 40 complete sporting streams matched CP-005 at 2,816,676 bytes,
SHA-256 `66d84ad9850e88ae74cffb4ac658f7c2722b9b149b796ab386781f720cb65bef`.
The last sample in each leg recorded 3 matches and 144 rallies.
The four additional prefix legs are reported separately.

Each cell is **A/B**. In `y2_python` and `y2_zig` this means off/fast with
the named backend. In `native_off`, `native_fast` and both `serial` comparisons
it means Python/Zig. Both serial series keep match workers off on fast.
For `pool_py`, `pool_zig` and the Python witness, fast uses its normal pool
on A and disables it on B. In `writer` and `rng` both sides are fast with
the same Zig build and no pool, with just the named component disabled on B.
The final and parent CPU columns are per operation. The last two columns
cover the entire leg.

| Series | Wall ms | Preview ms | Execute ms | Save ms | Capture ms | Parent CPU ms | Tree CPU s | Peak WS MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `y2_python` | 301.9/364.2 | 6.2/6.8 | 280.7/337.7 | 14.9/19.5 | 72.3/99.1 | 304.7/359.4 | 8.5/12.8 | 245.1/466.5 |
| `y2_zig` | 307.3/310.8 | 6.0/7.9 | 286.3/279.3 | 14.8/23.4 | 73.4/123.4 | 304.7/312.5 | 8.5/15.5 | 244.6/476.6 |
| `y2_native_off` | 301.9/300.3 | 6.0/5.8 | 281.5/279.9 | 14.3/14.5 | 71.5/71.5 | 304.7/304.7 | 8.9/8.6 | 245.4/244.9 |
| `y2_native_fast` | 567.9/221.4 | 12.9/6.0 | 536.3/198.2 | 18.5/17.2 | 129.6/97.5 | 539.1/226.6 | 16.2/13.0 | 467.4/448.4 |
| `y2_serial_fast` | 380.7/170.1 | 15.6/4.7 | 347.8/149.0 | 17.1/16.4 | 103.7/80.1 | 359.4/164.1 | 9.4/9.1 | 245.6/242.9 |
| `y2_pool_py` | 466.0/316.8 | 9.7/5.8 | 433.8/296.2 | 22.3/14.7 | 148.6/84.4 | 445.3/312.5 | 14.3/8.4 | 467.8/244.7 |
| `y2_pool_zig` | 256.3/176.0 | 6.2/5.1 | 230.2/156.6 | 19.7/14.2 | 111.1/74.8 | 250.0/179.7 | 15.0/8.1 | 476.9/243.1 |
| `y2_writer` | 156.5/264.0 | 4.2/5.5 | 138.8/244.4 | 13.4/14.0 | 67.0/71.0 | 164.1/250.0 | 7.8/7.8 | 242.2/240.1 |
| `y2_rng` | 154.9/185.1 | 4.1/4.3 | 136.6/166.4 | 14.1/14.3 | 67.8/66.6 | 148.4/179.7 | 7.8/7.5 | 242.1/242.0 |
| `y2_serial_confirm` | 272.3/159.0 | 5.3/4.6 | 253.4/140.6 | 13.5/13.6 | 67.8/66.6 | 265.6/164.1 | 7.8/7.6 | 244.5/243.1 |
| `y2_witness` | 513.9/320.9 | 10.1/6.3 | 484.3/299.4 | 19.4/15.2 | 138.4/85.2 | 500.0/328.1 | 12.2/6.2 | 453.7/232.1 |

**Best isolated Python/native comparison.** In `y2_serial_confirm` final
Python/Zig was 274/160 and 271/158 ms. The median fell from 272.3 to
159.0 ms (about 42% here). Execute alone fell from 253.4 to 140.6 ms.
Preview, Save and capture were nearly unchanged. Whole-leg wall was
9.22/9.00 s. A change at one operation is not a comparable percentage
of the full process. The earlier `y2_serial_fast` compared 298/180 and
464/161 ms. The second Python leg had unusually long Preview and capture,
with an estimated 2.86 busy cores outside the Job. Both observations are
retained. The calmer confirmation had about 0.29–1.07 such cores.

**Which components matter?** Disabling just `CPP_CANONICAL` in the same
native build moved final 154→274 and 159→254 ms. Observed writer calls
went from 752 to zero. Median Execute grew by 105.6 ms. Related work that
depends on having that writer may also change. This is the cost of the
switch in context, not a per-call microbenchmark. Disabling only
`NATIVE_MATCH_RNG` moved final 156→185 and 154→185 ms, with 752 writer
calls on both sides. Median Execute grew by 29.8 ms. The RNG intervention
changes the implementation of the recorded contract. It does not change
the seed or version. These marginal measurements cannot be added to
predict a combined saving.

**Negative and noisy results.** Merely loading the module with off produced
291/299 and 313/302 ms for Python/Zig. Neither side used the store writer.
With Zig, changing the entire profile produced 306/364 and 309/257 ms.
There is no stable sign for this latter contrast. The first repeated
slowdown identified by the existing diagnostic was week2.
In `y2_native_fast` the first Python/Zig pair had 4/3 children, a high
estimated 3.51 busy cores outside the Job on A and 739/215 ms. The reverse
pair had four children on each side and 396/228 ms. This block remains in
the manifest for integrity and transparency. It is unsuitable for estimating
the isolated native effect.

## What the interventions distinguish

**Python with and without helpers.** CP-005 recorded 285/382 and 281/440 ms
for off/fast. The first new series, `y2_base` at `cc90c46e921be0e25e72e7cbb45077dd3766e73c`,
gave 311/324 and 299/290 ms, with only two processes per leg (the Windows
launcher and interpreter). It did **not** replicate a systematic difference.
There was no operation-level memory sample in that revision. We subsequently
observed 1,879 MiB available on this host. That would be below the two-helper
threshold. It is not a measurement of admission in that earlier run.

With four helpers in both fast legs of `y2_python`, the sign returned,
283/341 and 321/387 ms. This is a profile contrast with several changes.
The stronger evidence comes from holding fast fixed and removing just
`MATCH_WORKERS`. The two Python pairs went from 459 to 352 and from 473
to 282 ms. In the first pair Execute accounted for about 98 ms of the
107 ms difference. In the second it accounted for 177 of 191 ms.
The native equivalent went from 271 to 167 and from 241 to 185 ms,
with the same 752 writer calls in all four finals.

**Why a single match is affected.** In the pinned engine
`runtime_l5.L5Runtime.preview` calls `match_workers.prepare` early.
`match_workers._count` and `inspection_budget.reader_limit` use the available
memory at admission. With adequate parent and CPU budget the minima for
2, 3 and 4 helpers are 1,920, 2,112 and 2,304 MiB available respectively
(1,536 MiB reserve, 192 MiB per helper). A single eligible child is suppressed.
The old slot-worker setting of 1 in Y does not disable this pool.
`match_workers.begin` skips the single remaining match. When no child is
ready to supply results in the two-match semifinals, `_run` can play locally.

In `y2_pool_py` four children were already present after schedule, with
2,513 and 2,564 MiB available just before it. The parent recorded zero
completed worker greetings and zero matches taken over through the final.
For the same child identities at both edges of the final, kernel plus user
CPU summed to **1.766 and 1.875 s during 0.459 and 0.473 s of wall time**.
The sibling cost disappeared under the switch intervention. We used the
existing process handles, with no polling of the result pipes. A zero
greeting count means the parent has not consumed a greeting. It does not
prove what instruction each child was executing. These data identify the
cost of enabling the pool and concurrent work. They do not separate the
effects of imports, clocks, scheduling, caches or memory bandwidth. There
was no evidence of a parent waiting for a final-match answer from a helper.

**Short witness.** `y2_witness` ends at the ninth operation. Final A/B
449/290 and 578/352 ms, Execute 424/270 and 545/329 ms. Child CPU while
the final ran was 1.750 and 2.313 s on A. The four traces matched each
other at 2,596,419 bytes, SHA-256
`a714370118b9e1f9cbdd887caa664e74c67800f019df64269f32d28a783d09a6`.
Changing the case changes the trace envelope. We kept the smallest legal
prefix for the same final. A test removes each prerequisite to check this.
No automatic timing reduction was applied. A noisy observation cannot
serve as a reliable deterministic failure signature.

## Operation costs beyond the final

The Python pool intervention below uses milliseconds, fast as shipped / fast
with `MATCH_WORKERS=0`. These are rounded medians. A dash means the operation
has no such boundary. Wall includes small command, confirmation and invariant
costs. Phase sums can differ slightly from wall.

| W52 operation | Wall | Preview | Execute | Save | Separate capture |
| --- | ---: | ---: | ---: | ---: | ---: |
| create | 1439/1239 | – | – | – | 1/1 |
| schedule | 180/72 | 163/62 | 13/8 | 3/2 | 1/1 |
| week2 | 48/32 | 19/13 | 24/15 | 5/3 | 3/1 |
| week3 | 47/32 | 14/9 | 28/19 | 4/4 | 2/2 |
| submit | 47/30 | 3/2 | 41/26 | 3/2 | 2/1 |
| approve | 16/10 | 4/2 | 9/6 | 3/2 | 2/2 |
| draw | 20/15 | 4/3 | 12/9 | 4/3 | 2/2 |
| semis | 445/279 | 27/9 | 402/257 | 16/13 | 122/90 |
| final | 466/317 | 10/6 | 434/296 | 22/15 | 149/84 |
| confirm | 62/46 | 48/34 | 11/9 | 2/3 | 3/2 |
| publish | 40/33 | 13/11 | 22/18 | 5/4 | 1071/1024 |
| reject-restore | 1/1 | – | – | – | 1/1 |
| reopen | 155/132 | – | – | – | 1040/1142 |

Create precedes the first pool launch here. Its variation is a warning
against attributing every difference in this table to the switch. Launch
appears in schedule Preview. The later cost is concentrated in match
Execute. Publication and reopening trigger expensive **lab** evidence
collection, including saved-match rereads, ordered log checks and wire
hashes. These roughly one-second captures count toward whole-leg time.
The 40 ms publication itself does not include that second. No oracle was
removed to make a run faster.

## Failed attempts, boundaries and handoff

The initial stripped Windows build environment lacked processor architecture
metadata. Passing through the real architecture variables fixed target
detection. The first cold Zig toolchain build plus probe took 97.2 s, and
the official check took 0.404 s. A first worker smoke produced the expected
sporting bytes but its separate activation frame lacked the required newline.
The harness rejected it as INCONCLUSIVE. The producer now writes the canonical
delimiter. No rejected leg entered the tables. The preparatory ABBA runs in
[CP-Y2-001](https://github.com/Jasmetk0/squash-tour-beta/issues/2491#issuecomment-8231088051)
and [CP-Y2-002](https://github.com/Jasmetk0/squash-tour-beta/issues/2491#issuecomment-8231283971)
also predate the final CPU instrumentation and are excluded from the count.

Source-only negative controls run the real worker with a missing file,
foreign ABI and altered bytes. All three are refused before opening SQLite.
The tests also cover duplicate records, replaced source/record pairs,
changed evidence, inherited flags and unavailable tools. One intermediate
test asserted the old shape of a measurement after adding worker CPU.
It now checks the numerical field.

[Sent to C/I](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8231430331).
The optional C contrast was omitted. No mutually approved clean/bad pair
was supplied and both long Replay investigations remain with C. This work
has no installation, distribution, new application dependency, real player
data, historical packages or rights clearance. No compiled output, debug
symbols, build cache, SQLite file or raw machine log belongs in the branch.
No inference about W, release readiness or a full season follows.
