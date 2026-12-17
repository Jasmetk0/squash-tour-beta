# Phase 10G: 1,000-player W52 recovery and profiling (generated, Linux)

This is the existing six-Edition reviewed synthetic W52 source exercised on
the Phase 10F product tree `2b882c273a64ec9b05e13d572ac59c12bacbe0c0`.
The measurement driver adds only tooling/test accommodation from the
previous benchmark. The first run used five ordinary restart segments
and kept all generated scratch material. It recorded 24 real matches by
W21 (123.456 s) and reached its planned W31 checkpoint (182.518 s,
48,128,000 DB bytes).

Process `play-4` was subsequently killed by SIGKILL (child return code
**−9**, at 206.645 s); the last successful HTTP response was Preview.
The transport's `RemoteDisconnected` is not a request timeout; the existing
120 s request deadline was unchanged. Linux kernel log/memory-cgroup counters
were unavailable in the sandbox, so the sender or reason for SIGKILL is
not established. Host memory pressure is compatible with, but does not
prove, OOM. No reliable peak RSS for the killed child was captured.

## Exact resumed outcome

- Used the SQLite backup API over the original database and live WAL through
  a read-only source connection after the exited process. The copy held the
  same 45 Signed revisions, including the recorded W31 prefix. It opened
  at **S1 W33** with 24 authentic prior matches, all prior contribution
  identities, and zero working drafts. No old command was reissued, no
  new Run was created, and unknown journal state would be rejected.
- Continued this copied career with process boundaries W36, W41, W46, W49,
  then S2 W1. The elapsed time from copy to same-season terminal play and
  official next-season publication was **145.316 s**; exact cold verification
  passed at **160.517 s**. All 71 history rows included the identical old
  prefix. Original SQLite and WAL files were not repaired or overwritten.
- Terminal result: **36 real matches / 1,797 rallies**, completed S1,
  all 42 expected contributions, final Main first published in S2 W1,
  81,924,096 SQLite bytes, signed head
  `gen2-saved-1c7d7b1d309a478bb5b1a7597cf51faf`.
  Independent replay from the original root passed 82 commands and 70
  successor revisions, without an anchor (104.257 s wall after cold check).
  Independent retrieval checked IDs and full records for all 36
  matches (62.585 s); its aggregate SHA-256 is
  `c75daf07c96b72ea39f4e97cc21731afb7f68cbaad9cb00b6c24a9118f2e2c93`.
  Source main/WAL and final copied SQLite content were unchanged after the
  full reads. The resumed portion including restart, audit and match reads
  took 327.491 wall / 338.58 child+parent CPU seconds; max sampled WAL was
  5,277,752 bytes. [Structured evidence](evidence/gen2-native-year-1000-recovery-20261217.json)
  includes the interrupted and recovered stages separately.
- A real completed synthetic 52-week career, not uninterrupted
  single-server acceptance, #2261, real FAX/ATP, or a full 1,000-player
  multi-season campaign. Independent replay/full-record tooling has the
  existing benchmark timeout; the actual HTTP request deadline was not raised.

## Profile and what was not optimized

The traced recovery/continue segments contain 147 completed HTTP requests
and 107.947 seconds of exclusive request-thread CPU. The largest identified
categories were **25.951 s strict event model validation**, **21.115 s
canonical serialization**, 8.679 s history projection, and 5.333 s verified
blob inflation. The 12 new actual MatchEngine calls were 1.426 s. The remaining
33.150 s was unattributed framework/engine work, not assumed free.
Late resume server sampling reached 453,056 KiB. These are descriptive
measurement stages, not before/after optimization or an SSD forecast.

The existing optional C++ writer built locally (C++17, pinned CPython 3.11)
outside the checkout. Ten qualifying actual large archived Slot payloads
were inflated through the strict existing reader, matched byte-for-byte
against original digest and Python output, and encoded repeatedly in
ABBA/BAAB order. Per-leg work was 104,478,009 bytes across three passes.
Median process CPU: **1.607 → 0.488 s** (~3.29× for this codec microbenchmark).
The SQLite copy's bytes did not change. [Raw codec legs](evidence/gen2-native-year-w33-cpp-codec-20261217.json).
Shapes requiring fallback are outside this result. No C++ flag/default,
RNG policy, history validation, storage policy, or product route changed;
this is not a whole-engine speedup.

Resume uses `tools.gen2_controlled_bench.resume_native_year` with the original
retained generated workspace and its reviewed W31 Saved ID from the flushed
progress. Do not copy a live user career or reuse the original DB as destination.
The replay-tool snapshot must still prove the exact reviewed generated Run.
