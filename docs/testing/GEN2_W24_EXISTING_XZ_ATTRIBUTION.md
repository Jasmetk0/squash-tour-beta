# Existing XZ preset 3: generated dense W24 closed-stream attribution

**One read-only streaming comparison passed; no storage copy or compaction ran.**
This opt-in diagnostic reuses the shipped L5 compressor/decompressor
parameters. It changes no product code, archive owner code, defaults or
workflow. Only the exact retained **synthetic** 16-Edition W24 source is
accepted, with its pinned SQLite SHA-256, one Run and Branch, 157 revisions,
correct Saved head/root, no drafts and no active WAL or journal.

The earlier matched 8→16 density attribution measured 7,594,569 extra
stored compressed blob bytes. These two **terminal closed** element streams
accounted for 7,165,151 B (94.3%) of that increase: `cp.events` added
5,825,000 B and `tour.receipts` 1,340,151 B. The input gate authenticated the
terminal header and closed sequence metadata and confirmed that the dense
checkpoint has 86 `cp.events` objects (15,621,398 B) and 155
`tour.receipts` objects (2,963,300 B), with no overlap: 241 objects,
18,584,698 stored compressed B. This is not a scan of all SQLite pages or
historical hot-window objects.

The observer opens the original with SQLite `mode=ro&immutable=1` and
`query_only=ON`, never calls the compactor's writer, and processes one
compressed body at a time. It records exact stored sizes, compares with
the existing XZ CHECK_NONE preset 3 candidate and retains the old body in
the projection wherever XZ is not smaller. For current zlib bodies, it
also measures the existing zlib-6 encode and counts whether that encode
reproduces the stored bytes. The real L5 authenticated decoder checks
digest, bounds and format in both arms. Every attempted XZ candidate must
decode to the exact original canonical UTF-8 bytes. Encode order alternates
by blob. Decode CPU includes integrity/hash/UTF-8 processing; timings
exclude SQLite record lookup and do not simulate cold HTTP or replay.
Source SHA and Saved scope are rechecked after the operation.

```bash
PY=/path/to/locked-linux-venv/bin/python
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. "$PY" \
  -m tools.gen2_controlled_bench.terminal_closed_xz_attribution \
  --source /path/to/authorized-generated-dense-W24.sqlite --mode input-only
```

Only `--mode compare` performs compression measurements; hold it while
controlled W25 timing is active. If the measured candidate saves enough
of the target bytes without unacceptable decode cost, consider a distinct
paired proof on disposable exact copies. Use the existing
`L5Store.compact_cold(preset=3)` only for these pinned closed objects, check
identical logical branch roots and complete anchor-free replay, compare
cold HTTP wall/CPU and report SQLite/WAL physical size separately from
summed blobs. Updating blobs does not promise that SQLite returns its
allocated pages to the OS. No threshold here authorizes changing a
default or compacting a real career.

## Observed comparison (one controlled local pass)

| Closed scope | Current stored bytes | Bytes if only smaller XZ replaces zlib | Reduce | Authenticated decode CPU, current → effective candidate | Replacements |
| --- | ---: | ---: | ---: | ---: | ---: |
| `cp.events` | 15,621,398 | 9,823,484 | 37.12% | 0.423 → 0.524 s (+23.8%) | 86/86 |
| `tour.receipts` | 2,963,300 | 2,749,939 | 7.20% | 0.059 → 0.115 s (+95.7%) | 57/155 |
| Distinct union | 18,584,698 | 12,573,423 | 32.35% | 0.482 → 0.639 s (+32.6%) | 143/241 |

All 241 existing zlib bodies were reproduced byte-exact. Every XZ candidate
was authenticated and decoded losslessly, including all 98 that would not
be adopted because their stored length was not smaller. Re-encoding the
existing zlib-6 arm took 1.980 process CPU s; all attempted XZ3 encodes took
5.880 CPU s. The observed comparison wall time was 9.313 s and process peak
RSS was 65,316 KiB. Read-only source hash, exact Saved head/root and absence
of a nonempty WAL or journal were checked again at exit.

**Recommendation:** Test only `cp.events` as a separate cold-tier opt-in.
It captured 5,797,914 of the 6,011,275 B savings in the accepted-value
projection (96.45%). `tour.receipts` is not a good next target: its
authenticated decode CPU nearly doubled for 213,361 B potential savings.
The measured CPU ratio is from one decode per physical body, not the
application's actual cold working set or read frequency.

If the product owner wants the next proof, use identical disposable
copies, apply the existing preset-3 compactor to the pinned closed
`cp.events` digests only, and compare complete replay, exact logical
root and sporting projections. Then measure paired cold HTTP and report
physical SQLite bytes, free pages, WAL and compacted blob bytes separately.
The 5.80 MB saving is an in-memory projection of blob payloads: no file
was compacted, SQLite pages were not reclaimed, and no cold/replay timing
or default is implied. See the [actual JSON result](GEN2_W24_EXISTING_XZ_RESULT.json).
