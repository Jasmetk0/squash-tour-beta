# Synthetic W52 · Managed Admin acceptance

The [historical check](ATP_EARTH_W52_2000_2001.md) is a separate gate.
This fixture cannot approve a historical rule or count towards 138 Editions.
It extends the [Managed HTTP diagnostic](https://github.com/Jasmetk0/squash-tour-beta/blob/6fdb2533d29f4b01ac0a8823591994942e2e73b1/tests/support/managed_w52_acceptance.py)
with an explicit stopped copy at each boundary, continuation in the same
new server that validated the copy, independent points checks, private
receipts, frozen seats and an audit from the original creation revision.

## Reproduce locally

Use the locked Python 3.12 environment. The following commands create a
private directory per experiment. Keep these test installations outside
the repository. They include local IDs, databases and receipts. Omitting
`--private-run` uses temporary storage. The long driver runs by explicit
invocation only. It never accepts a real installation as input.

```sh
set -eu
private=$(mktemp -d)
export PYTHONPATH=.:src
python -m pytest -q tests/api/test_managed_w52_acceptance_driver.py \
  tests/api/test_gen2_managed_auto_runner.py
python -I tools/build_gen2_canonical.py
python -I tools/build_gen2_canonical.py --check
SQUASH_GEN2_PROFILE=fast python -m tests.support.managed_w52_acceptance split \
  --private-run "$private/split"
SQUASH_GEN2_PROFILE=fast python -m tests.support.managed_w52_acceptance atp-first \
  --private-run "$private/first"
SQUASH_GEN2_PROFILE=fast python -m tests.support.managed_w52_acceptance atp-full \
  --private-run "$private/full"
```

Each leg uses Admin's reviewed profile with Preview, Execute and Save over
loopback. After the server stops, the test backs up the catalogue and its
single career with SQLite and checks both. The new server must return
the same head and stable Saved position. The previous Viewer page remains
pinned to its revision while every page of the latest ranking is compared
with Saved. The loopback client allows 30 minutes per cold request. No
server, storage or performance settings are changed in product code.
[Replay ignores the performance profile](../../GEN2_PERFORMANCE_PROFILE.md).

On POSIX the driver retains a receipt after each successful Save. Each
`leg-*.json` records the actions. Each `verified-*.json` records the cold
read. Only `summary.json` includes the final original-root audit and all
verified boundaries. A copied directory becomes the next working directory,
so its final head can be later than the name suggests. This test exercises
restart and continuation. Portable import and explicit Restore have their
own checks.

## Sporting boundaries

The small `split` profile checks independent Entry phases. The ATP profile
`synthetic-w52-atp-two-seasons-v1` is pinned to source
`6daba78f03543e241799c58c0058cf25df75461c30cabf286620c6213f667b77`.
It has ten ordinary events. Seven M128/Q128 and one M128/Q192 use eight
Wild Cards in each lane. Two M6/Q6 fields exercise BYEs. A signed S1 W52
ranking feeds the first S2 Draw after Main applications in S1 W51.
The large title changes from 100 to 111 points. The ten events cannot
exhaust Best 15. This profile contains no Finals or historical Slams.

| Zero-based ordinal | Saved week | Expected cumulative matches | Check |
|---:|---|---:|---|
| 8 | S1 W9 | 0 | Main and Q places, nominations, seeds and S1 W5 ranking |
| 10 | S1 W11 | 239 | First Q, Main and published awards |
| 52 | S2 W1 | 965 | Save, shutdown and second-season restart |
| 55 | S2 W4 | 965 | Draw uses last season's pinned publication |
| 57 | S2 W6 | 1,204 | Revised points and previous awards |
| 61 | S2 W10 | 1,204 | First S1 title still counts |
| 62 | S2 W11 | 1,204 | S1 title expires, S2 title remains |
| 104 | S3 W1 | 1,986 | All ten events and second rollover |

For each completed event, reconstruct the Main and Q points per player
from the winners, losers, scheduled rounds and source table. Check every
counted result, completion, publication and expiry against the ranking.
Each match ID must be unique with positive rally evidence. A future event
must expose no additional Entry history. The final audit must consume
exactly the saved command count without an anchor.

## Observed locally

* `split` reached S2 W2 with 11 matches, 517 rallies and 67 audited steps.
* `atp-first` reached S1 W11 with 239 matches, 12,421 rallies, 521 ranking
  rows and 31 audited steps. The first Draw input digest was
  `435c3dacd803fcd6402856e5f0727c9e3ed9d103e0ea2480ed55d96d9e67090a`.
  Full ranking objects include evidence from each installation. Compare
  the separate `standing_digest` over rank, player and points when
  comparing publications across runs.
* The first full attempt stopped on the small Draw at S1 W14 because
  the checker required serialized empty WC arrays. A stopped copy
  reproduced the omitted optional fields. The checker now defaults them
  to empty for counting only and still verifies the original bytes and
  every required WC against the source. Both preserved Draws passed.
* The expected counts above are acceptance assertions. They do not
  establish a complete run in the absence of the final audit.

### Same-lineage cold reads at `0ae9c82c8`

The corrected `atp-full` run has separately verified the following
checkpoints through Managed HTTP. Each row reflects a stopped copy
reopened before continuing to the next target. The fingerprint column
shows the first 16 hex digits of `standing_digest`.

| Saved | Matches | Rallies | Ranking rows | Standings |
|---|---:|---:|---:|---|
| S1 W9 | 0 | 0 | 519 | `a785f1cd9eea2389` |
| S1 W11 | 239 | 12,421 | 521 | `e26f162762515852` |
| S2 W1 | 965 | 52,002 | 537 | `d74638193edaf4e7` |
| S2 W4 | 965 | 52,002 | 539 | `9222e54f4d1cdb5f` |
| S2 W6 | 1,204 | 65,001 | 540 | `a9efbd7b9c8e7802` |
| S2 W10 | 1,204 | 65,001 | 542 | `e2c48706979e77e5` |
| S2 W11 | 1,204 | 65,001 | 542 | `4700a1b0192bf442` |
| S3 W1 | 1,986 | 108,348 | 555 | `65c7dc073888ca59` |

On the W10 to W11 boundary the S1 result fell out of the counted
results and the S2 title remained. The two standings changed without
any new matches. The S2 Draw had used the pinned S1 W52 ranking.

The final cold read on `0ae9c82c8126a8aebcdd0e683462d8f1a763e2e4`
confirmed all ten results, 555 ranking rows and the earlier pinned
Viewer page. The eight leg receipts contain 275 distinct Saved steps.
There were 71 live Entry commands, 90 slots, ten result confirmations,
102 weekly transitions and two season transitions. The final standings
digest is `65c7dc073888ca596bb2400025e82fc0c6284ba8fe6e19598d78683df6a4c1ce`.

The first audit process was stopped by the local memory limit while
several tests were active. The stopped database passed SQLite
`quick_check`. A separate check read all 276 revisions, checked their
parent links and reconciled the five command counts against the
eight legs. The existing `audit` command then ran in a new process
against that same final database and exact code at `0ae9c82c8`.
It started at `saved-revision-1e4c1952b59e37be8aea6586a4f26cc1`,
reported `anchor=not-used` and reproduced all 275 steps and 275
successor revisions through `gen2-saved-c3ac3dc883044f64872a21b4ada9395d`.

This was a separate final verification, recorded in a private
`separate-root-audit.json`. The interrupted CLI did not write its normal
combined `summary.json`. The combined receipt check and new audit
took about 3 h 53 min wall time from log creation to the final result.
The audit process reached at least 7,100,652 KiB RSS in local sampling.
This retry used the existing audit without the driver's four-hour
outer timeout. No timeout or memory limit in the product was changed.

A separate diagnostic at the original merge reached the same S3 W1
match, rally and ranking row counts after extending only a local cold
HTTP client's wait and resuming from S2 W1. Its audit exceeded
14,400 s. That baseline is a partial observation. Only the candidate
above has a verified Replay for this Managed campaign here.

## Portable transfer after publication

The following opt-in command creates three private installations. Use
the same environment and build as for `atp-first`.

```sh
private=$(mktemp -d)
PYTHONPATH=.:src SQUASH_GEN2_PROFILE=fast python -m tests.support.atp_portable_progress \
  --private-run "$private/played"
```

In the local HTTP run, the source reached S1 W11 and passed its
31-step audit. A Full export of 30,444,520 bytes opened as an independent
copy with all 521 ranking rows. The copy rejected Compact. After a
restart, Restore returned to the S1 W9 Draw with the same input digest
`435c3dacd803fcd6402856e5f0727c9e3ed9d103e0ea2480ed55d96d9e67090a`.
Retrying that confirmation returned HTTP 409 and left the head intact.

Fifteen further Saves reached a different S1 W11 revision. The repeat
had the same 239 matches, 12,421 rallies, 240 player awards and ranking.
The test compares the complete ordered data by digest. The earlier W11
remained available in Admin, including all 521 ranking rows and the match
count. Viewer returned 404 for that superseded revision and still served
the shared W9 ancestor and the active W11. The second Full export
(30,916,708 bytes) passed the same checks after import into a third
installation. The original source still returned its unchanged view.

The final audit read the actual creation root, skipped no prefix, and
verified 46 steps and 47 revisions including Restore. The private
`transfer.json` records both archive sizes, the sporting digests and the
audit. Byte counts describe this run only. Neither archive supplies
a historical season or an ATP approval.

## Entry lists in the 1,620-edition regression

[Morning checkpoint, item 2](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8180406211).
This fixture schedules 60 fictional events in each of 27 years. Only
the first pair and the first season are exercised here.

```sh
export PYTHONPATH=.:src SQUASH_GEN2_PROFILE=fast
export SQUASH_GEN2_HISTORY_ON_DEMAND=0 SQUASH_GEN2_MATCH_WORKERS=0
python -m pytest -q -s tests/api/test_gen2_ordinary_template_volume.py \
  -k 'first_pair or first_w52_season'
```

The previous assertions expected past lists alongside live entries.
The revised tests check the overview and every page of the historical
Entry endpoint, pinned to the same Run, Branch and Saved head. They
require exact IDs in terminal-week order, dates, offsets, totals, Draw
outcomes and cursors. The first pair uses the same 120-second startup
allowance as the other test of this roster. A previous 40-second startup
timed out locally. The API, Saved data and Replay time limits are unchanged.

* W10 had two past Draws and 16 live lists, two drawn and 14 still open.
  Both W9 editions published, with 22 matches and 12 common participants.
  A fork restored W9 and resumed with identical matches and ranking.
  Both original-root audits passed. The source stayed unchanged.
  One test passed in 1,225.93 s. The wrapper measured 1,238.54 s wall,
  945.50 s user CPU, 57.01 s system CPU and 492,340 KiB peak RSS for
  one process.
* At S2 W1 the three segments had played 264, 396 and zero matches.
  Both tests timed out after setup, at server startup (120 s) and Replay
  (1,200 s). Pytest reported two failures in 3,254.15 s. The wrapper
  measured 3,270.29 s wall, 2,006.26 s user CPU, 99.61 s system CPU and
  1,418,912 KiB peak RSS for one process.
* An independent read checked all 538 revisions and 300 signed slots
  with 660 distinct matches. On a stopped copy with a 600-second
  startup allowance and a longer local GET timeout, the original
  assertions passed. Startup took 156.163 s and the first read took
  73.411 s. All 60 lists appeared on pages of 50 and ten, with none
  in the live window. Twelve players exceeded Best 15. All 1,560 future
  editions were unbound.
* With less contention a second invocation of the complete S2 W1
  verification function on that copy passed using its original
  120-second startup allowance and normal client. Startup took
  88.804 s and the first read took 32.636 s. The complete check after
  fixture preparation took 124.961 s, with 1,293,440 KiB peak RSS for
  the server process. Both calls used a new local server. The first
  season was played only once.
* The same final database then passed a separate single-worker
  `replay_audit` from the creation root, with no anchor and no outer
  time limit. Its 537 steps and 537 successor revisions matched
  the first and last of the 538 stored revisions. The result was
  written about 3,433 s after launch (local log timestamps).
  Observed process RSS reached at least 2,742,160 KiB. At 1,175.2 s
  only 250 steps had been reported. Even the measured CPU time at
  step 525 was 2,554.5 s. The separate pass provides no evidence of
  meeting the 1,200-second budget.

These times are local observations with concurrent work on a four-CPU,
16 GiB machine. Peak RSS is the largest individual process value, not
the aggregate resident set of all workers. The stopped-copy verification
does not convert the timed-out pytest run to a pass.
