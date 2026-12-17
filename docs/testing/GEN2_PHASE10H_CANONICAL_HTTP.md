# Optional C++ canonical writer: real Phase 10H HTTP operations

This is a matched author run, not a basis for a default change. The source is
one internally generated W52 128-player career, two padded Q/Main editions and
40 actual matches on every arm. One prepared clean SQLite is copied to each
fresh process, with identical checked source bytes. Six reviewed physical slots
are executed and individually Saved at fixed generated revision IDs. Each
arm then performs a new-process inspection (HTTP request time *after* startup).
The support harness does not accept a pre-existing career as its input.

| Complete operation | Python wall median | C++ wall median | Python CPU median | C++ CPU median |
| --- | ---: | ---: | ---: | ---: |
| Six Execute calls | 11.891 s | 11.286 s | 11.793 s | 11.245 s |
| Six Save calls | 0.472 s | 0.452 s | 0.461 s | 0.438 s |
| One cold-server Admin GET | 2.664 s | 2.742 s | 2.655 s | 2.728 s |

The six Execute calls invoked the optional writer 25,982 times in each B arm,
zero fallbacks. The measured Saves invoked it **zero times**; their small
timing difference cannot be attributed to C++. Cold GET invoked the writer
114 times on both B arms and did not improve. Largest observed worker peaks
across the request measurements were 502.34 MiB (Python) and 503.47 MiB
(C++). This is one server's peak, not total machine or process-tree memory.

All Execute and Save receipt hashes, selected cold sporting projection and
all final physical SQLite bytes matched exactly in all four arms. The
database was 4,415,488 bytes, SHA-256
`534faf7a42a9b1db2159d2e2eff719a09d7d59b362b07670970431fd3327bed0`.
All SQLite integrity checks returned OK and no draft rows remained.
The existing 13 native codec, fallback and fail-closed conformance checks
passed separately with the compiled writer on pinned CPython 3.11.18.

The nominal Execute wall difference is ~5%, much smaller than the codec-only
microbenchmark, and the per-arm spread (10.42–13.36 s vs 10.14–12.43 s)
overlaps. Other local verification ran on the host. No clear end-user
speedup, large-career readiness, Save uplift or new C++ hotspot is claimed.
The unchanged Python default and fallback are the correct choice for now.

Exact operation code was base Phase 10G plus byte-identical shared setup
(`44c85667` locally); the experimental packed Saved match memo on that
checkout is not exercised by these endpoints. The benchmark driver is
`tools/gen2_controlled_bench/canonical_http_abba.py`; reproduce from a
locked environment with a compiled optional writer:

```sh
PYTHONPATH=src:. python -I tools/build_gen2_canonical.py
PYTHONPATH=src:. PYTHONHASHSEED=0 python -m tools.gen2_controlled_bench.canonical_http_abba \
  --out /a/new/disposable/directory --order ABBA
```

[Machine-readable evidence](evidence/gen2-canonical-http-abba-w52-20261217.json)
includes each response proof, arm, elapsed request time, CPU and codec count.
The two earlier harness-only failures (invalid synthetic ID prefix and
comparing hot/cold transient response metadata) are excluded. The latter was
corrected to check signed state, ownership and sporting projection rather
than requiring open-session status fields to be identical after restart.
