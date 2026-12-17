# Native Gen II: W24→W25 on two verified synthetic density histories

This is **one instrumented local sample per history**, on exact source
`f74945d5b91d6467cab067870022f0c40d4f0d1c`, base
`62c91bfbd4178742f3c66e59eb8af631fbac2c40`, Linux/CPython 3.11.18.
It measures where one otherwise idle late week spends time, not a new season
simulation, release gate, reference FAX/ATP, or a matched implementation A/B.
The different histories contain 128 players each, but their sporting output
and scope intentionally differ. They entered this run already verified by
anchor-free replay; only the additional HTTP transition/Save and cold
reopen ran here.

From the repository root with the documented exact W24 synthetic inputs:

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.density_week_transition \
  --eight /path/to/eight-edition-w24.sqlite \
  --sixteen /path/to/sixteen-edition-w24.sqlite --profile-ledger > w25-profile.jsonl
```

Exact input SHA-256, Run, Branch, clean Saved HEAD/root and revision count
are pinned per arm. The normal native Admin received genuine Preview,
Execute, Save and subsequent reads over loopback HTTP, with the original
transport timeout. It only opened one disposable copy per arm. Originals
were unchanged; prior saved headers and all old match, result and physical
contribution rows stayed exact. The new W25 full Saved DTO reproduced on
a fresh server, aside from the documented process-local draft counter.

| Phase | Eight Editions / 60 matches | Sixteen Editions / 120 matches |
| --- | ---: | ---: |
| W24 server ready | 3.153 s | 3.823 s |
| W24 first full GET | 6.494 s | 8.863 s |
| Preview transition | 0.104 s | 0.095 s |
| Execute transition | 0.154 s | 0.123 s |
| Working Draft full GET | 0.125 s | 0.287 s |
| Save | 0.044 s | 0.031 s |
| Post-Save full GET | 0.132 s | 0.307 s |
| W25 server cold ready | 3.136 s | 3.687 s |
| W25 first full cold GET | 5.513 s | 9.279 s |
| Approx. parent bytes read, W24 startup | 14.07 MB | 47.70 MB |
| Approx. parent bytes read, after Execute GET | 9.68 MB | 31.97 MB |
| Approx. parent bytes read, after Save GET | 8.74 MB | 31.01 MB |
| Parent bytes written by Save | 206,879 B | 218,249 B |

Both cold projections used three actual workers; their wall time includes
worker processing, but the ledger counters and live parent CPU exclude
worker resource use. Save did **zero** parent ledger blob reads and created
one authentic new revision. Both arms closed with zero WAL bytes and the
old W24 Saved position readable. On this isolated week, the read path
and cold verification show the clearest growth; the actual Save and
transition work do not support claiming a write bottleneck. This does not
explain the entire cumulative difference between season-density arms. A
targeted parent/worker read profile of portfolio receipt/draw checks can
locate where to optimize without loosening verification.

[Machine proof](GEN2_OVERNIGHT_DENSITY_W25_PROFILE_20261218.jsonl)
SHA-256 `8e89da01acb8e85cc24d155f63a8c728842bf9a626b14b692727651fd2ece28a`.
