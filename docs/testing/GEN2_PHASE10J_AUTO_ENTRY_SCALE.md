# Phase 10J automatic Entry scale evidence

The baseline runs the admitted, generated W52 native category through the
unmodified Gen II HTTP application at `366a0a0270ef800d004f6e5b80247ec7428e858e`
with harness `c21749c`. This is one actual edition, not a simultaneous
portfolio test. No input rosters were supplied. A wrong stage and an explicit
extra client roster were rejected; a valid announcement Execute retry
returned the same receipt. Native Main and Qualification bind the same
saved ranking publication, even across a process restart.

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_scale \
  --players 256 --progress /tmp/generated-auto-256-progress.jsonl
```

| Observed | Result |
| --- | ---: |
| Generated players | 256 |
| Signed Main / Q application counts | 96 / 77 |
| Actual matches / rallies | 9 / 431 |
| Q winners appearing in opening Main / published ranking awards | 2 / 10 |
| Fresh process open plus first exact signed W8 view | 4.789 s |
| Anchor-free verification republished the original head | 16 steps / 16 descendant revisions (10.663 s) |
| Complete wall time | 48.645 s |
| Reaped child CPU / largest individual reaped child RSS | 43.126 s / 275,844 KiB |
| SQLite after cold close | 4,026,368 B / 17 revisions / 0 pending WAL bytes |

The replay preserved the captured physical SQLite SHA-256
`3736e1000b15c25919adcf7bd080060d459e2d832693601b803a0b57051c59ed`
and signed terminal root
`db5e3d7d743ace4dcc543792162814f69d78cd57ed0320a9774c2069bd529989`.
Metrics are one isolated run; RSS is not a sampled summed process-tree peak.
The checkpoint is generated only and is not included in Git.

[Exact generated evidence](GEN2_PHASE10J_AUTO_ENTRY_256_BASELINE.jsonl).

## Separate simultaneous portfolio gates

The staged portfolio fixture intentionally uses different workload shape:
256 with two same-week editions, 512 with four across two play weeks, and
1,000 with six across three play weeks. A runtime result needs both
automatic fields for each shared calendar week without caller rosters,
standalone proof of simultaneous slot disjointness and unique matches, actual
Q entrants fed through to Main, signed displayed ranking equality, a fresh
server cold reopen, and exact independent anchor-free replay. Merely
generating the fixture or validating synthetic witness rows does not show
portfolio runtime compatibility. The larger A/B population levels should
not run before deterministic multi-edition 256 evidence is secured and the
coordinator authorizes the next resource lane.

## Runnable portfolio lane (requires the separately owned runtime)

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_scale \
  --portfolio --players 256 --progress /tmp/generated-portfolio-256-progress.jsonl
```

This lane admits mixed 4/8 Main geometries using the real portfolio
schema. Both editions of each pair play in the same week (W9, W14 and W19
as population stages are extended), with overlapping Main/Qualification
decision weeks but **staggered** playing slots. The current lane's proof
detects double-booking if a slot is actually shared; it does not claim
overlapping playing-slot commitments describe a supported product policy.
Restart happens during Entry, after each published window, and before the
final signed projection and independently reproduced replay. Observed
Linux process-tree RSS can count shared pages twice; sampled WAL peaks
may miss transients and are not disk I/O. No artificial memory limit,
deadline changes, network or player roster overrides.

## 256-player preliminary portfolio result

The first mixed-geometry actual portfolio run used runtime
`7488fead20365b72284de208d8f8c6ea01617ad6` and proof harness
`407a5282def54a5c8ec76ee6e95c4a1d7e021c9a`, before additional
draw-ownership and movement proof guards. It executed eight recurring
global automatic decision slots, two draws, eight Sim Slots and both result
confirmations with no manually selected fields. Native Save made the W5
restart safe. Both W9 editions completed, with 15 actual games, 832 rallies,
three Q winners actually taking Main places and 17 signed ranking awards.
The unchanged signed W10 head and SQLite SHA were verified again by a cold
server and independent anchor-free audit (30 commands/30 descendants,
17.443 s audit). Whole trial 91.234 s, child CPU 81.809 s, max individual
reaped child 357,468 KiB, peak sampled WAL 4,313,672 B.

The preliminary process observer saw only the harness PID in this sandbox:
**aggregate RSS was not measured**. The resource observer was corrected and
independently checked before the next stage. This evidence is not final-head
acceptance, does not cover simultaneous play slots, and cannot be compared
as a paired runtime speed result against the one-edition baseline.

[Exact generated preliminary portfolio evidence](GEN2_PHASE10J_AUTO_ENTRY_256_PORTFOLIO.jsonl).

## 512 players on the strict draw-ownership candidate

Exact product source `7efd82a5fdc235be8c82e5e1c8ba320d34858ac5` and
proof checkout `6734188b345241b999f20b548581b93110edffb4`. Two pairs,
synthetically declared at the same reviewed site, played in W9 and W14.
The early and later pairs used mixed 4/8 main geometry, staggered match
slots within each week, and overlapping Entry decision windows. The
first pair's play overlapped the next pair's Entry decisions. No client
rosters or movement evidence from outside the fixture entered the API.

Clean signed checkpoints: W5 34.204 s, W10 106.886 s, W15 201.875 s.
At W15 the fresh native server matched the exact prior sporting and file
checkpoint (cumulative 210.865 s). Completed: 16 recurring decision slots,
four automatic draws, 16 actual simulation slots and four result
confirmations: 30 actual matches, 1,563 rallies, six true qualifying
winners who appeared in Main, 34 exact ranking award rows. Every player
in every signed draw had a confirmed application traceable to its
original valid sporting decision and the same Main-close publication.

Clean terminal SQLite 17,448,960 B, 56 saved revisions, zero pending WAL;
head `gen2-saved-0fc1c27e64cb4207b19cb8a15157facf`, signed root
`1cb34edf6c9a589ccc2d51bfa7e68c4a050d296ebd2dd8a1532b883b05e7c315`,
SQLite SHA-256 `2501ab1e92ea0c7dd75c86f0792a1532c2e2679c0f1e13a3e237a774b516181d`.
No raw snapshot is included.

**Independent replay passed:** 55 commands and 55 descendant revisions from
the opening revision, without an anchor, exact W15 head and unchanged
physical SQLite SHA-256. Replay took 51.832 s; whole trial took 262.703 s
with 235.575 s child CPU. The observed summed process-tree peak was
720,048 KiB (703 MiB; two simultaneous processes; shared pages can count
twice), with maximum individual reaped child RSS 479,960 KiB. Peak sampled
WAL was 4,486,712 B. Other workloads shared this host; its minimum observed
available memory (2,266,916 KiB) is not attributed to this run. Sampled
store sizes are not device I/O; no physical disk claim.

[Exact generated strict 512 evidence](GEN2_PHASE10J_AUTO_ENTRY_512_PORTFOLIO.jsonl).
This is synthetic, staggered match-slot acceptance only. Protected FAX/ATP,
default policy changes, a dense full season, and real same-slot collision
resolution were not tested by this workload.

## 1,000-player staged admission probe: blocked before simulated work

One initial generated six-edition strict package attempt on exact product
`7efd82a5fdc235be8c82e5e1c8ba320d34858ac5`, proof checkout
`adc8451919b063fc0549b658920433c139e9a641`, was accepted by Setup Preview
but rejected by Setup Confirm with **Native Edition Package has foreign
provenance** before a SQLite career was created. No fields, matches,
benchmark, or replay existed. This is inconsistent count validation,
not a performance ceiling, and not a reason to bypass provenance: in
`native_creation.py` the saved-root admission path still limits most
Package kinds to entity counts 1/2/4, while the actual saved Portfolio
document validator admits 2–24 exact owned entities. Preserve the hash,
scope, references and origin checks while aligning only the Portfolio
cardinality. Do not retry this same code.

## 1,000-player after the narrow saved-origin repair

The next attempt was authorized specifically after the regression fix,
with the same strict product code plus only `acd302fcea1baf88741018662fb8ed6f74c15fde`'s
one-file source-validation patch. Exact proof checkout
`e52751278c53ad91969ae4d710e71f603a2d65e3`. The repaired real
Setup Preview+Confirm accepted all six declared owned editions, signed the
1000-player SQLite root and reopened it for actual automatic Entry:
13.109 s, clean initial 598,016 B/1 revision, root
`ced89df154058ae91f4a942ce580e33ee8e5e4646d106ec48ce19819f551b3fd`.
At 48.883 s a clean W5 signed checkpoint (four actual global decisions)
was saved and the server stopped/restarted mid-Entry. W5 SQLite 6,758,400 B
with 10 revisions, root
`cbb9114edc3e042ecdf258797048035ff78eaa1e497ba94d4e612164a3b00fc0`.
These are observed admission and progress milestones, not final outcomes.

W10 first pair actually finished both W9 editions (15 matches in the two
validated geometries), at 159.471 s cumulative. By then the run accepted
12 global decisions, two signed draws, eight Sim Slots and both result
confirmations. A separate local WAL-aware frozen copy reproduced the
exact original signed head `gen2-saved-bf46d6a6f3524ee09bd359729469269a`
and root `a359f6a04f9ec27338225212c6fc3d602aba92258463268752dd6cc4d5334de7`
(35 revisions, 19,025,920 B, zero drafts and SQLite quick-check OK).

W15 exact clean Save at 340.930 s: four real draws and confirmations after
16 played simulation slots, with 20 global Entry decisions already signed.
The separate server restarted toward the last pair, keeping all original
60 revisions under root
`b8249965405da326473ba3a49b612d544de05c13fc402891a31d00e513aba881`.

W20 saved clean at 504.469 s. All six automatic editions (W9/W14/W19)
played and confirmed, with 24 signed recurring decisions and 24 Sim Slots,
before a fresh process matched the exact prior sporting projection at
518.307 s. The independent sporting witness counted 45 actual matches,
2,355 rallies, nine original Q winners occurring in Main, and 51 exact
published awards. Each draw participant was independently linked back to a
confirmed application and its saved valid origin decision; Main-close
ranking identity remained fixed for each edition.

W20 SQLite 44,044,288 B, zero pending WAL, 81 revisions, head
`gen2-saved-42e123aff0b842bc9fdb438d93eee0c6`, root
`af9201196e35ef42792c8d0764610b6b0961b0453e491c8a2b6484c62765a4f1`,
SHA-256 `b5dc6d3a068fb69788e5cd8380fcf211a65b14564003ad9f971ebd435393936e`.
Whole sporting outcome projection:
`40e6707546827e65ba758139199e640f6e204b1d4688250b0d4b66ec83d87400`.

**Independent replay passed:** 80 commands and 80 descendant revisions
from the exact opening revision with no anchor, reproducing the W20
signed head in 96.918 s. The physical SQLite SHA-256 remained unchanged
after independent replay. Whole wall time 615.234 s; reaped child CPU
550.716 s, largest reaped child RSS 927,592 KiB. At 2,295 samples, summed
live process-tree RSS peaked at 1,230,524 KiB (about 1.17 GiB; at most
six simultaneously observed processes); peak sampled WAL 5,285,992 B.
Host minimum available memory 3,831,764 KiB is not this workload's use.
No physical-device I/O claim. Earlier 256, strict 512, and repaired 1000
have different workloads and exact revisions, so this is not a paired
speedup comparison.

[Exact generated repaired 1,000 evidence](GEN2_PHASE10J_AUTO_ENTRY_1000_PORTFOLIO.jsonl).
No private career, protected FAX/ATP, hosted runner, or full season is
represented in these fixtures. Same-week coordinated Entry and staggered
actual playing slots were demonstrated; conflicting playing slots remain a
separate reviewed product path.
