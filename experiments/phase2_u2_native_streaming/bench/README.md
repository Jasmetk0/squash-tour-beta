# U2 codec benchmark

**Scope and evidence.** This is a Linux, serial, in-memory comparison of
verified codec calls on generated, exclusively owned fixtures. No season
simulation or production writer runs. No measured result is bundled here.
Treat an unsuccessful command as FAIL or incomplete, retain its exit status
and withhold its JSON. Use a separate offline pipeline run for closed-file
savings, staging costs, exact inventory verification and engine continuation.

## Reproduction on a single idle cloud host

Use Python 3.11+ with the existing I1 dependencies, zlib, SQLite dbstat and
Linux resource controls. Keep the pristine I1 checkout separate from U2.
Use absolute paths for `U2`, `I1`, `D` and `LIB`. `D` is a private directory
with the two existing closed fixtures. `LIB` is the **trusted** U2 shared
library built by the compiler recorded in `CXX`. Keep binaries, fixtures,
traces and raw output outside Git. Never run this on a user career.

```sh
set -euC
cd "$I1"
test "$(git rev-parse HEAD)" = 836e2281ea38ac667b2d9be35febacff4c8d0d9d
git diff --exit-code HEAD -- src tests
U="$(dirname "$U2")/phase2_u_lossless_footprint"
export PYTHONPATH="$U:$PWD/src:$PWD" PYTHONDONTWRITEBYTECODE=1
unset U_ENCODER U_NATIVE
B="$U2/bench"
OUT=$(mktemp -d "$D/measurement.XXXXXXXX")
python -B "$B/test_bench.py"
compiler=$("$CXX" --version | head -n 1)
python -B "$B/run.py" --mib 1 --partition train --candidate wide adaptive \
  --library "$LIB" --compiler "$compiler" > "$OUT/train.json"
```

For real cases, `SHA52` and `SHA61` are the independent lowercase SHA-256
receipts recorded when accepting the pristine generated inputs. If the
fixtures are missing, use the existing pinned U `fixtures.py` recipe once.
Do not start a new season. The runner checks the source digest around each
worker, rejects sidecars, and preflights U schema, typed inventory, accounting,
draft state and expected scenario counts in a separate process. The operator
verifies the Git revision and origin. A checksum alone cannot attest provenance.

```sh
for w in 61 52; do
  sha=$SHA61
  if [ "$w" = 52 ]; then sha=$SHA52; fi
  python -B "$B/run.py" --source "$D/w$w.sqlite" --receipt "$sha" --weeks "$w" \
    --library "$LIB" --compiler "$compiler" > "$OUT/real-$w.json"
  python -B "$B/run.py" --source "$D/w$w.sqlite" --receipt "$sha" --weeks "$w" \
    --library "$LIB" --compiler "$compiler" --profile > "$OUT/profile-$w.json"
done
```

Use `--candidate legacy` for pinned pure Python U UC4, `wide` for U2 UC4
and `adaptive` for U2 UA1. All three are the default. Omitting both library
and compiler selects the Python specification. Keep each compiler and library
in its own series. Check binary SHA-256, runtime and build versions in JSON.

Freeze the candidate before evaluation. The synthetic training and held-out
sets have separate record identities and derived hash streams. The two
known real cases are repeated references. They include every object, with
all three W61 slots available for read probes. They cannot establish blind
generalization. The synthetic ladder cycles through 64 KiB to 8 MiB slot-like
records, manifest, summary, opaque payload and checkpoint shapes, with four
branch labels and sizes crossing 1 and 4 MiB. Size is canonical input volume
per worker. One manifest per cycle uses a different original zlib level.
Synthetic branch labels have no engine behavior. Prefixes overlap across
sizes in the same partition. Avoid treating sizes as independent samples.

```sh
python -B "$B/run.py" --mib 32 --partition heldout --candidate wide adaptive \
  --library "$LIB" --compiler "$compiler" > "$OUT/heldout-32.json"
# Advance only after checking time, memory and value of the previous result.
python -B "$B/run.py" --mib 100 --partition heldout --candidate wide adaptive \
  --library "$LIB" --compiler "$compiler" > "$OUT/heldout-100.json"
# Optional, only with demonstrated headroom and one candidate per invocation.
python -B "$B/run.py" --mib 1024 --partition heldout --candidate wide \
  --library "$LIB" --compiler "$compiler" --seconds 3600 --worker-seconds 600 \
  > "$OUT/heldout-1024.json"
```

## Measurement boundaries

* Each candidate receives stock A/A followed by ABBA and BAAB. Each letter
  starts a fresh worker. `--repeats 1..5` repeats just the balanced pair.
  Summary statistics use independent worker totals, with the two A/A
  observations separated. Each paired ratio divides summed B wall time
  by summed A wall time within one quartet. Report median, sample variance,
  min and max. Nearest-rank p95 appears at 20 observations or more. Check
  noise and variation before interpreting a small percentage change.
* The ordered corpus receipt folds each canonical digest, envelope digest
  and two u32 big-endian lengths. Each worker compares decoded bytes and
  SHA-256 and checks exact original envelope bytes. The parent rejects
  mismatching corpus receipts or nonrepeatable selected output per mode.
* `encode` begins at canonical bytes and regenerates zlib level 6 once in
  every arm. Incompatible envelopes stay unchanged. Candidates under 256
  raw bytes are skipped. A candidate wins only on strict size improvement
  including the one-byte U discriminator, all frame headers and member
  lengths. `body_saving_fraction` uses actual compressed stock bytes.
  Database overhead is outside this calculation. Fallback rates use both
  object counts and stock bytes. The selector has no latency prediction.
* `decode_verified` includes canonical byte and digest checks.
  `envelope_restore` includes the additional zlib reconstruction for selected
  objects and exact comparison. `read_one` and `read_three` are separate
  warm in-memory decodes of the first one and three slots in input order,
  including verification. The first object is intentionally read twice.
  Real input uses digest order. `lookup` and `input_auth` isolate real
  indexed SQL reads and U authentication. No physical cold-cache claim.
* `worker_wall_ns` and `worker_cpu_ns` include enumeration, corpus creation
  or source authentication, all trials, checks and probes. Worker startup
  and the 1,000 empty timing controls are outside those counters.
  `parent_elapsed_s` includes child startup through completion. Monitor CPU
  includes process launch, sampling and collection. No control is subtracted.
* `--profile` runs separate A then B workers per candidate with no timing
  summary. Inspect `codec_counters` for native stage totals when available,
  cProfile CPU for Python and boundary calls, tracemalloc for Python peak
  and remaining allocations. Native allocation is outside tracemalloc.
  Compare profile series separately from release timings.

## Limits

Default 900 s per series, 180 s per worker, hard selectable maxima 3,600
and 600 s. CPU limits supplement parent wall deadlines. Address space per
process is capped at 2 GiB and further reduced for existing limits and
reported headroom. The harness requires at least 256 MiB available under
its process bound. The two-process harness samples combined RSS and PSS
approximately every 25 ms and aborts above 5 GiB combined sampled RSS.
It records worker ru_maxrss, visible cgroup counters and worker I/O deltas.
Shared-page RSS may double count. Sampling may miss short peaks and cgroup
usage may include other tasks. Unavailable readings remain absent or null.

At most 256 MiB closed source, 100,000 objects, 16 MiB per canonical body,
1 GiB canonical per worker and 16 GiB of aggregate primary measured inputs
per series. The latter counts each A/B input once, excluding preflight,
re-reads and internal codec trials. Only the current record and three
read probes persist in the codec loop. This benchmark creates no staged
database. A 4 MiB file limit and bounded JSON apply to each run. Allow
additional private space for logs and the original fixtures. Do not mix
these results with Windows or physical 8 GiB laptop evidence.
