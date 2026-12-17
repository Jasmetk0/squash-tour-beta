# Optional 1,000-player final-tree concrete W10 limit

This local bounded mode uses exact final product
`5557c044356805d5bb09458eee068b54d0812e3c`, the same full-year eight-edition
generated configuration, and the same concrete-software and prior-Saved-CAS
settings as the approved 256/512 full-year lanes. The requested scope here
is distinctly **S1 W10 only**, not a full season. The runner must stop after
the signed W9 pair has actually drawn, played (15 matches) and published
by W10, then independently cold-open and replay that exact W10 chain.
The other six scheduled editions are not credited as played. There is no
forecast input and no manually supplied roster.

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_full_season \
  --concrete-availability --reuse-saved-view --players 1000 \
  --stop-at-s1-week 10 --progress /tmp/generated-auto-1000-concrete-w10.jsonl
```

The witness requires just the first pair's two signed Main cuts and two
later signed Final Commitment fields including real Q candidates, three
unique combined deadlines, exact result contributions, actual Q winners
fed into Main, clean S1 W10 with no closed season, cold identity equality,
and exact anchor-free replay without mutating SQLite. Generating this
mode is not running it; evidence is only a subsequent real receipt and
replay result. No hosted activation is included.

## Verified 1,000-player result

Product `5557c044356805d5bb09458eee068b54d0812e3c`; measured proof
checkout `34269d987f47367b385003fee5593bdeb7eaf93b`. The generated run
saved S1 W10 at 95.634 s and matched the exact signed root after a fresh
process started without a draft (cold wait 9.846 s). Both W9 editions
played all eight global slots: 15 actual games, 747 rallies, three actual
qualifiers into Main, and 17 published awards. Two Main cuts, two Final
Commitment fields (eight genuine Q candidates), three signed deadlines,
zero cutoff warnings, forecast disabled. The other six installed
editions were not played; no season closed.

Independent replay of 30 commands and 30 descendants from genesis matched
the exact terminal head without an anchor (35.584 s). Total 141.094 s,
126.169 child CPU seconds, sampled aggregate peak RSS 721,840 KiB
(537 samples, at most two processes), WAL peak 5,273,632 B. SQLite retained
31 revisions and 17,969,152 B. Exact terminal root:
`c9cf78dad404061998ceb6c8be0f3cb3d933a54ede97bd4e571d0f420c4b45db`;
SHA-256 `8d7b8a97f32169e21ddf7da0f386a626fa7940d7936cfd1dab4349b5c2b1da15`.
This is a bounded Linux synthetic receipt, not W52 or target/FAX/ATP
acceptance. The companion JSONL contains no database bytes.
