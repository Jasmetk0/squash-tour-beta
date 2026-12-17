# Phase 10E: native Admin wire projection and population observations

This measures the ordinary native Gen II `/calendar-tour` HTTP inspection,
not Gen I, ActiveRead v2, the Win installer, or a full FAX/ATP season. All
careers are locally generated, use the already approved synthetic W52 single
8-player knockout, and play all seven matches through the actual engine.
Readers did not use private archives or prewritten match outcomes.

## Population range: 64 and 1,000 players

The existing native-scale tool on `bb3d6f06efb58b30a49f8da003a256936f545a90`
(`de122cdf` plus exact `daa69bd6` tooling delta) ran one W52 S1W4 case per size,
with the same benchmark settings except population. This is not a paired timing
claim across sizes: the generated worlds and played evidence necessarily differ.
Both cases have only **one** actual Cup, 11 accepted commands, and 10 Saved
successors after the Restore. Both reproduced the full root-to-Restore lineage
without an anchor, including retained W4 history. The 1,000 generated players
are not all tournament participants (eight entered).

| Observation | 64 players | 1,000 players |
| --- | ---: | ---: |
| Total workload wall / CPU | 23.98 / 23.58 s | 57.81 / 57.32 s |
| Actual matches / rallies | 7 / 367 | 7 / 335 |
| Exact SQLite bytes after Restore and shutdown | 1,191,936 | 6,311,936 |
| Total server main peak observed across lifecycle | 249.8 MiB | 385.0 MiB |
| Fresh restart-ready wall | 3.271 s | 5.719 s |
| First inspection / next warm read | 1.022 / 0.016 s | 1.217 / 0.152 s |
| Cold verified blob bytes / cold blobs | 6,839,594 / 17 | 25,744,065 / 17 |
| Warm verified blob bytes | 0 | 0 |
| Normal W4→W3 Restore | 0.408 s | 3.984 s |
| Independent replay after Restore | 5.387 s | 14.145 s |

Raw generated reports: [64](evidence/gen2-native-scale-w52-64-20261217.json)
(`00860bae8c69188f037f73ebd397bd6b1066e0df934d7152e0a164da75dd7802`)
and [1,000](evidence/gen2-native-scale-w52-1000-20261217.json)
(`32a0d7d0200c398db7e6469763b32b97a8322013418cba0b2be4450c3b084972`).
These are Linux, CPython 3.11.18/SQLite 3.55.0, nine eligible CPU slots, and
local tmpfs. Startup includes Python, not only SQLite. Blob bytes are
verified decoded logical bytes, not physical file I/O. See the separate
[real 32-player density/worker report](GEN2_NATIVE_READER_DENSITY.md) for
the scope that actually started workers. A 1,000-player opening is now shown
feasible; a dense or two-season 1,000-player case, fixed four worker cores,
Windows, real calendar composition and actual FAX/ATP remain unmeasured here.

## Profiler and design boundary

The cold scan still has to decode and validate the event models. A separate
in-process cProfile diagnostic with the genuine reopened 1,000-player view
spent roughly 0.89 s validating the five closed event payloads, and 0.39 s in
FastAPI's recursive JSON-ready DTO encoder (109,787 nested dispatches). These
instrumented times are only hotspot evidence and not production timings.
The ordinary warm inspection reads zero closed blobs, so the extra whole-DTO
traversal is a meaningful part of what is left. Save, history, rules, entity
model validation and audit work are not replaced by this transport shortcut.

The kept change feeds the already built JSON-native DTO directly to the same
strict Starlette `JSONResponse`. It falls back to the existing framework
encoder for unsupported inputs and conservatively for a body containing any
`"_sa` prefix, to preserve FastAPI's private-key filtering. The endpoint still
checks the exact HEAD, draft and disk data version before response; catalogue
ownership, same-origin/protection headers, status, content type and body
length are unchanged. The unsupported/fallback unit controls, real managed
HTTP scope and existing integrity suite passed: **20 tests / 9.30 s**.
No runtime tunable, persistent response cache, worker admission change or
new requirement is introduced.

I did not keep a root-query rewrite. The current managed identity check was
roughly 0.53 ms per call in a 700-iteration, shallow 16-player fixture profile
versus about 7.1 ms for warm loopback. A recursive indexed skip lookup preserved
all `sequence=1` rows (including orphan root headers) in an in-memory table
shape diagnostic. At one revision it was slower (2.38→6.68 µs); at 58 rows the
gain was only 9.45→8.23 µs; at 1,000 stress rows 52.3→5.3 µs. Those SQLite-only
numbers do not establish end-to-end leverage and are not an audited deep Run.
The managed root query and profile catalogue verification were left intact.

## Paired exact-wire result

On `a6b5d4f13be9a315c119760d3abe1d5cd8528129`, eight independently restarted
processes in ABBA ABBA order served **104 byte-identical** responses (8 cold,
96 warm). Each used the same `6,307,840`-byte W52 S1W4 SQLite fixture,
seven actual matches/335 rallies/1,000 generated players. The fixture was
originally created before this transport change and reopened/audited with
the updated runtime for this comparison: **11 real commands, nine Saved
successors, no anchor**, exact witnessed projection and physical SHA-256
`3cd01f123ba22bac1d230042e6fb0f741d0495e11fca25c470cb50cdab3090ec`.
Every response had SHA-256
`d1ba953e2f9ca4d84bc89db1ff1f0ba81daac49201a3d766b64cb9d87d250215`,
`1,169,053` bytes, status `200`, `application/json`, exact content length,
and the full previously verified projection. The audit and all arms left
the physical source unchanged. [Raw exact comparison](evidence/gen2-native-inspection-wire-1000-20261217.json)
(SHA-256 `e00ace610ece152efcbc284ac7e271c90776747e04b00eca52c82b62c299a542`).

| Observation | Existing encoder | Direct encoding |
| --- | ---: | ---: |
| Median of 48 warm GETs per side | 126.12 ms | 39.26 ms |
| Four warm arm medians | 144.12 / 119.65 / 121.03 / 133.31 ms | 39.80 / 35.36 / 51.55 / 41.20 ms |
| Cold GET median (range) | 1.290 s (1.159–1.876) | 1.106 s (0.991–1.231) |
| Median server CPU for 13 GETs | 2.890 s | 1.565 s |
| Median peak main-process RSS | 325.6 MiB | 325.5 MiB |
| Per-arm read/write syscalls | 975 / 26 | 975 / 26 |

Warm median dropped **68.9%** on this workload; every direct-arm warm median
beat every baseline-arm warm median. Server CPU dropped **45.8%** over the
same 13 requests per arm. Cold ranges overlap and main/group memory was
essentially flat: no guaranteed cold speedup or RAM improvement. No workers
or child CPU were seen under cap 1, so summed live-group RSS nearly matched
the main process. Storage-charged read/write bytes were zero; syscall counts
include socket activity and do not imply storage throughput. Results are one
synthetic shape on a shared Linux host with normal OS caches, not a threshold
for user careers or a production latency claim.

## Reproduction

Run locally from the pinned candidate with backend dependencies installed:

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.native_scale \
  --players 64 --draw 8 --width 52 --weeks-after 0 --profile-ledger
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.native_scale \
  --players 1000 --draw 8 --width 52 --weeks-after 0 --profile-ledger
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.native_inspection_wire --players 1000
PYTHONPATH=src:. python -m pytest -q tests/api/test_gen2_inspection_wire.py \
  tests/api/test_gen2_inspection_integrity.py
```

The paired helper creates its own generated career, independently audits it,
then launches a new real loopback server over the exact closed SQLite bytes
for each arm. The baseline uses the existing FastAPI return path; the direct
arm uses the checked-in transport helper. Each server runs one cold GET and
12 warm GETs; reader cap is fixed at one to isolate transport. There are no
new diagnostic product endpoints or runtime switches. Direct HTTP bytes,
authoritative projection, status/content headers and intact physical fixture
are checked on every arm. Linux process-group RSS sums may count shared pages;
physical bytes charged by the kernel on tmpfs are not a benchmark of a target
disk. Timing arms are approximate and must not be used as SLOs.
